from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from time import monotonic
from typing import Any, Literal, cast
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from agrisense_api.agent.context import ConversationContextRepository
from agrisense_api.agent.intake import build_targeted_follow_up, detect_missing_fields
from agrisense_api.agent.model_routing import (
    AllModelProvidersFailed,
    FinalExplanation,
    IntakeExtraction,
    ModelRouter,
    ModelTask,
)
from agrisense_api.agent.services import (
    AgentServiceError,
    AgentServices,
    weather_observation,
)
from agrisense_api.agent.state import AgriSenseState
from agrisense_api.engines.errors import DeterministicEngineError, EngineErrorCode
from agrisense_api.engines.schemas import (
    BudgetStatus,
    CalendarResult,
    CropRankingResponse,
    FinancialProjectionResult,
    WeatherObservation,
)
from agrisense_api.rag.schemas import RagRetrievalResult
from agrisense_api.schemas.agent import (
    AgentRunStatus,
    AgentStepStatus,
    ConfirmedLocation,
    ProgressEvent,
    ProgressEventType,
)
from agrisense_api.schemas.common import DataOrigin
from agrisense_api.schemas.intake import (
    REQUIRED_INTAKE_FIELDS,
    FarmerIntake,
    RequiredIntakeField,
    TargetSeason,
    normalize_soil_type,
    normalize_target_season,
    normalize_water_availability,
)
from agrisense_api.schemas.location import LocationSearchResult
from agrisense_api.tracing.repository import TraceRepository

EventSink = Callable[[ProgressEvent], Awaitable[None]]
NodeResult = dict[str, Any]
NodeOperation = Callable[[], Awaitable[NodeResult]]
_EVENT_SEQUENCE_BLOCK_SIZE = 1000


class Tier0Workflow:
    """Controlled Tier 0 graph; LLMs extract/explain and never calculate."""

    def __init__(
        self,
        *,
        run_id: UUID,
        repository: TraceRepository,
        context_repository: ConversationContextRepository,
        services: AgentServices,
        models: ModelRouter,
        checkpointer: BaseCheckpointSaver[Any],
        emit: EventSink,
        rag_min_similarity: float,
        max_tool_calls: int = 10,
        max_graph_steps: int = 20,
        total_timeout_seconds: float = 120,
    ) -> None:
        self._run_id = run_id
        self._repository = repository
        self._context_repository = context_repository
        self._services = services
        self._models = models
        self._checkpointer = checkpointer
        self._emit_sink = emit
        self._rag_min_similarity = rag_min_similarity
        self._max_tool_calls = max_tool_calls
        self._max_graph_steps = max_graph_steps
        self._total_timeout_seconds = total_timeout_seconds
        self._event_sequence = 0
        self._step_sequence = 0
        self._tool_calls = 0
        self._graph = self._build_graph()

    async def execute(
        self,
        initial_state: AgriSenseState | None = None,
        *,
        resume: dict[str, Any] | None = None,
    ) -> AgriSenseState:
        existing_steps = await self._repository.list_steps(self._run_id)
        self._step_sequence = len(existing_steps)
        self._tool_calls = sum(step.step_type == "tool" for step in existing_steps)
        run = await self._repository.get_run(self._run_id)
        if run is None:
            raise LookupError("Agent run not found")
        stored_cursor = _optional_int(run.safe_input.get("_event_cursor")) or 0
        self._event_sequence = max(
            stored_cursor,
            len(existing_steps) * _EVENT_SEQUENCE_BLOCK_SIZE,
        )
        thread_id = str(run.conversation_id)
        await self._emit(
            ProgressEventType.RUN_STARTED,
            name="agrisense_tier0",
            status=AgentRunStatus.RUNNING.value,
            payload={"thread_id": thread_id},
        )
        config = {
            "configurable": {"thread_id": thread_id},
            "recursion_limit": self._max_graph_steps,
        }
        graph_input: AgriSenseState | Command[Any]
        graph_input = Command(resume=resume) if resume is not None else (initial_state or {})

        try:
            async with asyncio.timeout(self._total_timeout_seconds):
                # Persist one durable checkpoint when this bounded graph invocation
                # exits or interrupts. Sync-per-node checkpointing adds several
                # cross-region Neon round trips without improving resume safety.
                raw_result = await self._graph.ainvoke(
                    graph_input,
                    config=config,
                    durability="exit",
                )
            await self._repository.flush_steps()
            result = cast(AgriSenseState, raw_result)
            final_response = result.get("final_response", {})
            if result.get("missing_fields"):
                await self._repository.update_run(
                    self._run_id,
                    status=AgentRunStatus.WAITING_FOR_INPUT,
                    safe_input={
                        **run.safe_input,
                        "_event_cursor": self._event_sequence + 1,
                    },
                    safe_output=final_response,
                )
                await self._emit(
                    ProgressEventType.INPUT_REQUIRED,
                    name="farmer_intake",
                    status=AgentRunStatus.WAITING_FOR_INPUT.value,
                    payload=final_response,
                )
                return result

            snapshot = await self._graph.aget_state(config)
            if snapshot.next:
                pending = result.get("pending_input") or {}
                await self._context_repository.persist_waiting(result)
                await self._repository.update_run(
                    self._run_id,
                    status=AgentRunStatus.WAITING_FOR_INPUT,
                    safe_input={
                        **run.safe_input,
                        "_event_cursor": self._event_sequence + 1,
                    },
                    safe_output=pending,
                )
                await self._emit(
                    ProgressEventType.INPUT_REQUIRED,
                    name=str(pending.get("type", "farmer_input")),
                    status=AgentRunStatus.WAITING_FOR_INPUT.value,
                    payload=pending,
                )
                return result

            model_calls = result.get("model_calls", [])
            latest_call = model_calls[-1] if model_calls else {}
            await self._repository.update_run(
                self._run_id,
                status=AgentRunStatus.COMPLETED,
                safe_input={
                    **run.safe_input,
                    "_event_cursor": self._event_sequence + 2,
                },
                safe_output=final_response,
                provider=_optional_text(latest_call.get("provider")),
                model_name=_optional_text(latest_call.get("model")),
                fallback_reason=_optional_text(latest_call.get("fallback_reason")),
                input_tokens=_optional_int(latest_call.get("input_tokens")),
                output_tokens=_optional_int(latest_call.get("output_tokens")),
                latency_ms=_optional_int(latest_call.get("latency_ms")),
            )
            await self._emit(
                ProgressEventType.COMPLETED,
                name="agrisense_tier0",
                status=AgentRunStatus.COMPLETED.value,
                payload={"selected_crop_id": result.get("selected_crop_id")},
            )
            await self._emit(
                ProgressEventType.RUN_COMPLETED,
                name="agrisense_tier0",
                status=AgentRunStatus.COMPLETED.value,
                payload=final_response,
            )
            return result
        except (
            AgentServiceError,
            AllModelProvidersFailed,
            DeterministicEngineError,
            TimeoutError,
        ) as exc:
            await self._repository.rollback()
            return await self._fail(initial_state or {}, exc)
        except Exception:
            await self._repository.rollback()
            return await self._fail(
                initial_state or {},
                AgentServiceError(
                    "workflow_error",
                    "The workflow could not complete this run.",
                ),
            )

    def _build_graph(self) -> Any:
        builder = StateGraph(AgriSenseState)
        builder.add_node("load_context", self._load_context)
        builder.add_node("extract_intake", self._extract_intake)
        builder.add_node("detect_missing", self._detect_missing)
        builder.add_node("ask_followup", self._ask_followup)
        builder.add_node("persist_waiting", self._persist_waiting)
        builder.add_node("resolve_location", self._resolve_location)
        builder.add_node("await_location_confirmation", self._await_location_confirmation)
        builder.add_node("location_confirmed", self._location_confirmed)
        builder.add_node("fetch_weather", self._fetch_weather)
        builder.add_node("retrieve_evidence", self._retrieve_evidence)
        builder.add_node("rank_crops", self._rank_crops)
        builder.add_node("request_crop_selection", self._request_crop_selection)
        builder.add_node("await_crop_selection", self._await_crop_selection)
        builder.add_node("retrieve_selected_evidence", self._retrieve_selected_evidence)
        builder.add_node("build_season_plan", self._build_season_plan)
        builder.add_node("calculate_finance", self._calculate_finance)
        builder.add_node("explain", self._explain)
        builder.add_node("persist_results", self._persist_results)

        builder.add_edge(START, "load_context")
        builder.add_edge("load_context", "extract_intake")
        builder.add_edge("extract_intake", "detect_missing")
        builder.add_conditional_edges(
            "detect_missing",
            self._route_after_missing,
            {"ask_followup": "ask_followup", "resolve_location": "resolve_location"},
        )
        builder.add_edge("ask_followup", "persist_waiting")
        builder.add_edge("persist_waiting", END)
        builder.add_conditional_edges(
            "resolve_location",
            self._route_after_location,
            {
                "await_location_confirmation": "await_location_confirmation",
                "fetch_weather": "fetch_weather",
                "persist_waiting": "persist_waiting",
            },
        )
        builder.add_edge("await_location_confirmation", "location_confirmed")
        builder.add_edge("location_confirmed", "fetch_weather")
        builder.add_edge("fetch_weather", "retrieve_evidence")
        builder.add_edge("retrieve_evidence", "rank_crops")
        builder.add_conditional_edges(
            "rank_crops",
            self._route_after_ranking,
            {
                "request_crop_selection": "request_crop_selection",
                "persist_waiting": "persist_waiting",
            },
        )
        builder.add_edge("request_crop_selection", "await_crop_selection")
        builder.add_edge("await_crop_selection", "retrieve_selected_evidence")
        builder.add_edge("retrieve_selected_evidence", "build_season_plan")
        builder.add_edge("build_season_plan", "calculate_finance")
        builder.add_edge("calculate_finance", "explain")
        builder.add_edge("explain", "persist_results")
        builder.add_edge("persist_results", END)
        return builder.compile(
            checkpointer=self._checkpointer,
            name="agrisense_tier0_pipeline",
        )

    async def _load_context(self, state: AgriSenseState) -> NodeResult:
        async def operation() -> NodeResult:
            context = await self._context_repository.load(UUID(state["conversation_id"]))
            request_intake = FarmerIntake.model_validate(state.get("intake", {}))
            merged = _merge_intake(context.intake, request_intake)
            result: NodeResult = {
                "user_id": str(context.user_id),
                "farm_id": str(context.farm_id),
                "intake": merged.model_dump(mode="json"),
                "memory_summary": context.summary,
                "current_stage": "intake",
            }
            if context.confirmed_location is not None and not state.get("confirmed_location"):
                result["confirmed_location"] = context.confirmed_location.model_dump(mode="json")
            return result

        return await self._run_node(
            "load_context",
            {"conversation_id": state["conversation_id"]},
            operation,
        )

    async def _extract_intake(self, state: AgriSenseState) -> NodeResult:
        await self._emit(
            ProgressEventType.INTAKE_STARTED,
            name="extract_intake",
            status=AgentStepStatus.STARTED.value,
            payload={"language": state.get("language", "en")},
        )

        async def operation() -> NodeResult:
            current = FarmerIntake.model_validate(state.get("intake", {}))
            season_mentions = _analyze_season_mentions(state.get("message", ""))
            current = _apply_positive_season(current, season_mentions.positive_season)
            missing_before = detect_missing_fields(current)
            reply_to_field = _reply_to_field(state.get("reply_to_field"))
            if not missing_before or (
                reply_to_field is not None and current.model_dump().get(reply_to_field) is not None
            ):
                return {
                    "intake": current.model_dump(mode="json"),
                    "intake_warning": None,
                }
            if (
                reply_to_field == "target_season"
                and season_mentions.has_negated_season
                and season_mentions.positive_season is None
            ):
                return {
                    "intake": current.model_dump(mode="json"),
                    "intake_warning": (
                        "That season was rejected, not selected. Please choose "
                        "Rabi, Kharif 1, or Kharif 2."
                    ),
                }
            constrained = _merge_constrained_reply(
                current,
                reply_to_field,
                state.get("message", ""),
            )
            if constrained is not None:
                intake, warning = constrained
                return {
                    "intake": intake.model_dump(mode="json"),
                    "intake_warning": warning,
                }
            prompt = _intake_prompt(
                state.get("message", ""),
                current,
                state.get("language", "en"),
                reply_to_field=reply_to_field,
            )
            try:
                extracted, metadata = await self._models.generate(
                    task=ModelTask.INTAKE,
                    prompt=prompt,
                    output_type=IntakeExtraction,
                )
            except AllModelProvidersFailed:
                return {
                    "intake": current.model_dump(mode="json"),
                    "intake_warning": (
                        "I could not safely read that answer with the language model. "
                        "Please use the example format below."
                    ),
                }
            merged = _merge_extracted_intake(
                current,
                extracted,
                block_target_season=(
                    season_mentions.has_negated_season and season_mentions.positive_season is None
                ),
            )
            calls = [*state.get("model_calls", []), metadata.safe_dict()]
            return {
                "intake": merged.model_dump(mode="json"),
                "intake_warning": None,
                "model_calls": calls,
            }

        return await self._run_node(
            "extract_intake",
            {"message_length": len(state.get("message", ""))},
            operation,
        )

    async def _detect_missing(self, state: AgriSenseState) -> NodeResult:
        async def operation() -> NodeResult:
            missing = detect_missing_fields(FarmerIntake.model_validate(state.get("intake", {})))
            await self._emit(
                ProgressEventType.MISSING_FIELDS_DETECTED,
                name="detect_missing",
                status=AgentStepStatus.COMPLETED.value,
                payload={"missing_fields": missing},
            )
            return {"missing_fields": missing}

        return await self._run_node(
            "detect_missing",
            {"required_field_count": 6},
            operation,
        )

    async def _ask_followup(self, state: AgriSenseState) -> NodeResult:
        async def operation() -> NodeResult:
            missing = state.get("missing_fields", [])
            question = build_targeted_follow_up(missing)
            warning = state.get("intake_warning")
            message = f"{warning} {question}".strip() if warning else question
            return {
                "follow_up_question": question,
                "current_stage": "waiting_for_intake",
                "final_response": {
                    "message": message,
                    "missing_fields": missing,
                    "requested_field": missing[0] if missing else None,
                    "collected_intake": FarmerIntake.model_validate(
                        state.get("intake", {})
                    ).model_dump(mode="json", exclude_none=True),
                    "data_origins": {
                        "intake": (
                            DataOrigin.UNAVAILABLE.value
                            if warning
                            else DataOrigin.LIVE.value
                            if state.get("model_calls")
                            else DataOrigin.ESTIMATED.value
                        )
                    },
                },
            }

        return await self._run_node(
            "ask_followup",
            {"missing_fields": state.get("missing_fields", [])},
            operation,
        )

    async def _persist_waiting(self, state: AgriSenseState) -> NodeResult:
        async def operation() -> NodeResult:
            await self._context_repository.persist_waiting(state)
            return {"current_stage": "waiting_for_intake"}

        return await self._run_node(
            "persist_waiting",
            {"stage": state.get("current_stage")},
            operation,
            step_type="persistence",
        )

    async def _resolve_location(self, state: AgriSenseState) -> NodeResult:
        if state.get("confirmed_location"):
            await self._emit_location_confirmed(state["confirmed_location"])
            return {"pending_input": None, "current_stage": "location_confirmed"}
        intake = FarmerIntake.model_validate(state["intake"])

        async def operation() -> NodeResult:
            search_result = await self._call_tool(
                "geocode",
                {"location": intake.location},
                lambda: self._services.search_locations(cast(str, intake.location)),
            )
            if isinstance(search_result, LocationSearchResult):
                candidates = search_result.candidates
                location_origin = search_result.data_origin
            else:
                candidates = search_result
                location_origin = DataOrigin.ESTIMATED
            candidate_dicts = [item.model_dump(mode="json") for item in candidates]
            if not candidate_dicts:
                corrected = intake.model_copy(update={"location": None})
                question = build_targeted_follow_up(["location"])
                return {
                    "intake": corrected.model_dump(mode="json"),
                    "missing_fields": ["location"],
                    "location_candidates": [],
                    "pending_input": None,
                    "current_stage": "waiting_for_intake",
                    "final_response": {
                        "message": (
                            f"I could not match that farm location in Bangladesh. {question}"
                        ),
                        "missing_fields": ["location"],
                        "requested_field": "location",
                        "collected_intake": corrected.model_dump(mode="json", exclude_none=True),
                        "data_origins": {"location": DataOrigin.UNAVAILABLE.value},
                    },
                    "data_origins": {
                        **state.get("data_origins", {}),
                        "location": DataOrigin.UNAVAILABLE.value,
                    },
                }
            if len(candidate_dicts) == 1:
                candidate = candidate_dicts[0]
                confirmed = ConfirmedLocation(
                    display_name=candidate["display_name"],
                    latitude=candidate["latitude"],
                    longitude=candidate["longitude"],
                    provider="Nominatim / OpenStreetMap",
                )
                await self._emit_location_confirmed(confirmed.model_dump(mode="json"))
                return {
                    "confirmed_location": confirmed.model_dump(mode="json"),
                    "location_candidates": candidate_dicts,
                    "pending_input": None,
                    "current_stage": "location_confirmed",
                    "data_origins": {
                        **state.get("data_origins", {}),
                        "location": location_origin.value,
                    },
                }
            return {
                "location_candidates": candidate_dicts,
                "pending_input": {
                    "type": "location_confirmation",
                    "message": "Please confirm which farm location is correct.",
                    "candidates": candidate_dicts,
                    "collected_intake": intake.model_dump(mode="json", exclude_none=True),
                    "data_origins": {"location": location_origin.value},
                },
                "current_stage": "waiting_for_location_confirmation",
                "data_origins": {
                    **state.get("data_origins", {}),
                    "location": location_origin.value,
                },
            }

        return await self._run_node(
            "resolve_location",
            {"location_present": intake.location is not None},
            operation,
        )

    async def _await_location_confirmation(self, state: AgriSenseState) -> NodeResult:
        value = interrupt(state["pending_input"])
        payload = value.get("location") if isinstance(value, dict) else None
        confirmed = ConfirmedLocation.model_validate(payload)
        candidate_coordinates = {
            (str(candidate["latitude"]), str(candidate["longitude"]))
            for candidate in state.get("location_candidates", [])
        }
        if (
            str(confirmed.latitude),
            str(confirmed.longitude),
        ) not in candidate_coordinates:
            raise AgentServiceError(
                "invalid_location_confirmation",
                "The confirmed location is not one of the offered candidates.",
            )
        return {
            "confirmed_location": confirmed.model_dump(mode="json"),
            "pending_input": None,
        }

    async def _location_confirmed(self, state: AgriSenseState) -> NodeResult:
        async def operation() -> NodeResult:
            await self._emit_location_confirmed(state["confirmed_location"])
            return {"current_stage": "location_confirmed"}

        return await self._run_node(
            "location_confirmed",
            {"confirmed": True},
            operation,
        )

    async def _fetch_weather(self, state: AgriSenseState) -> NodeResult:
        location = ConfirmedLocation.model_validate(state["confirmed_location"])

        async def operation() -> NodeResult:
            result = await self._call_tool(
                "open_meteo_weather",
                {"latitude": str(location.latitude), "longitude": str(location.longitude)},
                lambda: self._services.fetch_weather(location),
            )
            observation = weather_observation(result)
            await self._emit(
                ProgressEventType.WEATHER_FETCHED,
                name="fetch_weather",
                status=AgentStepStatus.COMPLETED.value,
                payload={
                    "provider": result.provider_meta.provider,
                    "retrieved_at": result.retrieved_at.isoformat(),
                    "is_stale": result.is_stale,
                },
            )
            return {
                "weather_result": result.model_dump(mode="json"),
                "weather_observation": observation.model_dump(mode="json"),
                "current_stage": "weather_fetched",
                "data_origins": {
                    **state.get("data_origins", {}),
                    "weather": result.data_origin.value,
                },
            }

        return await self._run_node(
            "fetch_weather",
            {"provider": "Open-Meteo"},
            operation,
        )

    async def _retrieve_evidence(self, state: AgriSenseState) -> NodeResult:
        intake = FarmerIntake.model_validate(state["intake"])
        query = (
            f"Crop suitability cultivation {intake.target_season} season Bangladesh "
            f"{intake.location or ''}; soil type {intake.soil_type}; "
            f"water availability {intake.water_availability}; "
            "recommended varieties fertilizer irrigation practices yield."
        )

        async def operation() -> NodeResult:
            evidence = await self._call_tool(
                "neon_pgvector_retrieval",
                {"crop_id": None, "top_k": 6},
                lambda: self._services.retrieve_evidence(query=query, top_k=6),
            )
            confident = (
                bool(evidence)
                and max(item.similarity_score for item in evidence) >= self._rag_min_similarity
            )
            await self._emit(
                ProgressEventType.RAG_RETRIEVED,
                name="retrieve_evidence",
                status=AgentStepStatus.COMPLETED.value,
                payload={
                    "result_count": len(evidence),
                    "confidence_sufficient": confident,
                    "source_ids": sorted(
                        {source for item in evidence for source in item.source_ids}
                    ),
                },
            )
            return {
                "rag_evidence": [item.model_dump(mode="json") for item in evidence],
                "rag_confident": confident,
                "current_stage": "rag_retrieved",
                "data_origins": {
                    **state.get("data_origins", {}),
                    "rag": (DataOrigin.CACHED.value if evidence else DataOrigin.UNAVAILABLE.value),
                },
            }

        return await self._run_node(
            "retrieve_evidence",
            {"query_topics": ["crop suitability", "seasonal guidance"]},
            operation,
            step_type="retrieval",
        )

    async def _rank_crops(self, state: AgriSenseState) -> NodeResult:
        intake = FarmerIntake.model_validate(state["intake"])
        weather = WeatherObservation.model_validate(state["weather_observation"])

        async def operation() -> NodeResult:
            try:
                result = await self._call_tool(
                    "deterministic_crop_ranking",
                    {
                        "season": intake.target_season,
                        "soil_type": intake.soil_type,
                        "water_availability": intake.water_availability,
                    },
                    lambda: self._services.rank_crops(intake=intake, weather=weather),
                )
            except DeterministicEngineError as exc:
                if exc.code is not EngineErrorCode.INSUFFICIENT_CANDIDATES:
                    raise
                if exc.details.get("season_compatible_count", 0) >= 3:
                    raise
                eligible_count = exc.details.get("eligible_count", 0)
                season = str(intake.target_season)
                corrected = intake.model_copy(update={"target_season": None})
                return {
                    "intake": corrected.model_dump(mode="json"),
                    "missing_fields": ["target_season"],
                    "current_stage": "waiting_for_intake",
                    "final_response": {
                        "message": (
                            f"Only {eligible_count} fully structured crops match {season}. "
                            "The current validated dataset can compare at least three crops "
                            "for Rabi. Which season would you like to use?"
                        ),
                        "missing_fields": ["target_season"],
                        "requested_field": "target_season",
                        "collected_intake": corrected.model_dump(mode="json", exclude_none=True),
                    },
                }
            await self._emit(
                ProgressEventType.CROPS_RANKED,
                name="rank_crops",
                status=AgentStepStatus.COMPLETED.value,
                payload={
                    "crop_count": len(result.ranked_crops),
                    "crop_ids": [crop.crop_id for crop in result.ranked_crops],
                    "policy_version": result.deterministic_policy_version,
                },
            )
            return {
                "crop_ranking_result": result.model_dump(mode="json"),
                "current_stage": "crops_ranked",
                "data_origins": {
                    **state.get("data_origins", {}),
                    "ranking": DataOrigin.ESTIMATED.value,
                },
            }

        return await self._run_node(
            "rank_crops",
            {"deterministic": True},
            operation,
            step_type="calculation",
        )

    async def _request_crop_selection(self, state: AgriSenseState) -> NodeResult:
        ranking = CropRankingResponse.model_validate(state["crop_ranking_result"])
        evidence = [
            RagRetrievalResult.model_validate(item) for item in state.get("rag_evidence", [])
        ]

        async def operation() -> NodeResult:
            pending = {
                "type": "crop_selection",
                "message": "Please select one of the ranked crops.",
                "crops": [crop.model_dump(mode="json") for crop in ranking.ranked_crops],
                "weather": state.get("weather_observation", {}),
                "citations": [
                    {
                        "chunk_id": item.chunk_id,
                        "source_ids": item.source_ids,
                        "source_title": item.source_title,
                        "organization": item.organization,
                        "source_url": item.source_url,
                        "similarity_score": item.similarity_score,
                        "data_origin": item.data_origin.value,
                    }
                    for item in evidence
                ],
                "evidence_warning": (
                    None
                    if state.get("rag_confident")
                    else "Retrieved evidence confidence is below the configured threshold."
                ),
                "collected_intake": FarmerIntake.model_validate(state.get("intake", {})).model_dump(
                    mode="json", exclude_none=True
                ),
                "data_origins": state.get("data_origins", {}),
            }
            await self._emit(
                ProgressEventType.CROP_SELECTION_REQUIRED,
                name="request_crop_selection",
                status=AgentRunStatus.WAITING_FOR_INPUT.value,
                payload=pending,
            )
            return {
                "pending_input": pending,
                "current_stage": "waiting_for_crop_selection",
            }

        return await self._run_node(
            "request_crop_selection",
            {"candidate_count": len(ranking.ranked_crops)},
            operation,
        )

    async def _await_crop_selection(self, state: AgriSenseState) -> NodeResult:
        value = interrupt(state["pending_input"])
        crop_id = value.get("crop_id") if isinstance(value, dict) else None
        ranking = CropRankingResponse.model_validate(state["crop_ranking_result"])
        eligible = {
            crop.crop_id
            for crop in ranking.ranked_crops
            if crop.budget_status is BudgetStatus.WITHIN_BUDGET
        }
        if crop_id not in eligible:
            raise AgentServiceError(
                "invalid_crop_selection",
                "Select a ranked crop that is within the confirmed budget.",
            )
        return {
            "selected_crop_id": str(crop_id),
            "pending_input": None,
            "current_stage": "crop_selected",
        }

    async def _retrieve_selected_evidence(self, state: AgriSenseState) -> NodeResult:
        crop_id = cast(str, state["selected_crop_id"])
        intake = FarmerIntake.model_validate(state["intake"])
        query = (
            f"{crop_id} season calendar fertilizer irrigation harvest for {intake.target_season}"
        )

        async def operation() -> NodeResult:
            evidence = await self._call_tool(
                "neon_pgvector_crop_retrieval",
                {"crop_id": crop_id, "top_k": 8},
                lambda: self._services.retrieve_evidence(
                    query=query,
                    crop_id=crop_id,
                    top_k=8,
                ),
            )
            return {
                "selected_crop_evidence": [item.model_dump(mode="json") for item in evidence],
                "rag_confident": state.get("rag_confident", False)
                and bool(evidence)
                and max(
                    (item.similarity_score for item in evidence),
                    default=-1,
                )
                >= self._rag_min_similarity,
            }

        return await self._run_node(
            "retrieve_selected_evidence",
            {"crop_id": crop_id},
            operation,
            step_type="retrieval",
        )

    async def _build_season_plan(self, state: AgriSenseState) -> NodeResult:
        intake = FarmerIntake.model_validate(state["intake"])
        weather = WeatherObservation.model_validate(state["weather_observation"])
        planting_date_value = state.get("planting_date")
        planting_date = (
            date.fromisoformat(planting_date_value) if planting_date_value is not None else None
        )

        async def operation() -> NodeResult:
            result = await self._call_tool(
                "deterministic_season_calendar",
                {"crop_id": state["selected_crop_id"]},
                lambda: self._services.build_calendar(
                    crop_id=cast(str, state["selected_crop_id"]),
                    intake=intake,
                    weather=weather,
                    planting_date=planting_date,
                ),
            )
            await self._emit(
                ProgressEventType.SEASON_PLAN_CREATED,
                name="build_season_plan",
                status=AgentStepStatus.COMPLETED.value,
                payload={
                    "crop_id": result.crop_id,
                    "activity_count": len(result.activities),
                    "planting_date": (
                        result.planting_date.isoformat()
                        if result.planting_date is not None
                        else None
                    ),
                    "harvest_date": (
                        result.harvest_date.isoformat() if result.harvest_date is not None else None
                    ),
                    "planning_basis": result.planning_basis,
                },
            )
            return {
                "calendar_result": result.model_dump(mode="json"),
                "current_stage": "season_plan_created",
                "data_origins": {
                    **state.get("data_origins", {}),
                    "calendar": DataOrigin.ESTIMATED.value,
                },
            }

        return await self._run_node(
            "build_season_plan",
            {"deterministic": True},
            operation,
            step_type="calculation",
        )

    async def _calculate_finance(self, state: AgriSenseState) -> NodeResult:
        intake = FarmerIntake.model_validate(state["intake"])

        async def operation() -> NodeResult:
            result = await self._call_tool(
                "deterministic_finance",
                {"crop_id": state["selected_crop_id"]},
                lambda: self._services.calculate_finance(
                    crop_id=cast(str, state["selected_crop_id"]),
                    intake=intake,
                ),
            )
            await self._emit(
                ProgressEventType.FINANCE_CALCULATED,
                name="calculate_finance",
                status=AgentStepStatus.COMPLETED.value,
                payload={
                    "crop_id": result.crop_id,
                    "currency": "BDT",
                    "formula_version": result.formula_version,
                },
            )
            return {
                "finance_result": result.model_dump(mode="json"),
                "current_stage": "finance_calculated",
                "data_origins": {
                    **state.get("data_origins", {}),
                    "finance": DataOrigin.ESTIMATED.value,
                },
            }

        return await self._run_node(
            "calculate_finance",
            {"deterministic": True},
            operation,
            step_type="calculation",
        )

    async def _explain(self, state: AgriSenseState) -> NodeResult:
        calendar = CalendarResult.model_validate(state["calendar_result"])
        finance = FinancialProjectionResult.model_validate(state["finance_result"])
        ranking = CropRankingResponse.model_validate(state["crop_ranking_result"])
        evidence = [
            RagRetrievalResult.model_validate(item)
            for item in [
                *state.get("rag_evidence", []),
                *state.get("selected_crop_evidence", []),
            ]
        ]
        evidence = _dedupe_evidence(evidence)

        async def operation() -> NodeResult:
            model_warning: str | None = None
            try:
                explanation, metadata = await self._models.generate(
                    task=ModelTask.FINAL_EXPLANATION,
                    prompt=_explanation_prompt(state, ranking, calendar, finance, evidence),
                    output_type=FinalExplanation,
                )
            except AllModelProvidersFailed:
                explanation = _deterministic_fallback_explanation(
                    state,
                    calendar,
                    finance,
                )
                metadata = None
                model_warning = (
                    "OpenAI explanation was unavailable, so the verified deterministic "
                    "results are shown without generated prose."
                )
            source_ids = sorted(
                {
                    *calendar.source_ids,
                    *finance.source_ids,
                    *(source for item in evidence for source in item.source_ids),
                }
            )
            citations = [
                {
                    "chunk_id": item.chunk_id,
                    "source_ids": item.source_ids,
                    "source_title": item.source_title,
                    "organization": item.organization,
                    "source_url": item.source_url,
                    "similarity_score": item.similarity_score,
                    "data_origin": item.data_origin.value,
                }
                for item in evidence
            ]
            warning_parts = [
                part
                for part in (
                    (
                        None
                        if state.get("rag_confident")
                        else (
                            "Retrieved evidence confidence is below the configured threshold. "
                            "The deterministic calculations are preserved, but agronomic "
                            "explanation requires source review."
                        )
                    ),
                    explanation.evidence_warning,
                    model_warning,
                )
                if part
            ]
            warning = " ".join(warning_parts) or None
            calls = [*state.get("model_calls", [])]
            if metadata is not None:
                calls.append(metadata.safe_dict())
            explanation_origin = (
                DataOrigin.FALLBACK
                if metadata is None or metadata.fallback_reason is not None
                else DataOrigin.LIVE
            )
            final_response = {
                "message": _format_farmer_explanation(explanation.message),
                "highlights": explanation.highlights,
                "evidence_warning": warning,
                "selected_crop_id": state["selected_crop_id"],
                "crop_ranking": ranking.model_dump(mode="json"),
                "season_plan": calendar.model_dump(mode="json"),
                "finance": finance.model_dump(mode="json"),
                "weather": state["weather_observation"],
                "citations": citations,
                "source_ids": source_ids,
                "collected_intake": FarmerIntake.model_validate(state.get("intake", {})).model_dump(
                    mode="json", exclude_none=True
                ),
                "data_origins": {
                    **state.get("data_origins", {}),
                    "explanation": explanation_origin.value,
                },
            }
            await self._emit(
                ProgressEventType.FINAL_RESPONSE_CREATED,
                name="explain",
                status=AgentStepStatus.COMPLETED.value,
                payload={
                    "selected_crop_id": state["selected_crop_id"],
                    "citation_count": len(citations),
                },
            )
            return {
                "model_calls": calls,
                "final_response": final_response,
                "current_stage": "explained",
            }

        return await self._run_node(
            "explain",
            {
                "deterministic_results_only": True,
                "citation_count": len(evidence),
            },
            operation,
        )

    async def _persist_results(self, state: AgriSenseState) -> NodeResult:
        async def operation() -> NodeResult:
            await self._context_repository.persist_completed(state)
            return {"current_stage": "completed"}

        return await self._run_node(
            "persist_results",
            {"tables": ["memory", "recommendations", "season_plan", "finance", "trace"]},
            operation,
            step_type="persistence",
        )

    def _route_after_missing(
        self,
        state: AgriSenseState,
    ) -> Literal["ask_followup", "resolve_location"]:
        return "ask_followup" if state.get("missing_fields") else "resolve_location"

    def _route_after_location(
        self,
        state: AgriSenseState,
    ) -> Literal["await_location_confirmation", "fetch_weather", "persist_waiting"]:
        if state.get("missing_fields"):
            return "persist_waiting"
        return (
            "await_location_confirmation"
            if (state.get("pending_input") or {}).get("type") == "location_confirmation"
            else "fetch_weather"
        )

    def _route_after_ranking(
        self,
        state: AgriSenseState,
    ) -> Literal["request_crop_selection", "persist_waiting"]:
        return "request_crop_selection" if state.get("crop_ranking_result") else "persist_waiting"

    async def _run_node(
        self,
        name: str,
        safe_input: dict[str, Any],
        operation: NodeOperation,
        *,
        step_type: str = "node",
    ) -> NodeResult:
        step = await self._repository.start_step(
            run_id=self._run_id,
            sequence=self._next_step_sequence(),
            step_type=step_type,
            name=name,
            safe_input=_safe_payload(safe_input),
        )
        started = monotonic()
        await self._emit(
            ProgressEventType.NODE_STARTED,
            name=name,
            status=AgentStepStatus.STARTED.value,
            payload=_safe_payload(safe_input),
        )
        try:
            output = await operation()
        except Exception as exc:
            await self._repository.finish_step(
                step.id,
                status=AgentStepStatus.FAILED,
                duration_ms=_duration_ms(started),
                error_class=type(exc).__name__,
                error_message=_safe_error_message(exc),
            )
            await self._emit(
                ProgressEventType.NODE_FAILED,
                name=name,
                status=AgentStepStatus.FAILED.value,
                payload={"error": _safe_error_message(exc)},
            )
            raise
        safe_output = _safe_payload(output)
        await self._repository.finish_step(
            step.id,
            status=AgentStepStatus.COMPLETED,
            safe_output=safe_output,
            duration_ms=_duration_ms(started),
        )
        await self._emit(
            ProgressEventType.NODE_COMPLETED,
            name=name,
            status=AgentStepStatus.COMPLETED.value,
            payload=_summary_payload(safe_output),
        )
        return output

    async def _call_tool[ToolResultT](
        self,
        name: str,
        safe_input: dict[str, Any],
        invoke: Callable[[], Awaitable[ToolResultT]],
    ) -> ToolResultT:
        self._tool_calls += 1
        if self._tool_calls > self._max_tool_calls:
            raise AgentServiceError(
                "tool_limit_exceeded",
                "The workflow reached its external tool-call limit.",
            )
        step = await self._repository.start_step(
            run_id=self._run_id,
            sequence=self._next_step_sequence(),
            step_type="tool",
            name=name,
            safe_input=_safe_payload(safe_input),
        )
        started = monotonic()
        await self._emit(
            ProgressEventType.TOOL_STARTED,
            name=name,
            status=AgentStepStatus.STARTED.value,
            payload=_safe_payload(safe_input),
        )
        try:
            async with asyncio.timeout(20):
                result = await invoke()
        except Exception as exc:
            await self._repository.finish_step(
                step.id,
                status=AgentStepStatus.FAILED,
                duration_ms=_duration_ms(started),
                error_class=type(exc).__name__,
                error_message=_safe_error_message(exc),
            )
            await self._emit(
                ProgressEventType.TOOL_FAILED,
                name=name,
                status=AgentStepStatus.FAILED.value,
                payload={"error": _safe_error_message(exc)},
            )
            raise
        output = _model_or_list_dump(result)
        source_metadata = _source_metadata(output)
        trace_output = (
            output
            if isinstance(output, dict)
            else {"items": output}
            if isinstance(output, list)
            else {"value": output}
        )
        await self._repository.finish_step(
            step.id,
            status=AgentStepStatus.COMPLETED,
            safe_output=_safe_payload(trace_output),
            source_metadata=source_metadata,
            duration_ms=_duration_ms(started),
        )
        await self._emit(
            ProgressEventType.TOOL_COMPLETED,
            name=name,
            status=AgentStepStatus.COMPLETED.value,
            payload={"source_metadata": source_metadata},
        )
        return result

    async def _fail(
        self,
        state: AgriSenseState,
        exc: Exception,
    ) -> AgriSenseState:
        code = getattr(exc, "code", "workflow_error")
        code_value = getattr(code, "value", str(code))
        message = getattr(
            exc,
            "safe_message",
            "The workflow could not complete this run.",
        )
        safe_output = {
            "message": str(message),
            "retryable": bool(getattr(exc, "retryable", False)),
            "error_code": code_value,
            "collected_intake": FarmerIntake.model_validate(state.get("intake", {})).model_dump(
                mode="json", exclude_none=True
            ),
        }
        run = await self._repository.get_run(self._run_id)
        if run is not None:
            await self._context_repository.mark_failed(run.conversation_id)
        await self._repository.update_run(
            self._run_id,
            status=AgentRunStatus.FAILED,
            safe_input=(
                {
                    **run.safe_input,
                    "_event_cursor": self._event_sequence + 2,
                }
                if run is not None
                else None
            ),
            safe_output=safe_output,
            error_code=code_value,
            error_message=str(message),
        )
        await self._emit(
            ProgressEventType.FAILED,
            name="agrisense_tier0",
            status=AgentRunStatus.FAILED.value,
            payload={"error_code": code_value},
        )
        await self._emit(
            ProgressEventType.RUN_FAILED,
            name="agrisense_tier0",
            status=AgentRunStatus.FAILED.value,
            payload=safe_output,
        )
        return {**state, "errors": [safe_output], "final_response": safe_output}

    async def _emit_location_confirmed(self, location: dict[str, Any]) -> None:
        safe = ConfirmedLocation.model_validate(location)
        await self._emit(
            ProgressEventType.LOCATION_CONFIRMED,
            name="location_confirmed",
            status=AgentStepStatus.COMPLETED.value,
            payload={
                "display_name": safe.display_name,
                "latitude": str(safe.latitude),
                "longitude": str(safe.longitude),
                "provider": safe.provider,
            },
        )

    def _next_step_sequence(self) -> int:
        sequence = self._step_sequence
        self._step_sequence += 1
        return sequence

    async def _emit(
        self,
        event: ProgressEventType,
        *,
        name: str,
        status: str,
        payload: dict[str, Any],
    ) -> None:
        progress = ProgressEvent(
            event=event,
            run_id=self._run_id,
            sequence=self._event_sequence,
            occurred_at=datetime.now(UTC),
            name=name,
            status=status,
            payload=_safe_payload(payload),
        )
        self._event_sequence += 1
        await self._emit_sink(progress)


async def stream_workflow(
    *,
    run_id: UUID,
    repository: TraceRepository,
    context_repository: ConversationContextRepository,
    services: AgentServices,
    models: ModelRouter,
    checkpointer: BaseCheckpointSaver[Any],
    initial_state: AgriSenseState | None,
    rag_min_similarity: float,
    max_tool_calls: int,
    max_graph_steps: int,
    total_timeout_seconds: float,
    resume: dict[str, Any] | None = None,
) -> AsyncIterator[ProgressEvent]:
    queue: asyncio.Queue[ProgressEvent | None] = asyncio.Queue()

    async def emit(event: ProgressEvent) -> None:
        await queue.put(event)

    workflow = Tier0Workflow(
        run_id=run_id,
        repository=repository,
        context_repository=context_repository,
        services=services,
        models=models,
        checkpointer=checkpointer,
        emit=emit,
        rag_min_similarity=rag_min_similarity,
        max_tool_calls=max_tool_calls,
        max_graph_steps=max_graph_steps,
        total_timeout_seconds=total_timeout_seconds,
    )

    async def execute() -> None:
        try:
            await workflow.execute(initial_state, resume=resume)
        finally:
            await queue.put(None)

    task = asyncio.create_task(execute())
    try:
        while True:
            event = await queue.get()
            if event is None:
                break
            yield event
        await task
    finally:
        if not task.done():
            await _finish_bounded_producer(task)


async def _finish_bounded_producer(task: asyncio.Task[None]) -> None:
    cancellation_received = False
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            if task.cancelled():
                raise
            cancellation_received = True
            current = asyncio.current_task()
            if current is not None:
                current.uncancel()
    await task
    if cancellation_received:
        raise asyncio.CancelledError()


def _merge_intake(base: FarmerIntake, newer: FarmerIntake) -> FarmerIntake:
    values = base.model_dump()
    for key, value in newer.model_dump().items():
        if value is not None:
            values[key] = value
    return FarmerIntake.model_validate(values)


def _merge_extracted_intake(
    current: FarmerIntake,
    extraction: IntakeExtraction,
    *,
    block_target_season: bool = False,
) -> FarmerIntake:
    """Fill only missing fields that the model explicitly identified."""
    values = current.model_dump()
    extracted = extraction.intake.model_dump()
    for key in extraction.explicit_fields:
        if key == "target_season" and block_target_season:
            continue
        if values[key] is None and extracted[key] is not None:
            values[key] = extracted[key]
    return FarmerIntake.model_validate(values)


@dataclass(frozen=True)
class SeasonMentionAnalysis:
    positive_season: TargetSeason | None
    has_negated_season: bool


_SEASON_ALIAS_PATTERN = re.compile(
    r"\b(?:(?P<kharif_2>kharif[\s-]*(?:2|ii)|aman|monsoon|rainy[\s-]+season)"
    r"|(?P<kharif_1>kharif[\s-]*(?:1|i)|aus|pre[\s-]*monsoon)"
    r"|(?P<rabi>rabi|winter|dry[\s-]+season|boro))\b",
    re.IGNORECASE,
)
_SEASON_REJECTION_PATTERN = re.compile(
    r"(?:\bno\b|\bnot\b|\bnever\b|\bdo\s+not\s+want\b|"
    r"\bdon['’]?t\s+want\b|\bdont\s+want\b|\bavoid\b|"
    r"\bexclud(?:e|ing)\b|\bwithout\b)"
    r"(?:\s+\w+){0,3}\s*$",
    re.IGNORECASE,
)
_SEASON_CLAUSE_BOUNDARY = re.compile(r"[,.;:!?]|\bbut\b", re.IGNORECASE)


def _analyze_season_mentions(message: str) -> SeasonMentionAnalysis:
    """Return the first positive season and whether any season was rejected."""
    message = message.replace("\u2019", "'")
    positive: TargetSeason | None = None
    has_negated = False
    for match in _SEASON_ALIAS_PATTERN.finditer(message):
        prefix = message[: match.start()]
        boundaries = list(_SEASON_CLAUSE_BOUNDARY.finditer(prefix))
        clause_prefix = prefix[boundaries[-1].end() :] if boundaries else prefix
        if _SEASON_REJECTION_PATTERN.search(clause_prefix):
            has_negated = True
            continue
        if positive is None:
            alias = (
                "Kharif 2"
                if match.lastgroup == "kharif_2"
                else ("Kharif 1" if match.lastgroup == "kharif_1" else "Rabi")
            )
            positive = normalize_target_season(alias)
    return SeasonMentionAnalysis(
        positive_season=positive,
        has_negated_season=has_negated,
    )


def _apply_positive_season(
    current: FarmerIntake,
    positive_season: TargetSeason | None,
) -> FarmerIntake:
    if current.target_season is not None or positive_season is None:
        return current
    values = current.model_dump()
    values["target_season"] = positive_season
    return FarmerIntake.model_validate(values)


def _reply_to_field(value: object) -> RequiredIntakeField | None:
    return value if value in REQUIRED_INTAKE_FIELDS else None


def _merge_constrained_reply(
    current: FarmerIntake,
    reply_to_field: RequiredIntakeField | None,
    message: str,
) -> tuple[FarmerIntake, str | None] | None:
    """Validate categorical replies deterministically and repeat invalid choices."""
    normalizers = {
        "soil_type": normalize_soil_type,
        "water_availability": normalize_water_availability,
        "target_season": normalize_target_season,
    }
    if reply_to_field not in normalizers:
        return None
    try:
        normalized = normalizers[reply_to_field](message)
    except ValueError as exc:
        return current, str(exc)
    values = current.model_dump()
    values[reply_to_field] = normalized
    return FarmerIntake.model_validate(values), None


def _intake_prompt(
    message: str,
    current: FarmerIntake,
    language: str,
    *,
    reply_to_field: RequiredIntakeField | None,
) -> str:
    confirmed = current.model_dump(mode="json", exclude_none=True)
    reply_context = (
        f"This message answers the requested field '{reply_to_field}'. "
        if reply_to_field is not None
        else ""
    )
    return (
        "Extract explicitly stated farmer facts from a short, possibly vague or colloquial "
        "Bangladesh farming message into the supplied JSON schema. "
        "Never guess missing values. Keep absent values null. "
        "A rejected or negated season is not the selected season. For example, "
        "'I do not want winter crops' must leave target_season null. Never infer a "
        "different season from a rejected season. "
        "Set explicit_fields to exactly the field names supported by the message. "
        "Do not repeat a field in explicit_fields when its value is absent. "
        "Understand common expressions such as one lakh BDT, bigha, tube-well irrigation, "
        "winter/Boro as Rabi, Aus/pre-monsoon as Kharif 1, and Aman/monsoon as Kharif 2. "
        "Output target_season only as Rabi, Kharif 1, or Kharif 2. "
        "Return budget as a numeric BDT amount without currency words. "
        "Return farm size as a numeric value with its separate unit. "
        f"{reply_context}"
        f"Language: {language}. Already confirmed JSON must not be changed: "
        f"{json.dumps(confirmed, ensure_ascii=False)}. "
        f"Farmer message: {message}"
    )


def _deterministic_fallback_explanation(
    state: AgriSenseState,
    calendar: CalendarResult,
    finance: FinancialProjectionResult,
) -> FinalExplanation:
    weather = WeatherObservation.model_validate(state["weather_observation"])
    planting_window_start = _format_month_day(calendar.planting_window_start)
    planting_window_end = _format_month_day(calendar.planting_window_end)
    return FinalExplanation(
        message=(
            f"{calendar.crop} is selected using the supported planting window "
            f"{planting_window_start} to {planting_window_end}. "
            f"The {weather.data_origin.value} weather result used {weather.temperature_c} °C and "
            f"{weather.forecast_precipitation_mm} mm precipitation. "
            f"Structured calculations estimate BDT {finance.total_cost_bdt:,.2f} total cost, "
            f"BDT {finance.net_profit_bdt:,.2f} net profit, and "
            f"{finance.roi_percent}% ROI."
        ),
        highlights=[
            (
                f"{len(calendar.activities)} dated activities were generated."
                if calendar.planting_date is not None
                else (
                    f"{len(calendar.activities)} activities use a structured planting "
                    "window and relative timing."
                )
            ),
            (f"Break-even price is BDT {finance.break_even_price_bdt_per_kg:,.2f} per kg."),
            "All scores, dates, and money values come from deterministic services.",
        ],
        citation_ids=[],
        evidence_warning=None,
    )


def _format_month_day(value: str) -> str:
    try:
        parsed = datetime.strptime(value, "%m-%d")
    except ValueError:
        return value
    return f"{parsed.strftime('%B')} {parsed.day}"


def _format_farmer_explanation(message: str) -> str:
    """Normalize model prose into deterministic farmer-readable display text."""

    def replace_month_day(match: re.Match[str]) -> str:
        month, day = match.groups()
        try:
            parsed = datetime(2000, int(month), int(day))
        except ValueError:
            return match.group(0)
        return f"{parsed.strftime('%B')} {parsed.day}"

    def replace_decimal(match: re.Match[str]) -> str:
        return f"{float(match.group(0)):,.2f}"

    formatted = re.sub(
        r"\b(0?[1-9]|1[0-2])-(0?[1-9]|[12]\d|3[01])\b",
        replace_month_day,
        message,
    )
    formatted = re.sub(
        r"(?<![\w.])-?\d+\.\d+(?!\d)",
        replace_decimal,
        formatted,
    )
    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", formatted.strip())
        if sentence.strip()
    ]
    if len(sentences) < 2:
        return formatted

    groups: dict[str, list[str]] = {
        "Recommendation": [],
        "Financial outlook": [],
        "Season plan": [],
        "Field cautions": [],
    }
    for sentence in sentences:
        normalized = sentence.casefold()
        if any(term in normalized for term in ("selected crop", "ranks", "suitability score")):
            heading = "Recommendation"
        elif any(
            term in normalized
            for term in (
                "budget",
                "estimated cost",
                "expected yield",
                "estimated profit",
                "net profit",
                "revenue",
                "roi",
                "break-even",
                "planned area",
            )
        ):
            heading = "Financial outlook"
        elif any(
            term in normalized
            for term in (
                "planting",
                "sowing",
                "prepare land",
                "fertilizer",
                "irrigation",
                "harvest",
            )
        ):
            heading = "Season plan"
        elif any(
            term in normalized
            for term in (
                "weather",
                "temperature",
                "precipitation",
                "rain",
                "soil",
                "risk",
                "evidence",
                "waterlogged",
            )
        ):
            heading = "Field cautions"
        else:
            heading = "Recommendation"
        groups[heading].append(sentence)

    return "\n\n".join(
        f"{heading}\n{' '.join(group)}" for heading, group in groups.items() if group
    )


def _explanation_prompt(
    state: AgriSenseState,
    ranking: CropRankingResponse,
    calendar: CalendarResult,
    finance: FinancialProjectionResult,
    evidence: list[RagRetrievalResult],
) -> str:
    selected_crop_id = state["selected_crop_id"]
    selected_crop = next(
        (
            crop.model_dump(mode="json")
            for crop in ranking.ranked_crops
            if crop.crop_id == selected_crop_id
        ),
        {"crop_id": selected_crop_id},
    )
    immutable = {
        "selected_crop_id": selected_crop_id,
        "weather": state["weather_observation"],
        "selected_crop": selected_crop,
        "calendar": calendar.model_dump(mode="json"),
        "finance": finance.model_dump(mode="json"),
        "evidence": [
            {
                "chunk_id": item.chunk_id,
                "source_ids": item.source_ids,
                "content": item.content[:600],
                "source_title": item.source_title,
                "organization": item.organization,
                "similarity_score": round(item.similarity_score, 3),
            }
            for item in _dedupe_evidence(evidence)
        ],
        "evidence_confident": state.get("rag_confident", False),
    }
    return (
        "Write a concise farmer-friendly explanation from the immutable JSON facts below. "  # noqa: S608 -- model prompt, not SQL
        "Do not calculate, modify, infer, or replace any numeric value, crop score, date, "
        "or source ID. Cite only supplied chunk_id values from evidence in citation_ids. "
        "Present dates in human-readable month-name format and every BDT amount with comma "
        "grouping and exactly two decimal places; format all other decimal measurements "
        "to two decimal places. Organize the message into short recommendation, financial "
        "outlook, season plan, and field-caution sections. This is display formatting only. "
        "If evidence_confident is false, state that agronomic evidence needs review. "
        "Keep the message under 400 words and highlights to 3 items. "
        "Return only the requested JSON schema. "
        + "FACTS="
        + json.dumps(immutable, ensure_ascii=False)
    )


def _dedupe_evidence(evidence: list[RagRetrievalResult]) -> list[RagRetrievalResult]:
    deduped: list[RagRetrievalResult] = []
    seen: set[str] = set()
    for item in evidence:
        if item.chunk_id in seen:
            continue
        seen.add(item.chunk_id)
        deduped.append(item)
    return deduped


def _model_or_list_dump(value: Any) -> Any:
    if isinstance(value, list):
        return [
            item.model_dump(mode="json") if hasattr(item, "model_dump") else item for item in value
        ]
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return value


def _source_metadata(value: Any) -> dict[str, Any]:
    if isinstance(value, list):
        return {
            "source_ids": sorted(
                {
                    source
                    for item in value
                    if isinstance(item, dict)
                    for source in item.get("source_ids", [])
                }
            )
        }
    if isinstance(value, dict):
        return {
            "source_ids": value.get("source_ids", []),
            "provider": value.get("provider_meta", {}).get("provider")
            if isinstance(value.get("provider_meta"), dict)
            else None,
        }
    return {}


def _safe_payload(value: Any) -> Any:
    if isinstance(value, dict):
        safe: dict[str, Any] = {}
        for key, item in value.items():
            lowered = str(key).casefold()
            if any(
                secret in lowered
                for secret in (
                    "api_key",
                    "authorization",
                    "database_url",
                    "password",
                    "token",
                    "credential",
                )
            ):
                safe[str(key)] = "[redacted]"
            else:
                safe[str(key)] = _safe_payload(item)
        return safe
    if isinstance(value, list):
        return [_safe_payload(item) for item in value]
    return value


def _summary_payload(value: dict[str, Any]) -> dict[str, Any]:
    return {
        "keys": sorted(value),
        "item_counts": {
            key: len(item) for key, item in value.items() if isinstance(item, (list, dict))
        },
    }


def _safe_error_message(exc: Exception) -> str:
    return str(
        getattr(
            exc,
            "safe_message",
            "The workflow step failed.",
        )
    )


def _duration_ms(started: float) -> int:
    return max(0, round((monotonic() - started) * 1000))


def _optional_text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _optional_int(value: object) -> int | None:
    return value if isinstance(value, int) and value >= 0 else None
