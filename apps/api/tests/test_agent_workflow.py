from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from langgraph.checkpoint.memory import InMemorySaver

from agrisense_api.agent.checkpoint import get_graph_checkpointer
from agrisense_api.agent.context import (
    ConversationContext,
    InMemoryConversationContextRepository,
)
from agrisense_api.agent.model_routing import ModelRouter
from agrisense_api.agent.workflow import (
    _format_farmer_explanation,
    _intake_prompt,
    stream_workflow,
)
from agrisense_api.api.routes.agent import (
    get_agent_services,
    get_context_repository,
    get_model_router,
)
from agrisense_api.core.config import Settings
from agrisense_api.engines.errors import DeterministicEngineError, EngineErrorCode
from agrisense_api.engines.schemas import CropRankingResponse, WeatherObservation
from agrisense_api.main import create_app
from agrisense_api.schemas.agent import AgentRunStatus, ConfirmedLocation
from agrisense_api.schemas.intake import FarmerIntake
from agrisense_api.schemas.location import LocationCandidate
from agrisense_api.schemas.weather import WeatherResult
from agrisense_api.tracing.repository import get_trace_repository
from tests.support.tier0 import (
    ScriptedModelProvider,
    Tier0TestServices,
    retryable_timeout,
)
from tests.support.tracing import MemoryTraceRepository


def _complete_payload(conversation_id: str) -> dict[str, Any]:
    return {
        "conversation_id": conversation_id,
        "message": "Recommend crops for my complete farm profile.",
        "language": "en",
        "planting_date": "2026-11-15",
        "confirmed_location": {
            "display_name": "Rangpur, Bangladesh",
            "latitude": 25.7439,
            "longitude": 89.2752,
            "provider": "farmer-confirmed",
        },
        "intake": {
            "location": "Rangpur",
            "farm_size": {"value": 2, "unit": "acre"},
            "soil_type": "loam",
            "water_availability": "reliable tube well",
            "budget": 75000,
            "target_season": "Rabi",
        },
    }


@asynccontextmanager
async def _agent_client(
    *,
    services: Tier0TestServices | None = None,
    primary: ScriptedModelProvider | None = None,
    fallback: ScriptedModelProvider | None = None,
) -> AsyncIterator[
    tuple[
        AsyncClient,
        MemoryTraceRepository,
        InMemoryConversationContextRepository,
        Tier0TestServices,
    ]
]:
    conversation_id = uuid4()
    user_id = uuid4()
    farm_id = uuid4()
    repository = MemoryTraceRepository()
    context_repository = InMemoryConversationContextRepository(
        ConversationContext(
            conversation_id=conversation_id,
            user_id=user_id,
            farm_id=farm_id,
            intake=FarmerIntake(),
        )
    )
    real_engines = services or Tier0TestServices()
    primary_provider = primary or ScriptedModelProvider("primary")
    fallback_provider = fallback or ScriptedModelProvider("fallback")
    models = ModelRouter(
        providers={"primary": primary_provider, "fallback": fallback_provider},
        intake_provider="primary",
        final_provider="primary",
        fallback_provider="fallback",
        timeout_seconds=1,
        max_attempts=1,
    )
    checkpointer = InMemorySaver()
    app = create_app(Settings(app_env="test", database_url=None))
    app.dependency_overrides[get_trace_repository] = lambda: repository
    app.dependency_overrides[get_context_repository] = lambda: context_repository
    app.dependency_overrides[get_agent_services] = lambda: real_engines
    app.dependency_overrides[get_model_router] = lambda: models
    app.dependency_overrides[get_graph_checkpointer] = lambda: checkpointer
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        client.headers["x-test-conversation-id"] = str(conversation_id)
        yield client, repository, context_repository, real_engines


def _event_names(response_text: str) -> list[str]:
    return [
        line.removeprefix("event: ")
        for line in response_text.splitlines()
        if line.startswith("event: ")
    ]


async def _create_and_stream(
    client: AsyncClient,
    payload: dict[str, Any],
) -> tuple[str, list[str], str]:
    create_response = await client.post("/api/v1/agent/runs", json=payload)
    assert create_response.status_code == 202, create_response.text
    run_id = create_response.json()["run_id"]
    stream_response = await client.get(f"/api/v1/agent/runs/{run_id}/events")
    assert stream_response.status_code == 200
    assert stream_response.headers["content-type"].startswith("text/event-stream")
    return run_id, _event_names(stream_response.text), stream_response.text


def _event_records(response_text: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for frame in response_text.replace("\r\n", "\n").split("\n\n"):
        data = "\n".join(
            line.removeprefix("data:").strip()
            for line in frame.splitlines()
            if line.startswith("data:")
        )
        if data:
            records.append(json.loads(data))
    return records


def _conversation_id(client: AsyncClient) -> str:
    return client.headers["x-test-conversation-id"]


class DelayedTier0TestServices(Tier0TestServices):
    async def fetch_weather(self, location: ConfirmedLocation) -> WeatherResult:
        await asyncio.sleep(0.05)
        return await super().fetch_weather(location)


class InsufficientSeasonServices(Tier0TestServices):
    async def rank_crops(
        self,
        *,
        intake: FarmerIntake,
        weather: WeatherObservation,
    ) -> CropRankingResponse:
        del weather
        self.calls.append("ranking")
        raise DeterministicEngineError(
            code=EngineErrorCode.INSUFFICIENT_CANDIDATES,
            message="Fewer than three crops match the requested season.",
            details={
                "requested_season": str(intake.target_season),
                "eligible_count": 2,
                "season_compatible_count": 2,
                "blocked_crops": ["aman-rice"],
            },
        )


class NoLocationMatchServices(Tier0TestServices):
    async def search_locations(self, location_text: str) -> list[LocationCandidate]:
        del location_text
        self.calls.append("location")
        return []


async def test_incomplete_intake_asks_one_targeted_follow_up() -> None:
    async with _agent_client() as (client, _, context, services):
        payload = {
            "conversation_id": _conversation_id(client),
            "message": "I farm in Rangpur.",
            "intake": {"location": "Rangpur"},
        }
        run_id, events, _ = await _create_and_stream(client, payload)
        run = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert "intake_started" in events
    assert "missing_fields_detected" in events
    assert events[-1] == "input.required"
    assert run["status"] == "waiting_for_input"
    assert run["safe_output"]["requested_field"] == "farm_size"
    assert len(run["safe_output"]["missing_fields"]) == 5
    assert run["safe_output"]["collected_intake"]["location"] == "Rangpur"
    assert all(
        run["safe_output"]["collected_intake"][field] is None
        for field in (
            "farm_size",
            "soil_type",
            "water_availability",
            "budget",
            "target_season",
        )
    )
    assert services.calls == []
    assert len(context.waiting_states) == 1


async def test_unknown_location_reasks_without_losing_other_intake() -> None:
    services = NoLocationMatchServices()
    async with _agent_client(services=services) as (client, _, context, _):
        payload = _complete_payload(_conversation_id(client))
        payload.pop("confirmed_location")
        payload["intake"]["location"] = "somewhere beyond Rangpur"
        run_id, events, _ = await _create_and_stream(client, payload)
        run = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    collected = run["safe_output"]["collected_intake"]
    assert run["status"] == "waiting_for_input"
    assert run["safe_output"]["requested_field"] == "location"
    assert run["safe_output"]["missing_fields"] == ["location"]
    assert "Which upazila and district" in run["safe_output"]["message"]
    assert collected["location"] is None
    assert collected["farm_size"] == {"value": "2", "unit": "acre"}
    assert collected["soil_type"] == "loam"
    assert collected["water_availability"] == "reliable tube well"
    assert collected["budget"] == "75000"
    assert collected["target_season"] == "Rabi"
    assert events[-1] == "input.required"
    assert services.calls == ["location"]
    assert len(context.waiting_states) == 1


async def test_structured_reply_to_field_skips_model_extraction() -> None:
    provider = ScriptedModelProvider(
        "primary",
        intake_payload={"location": "A location the model must not use"},
    )
    async with _agent_client(primary=provider) as (client, _, _, services):
        payload = {
            "conversation_id": _conversation_id(client),
            "message": "Mymensingh Sadar, Mymensingh",
            "reply_to_field": "location",
            "intake": {"location": "Mymensingh Sadar, Mymensingh"},
        }
        run_id, events, _ = await _create_and_stream(client, payload)
        run = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert provider.calls == []
    assert run["status"] == "waiting_for_input"
    assert run["safe_output"]["requested_field"] == "farm_size"
    assert events[-1] == "input.required"
    assert services.calls == []


async def test_complete_intake_can_be_extracted_from_fake_structured_model() -> None:
    provider = ScriptedModelProvider(
        "primary",
        intake_payload={
            "location": "Rangpur",
            "farm_size": {"value": 2, "unit": "acre"},
            "soil_type": "loam",
            "water_availability": "reliable tube well",
            "budget": 75000,
            "target_season": "Rabi",
        },
    )
    async with _agent_client(primary=provider) as (client, _, _, _):
        payload = {
            "conversation_id": _conversation_id(client),
            "message": "All six required farm facts are stated explicitly.",
            "planting_date": "2026-11-15",
            "confirmed_location": {
                "display_name": "Rangpur, Bangladesh",
                "latitude": 25.7439,
                "longitude": 89.2752,
                "provider": "farmer-confirmed",
            },
            "intake": {},
        }
        run_id, events, _ = await _create_and_stream(client, payload)
        waiting = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert waiting["safe_output"]["type"] == "crop_selection"
    assert waiting["safe_output"]["collected_intake"] == {
        "location": "Rangpur",
        "farm_size": {"value": "2", "unit": "acre"},
        "soil_type": "loam",
        "water_availability": "reliable tube well",
        "budget": "75000",
        "target_season": "Rabi",
    }
    assert "missing_fields_detected" in events
    assert "crops_ranked" in events


async def test_crop_selection_interrupt_resume_checkpoint_and_full_backend_flow() -> None:
    async with _agent_client() as (client, repository, context, services):
        conversation_id = _conversation_id(client)
        run_id, first_events, first_stream_text = await _create_and_stream(
            client,
            _complete_payload(conversation_id),
        )
        waiting = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        selected_crop_id = waiting["safe_output"]["crops"][0]["crop_id"]
        waiting_replay = await client.get(f"/api/v1/agent/runs/{run_id}/events")

        selection = await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": selected_crop_id},
        )
        assert selection.status_code == 202
        assert selection.json()["run_id"] == run_id
        duplicate = await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": selected_crop_id},
        )
        conflicting = await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": waiting["safe_output"]["crops"][1]["crop_id"]},
        )
        assert duplicate.status_code == 202
        assert duplicate.json()["run_id"] == run_id
        assert conflicting.status_code == 409
        second_stream = await client.get(f"/api/v1/agent/runs/{run_id}/events")
        second_events = _event_names(second_stream.text)
        final = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        completed_duplicate = await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": selected_crop_id},
        )
        stale_selection = await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": waiting["safe_output"]["crops"][1]["crop_id"]},
        )
        completed_replay = await client.get(f"/api/v1/agent/runs/{run_id}/events")
        completed_replay_again = await client.get(f"/api/v1/agent/runs/{run_id}/events")
        no_duplicate_replay = await client.get(
            f"/api/v1/agent/runs/{run_id}/events",
            headers={
                "Last-Event-ID": str(
                    max(record["sequence"] for record in _event_records(second_stream.text))
                )
            },
        )
        trace = (await client.get(f"/api/v1/agent/runs/{run_id}/trace")).json()

    assert waiting["status"] == "waiting_for_input"
    assert "crop_selection_required" in first_events
    assert first_events[-1] == "input.required"
    assert len(waiting["safe_output"]["crops"]) == 3
    assert _event_names(waiting_replay.text)[-1] == "input.required"
    assert waiting["safe_output"]["crops"][0]["score_breakdown"]
    assert waiting["safe_output"]["weather"]["temperature_c"]
    assert waiting["safe_output"]["citations"][0]["source_title"]
    assert second_events[-2:] == ["completed", "run.completed"]
    assert completed_duplicate.status_code == 202
    assert completed_duplicate.json()["status"] == "completed"
    assert stale_selection.status_code == 409
    milestones = first_events + second_events
    ordered = [
        "intake_started",
        "missing_fields_detected",
        "location_confirmed",
        "weather_fetched",
        "rag_retrieved",
        "crops_ranked",
        "crop_selection_required",
        "season_plan_created",
        "finance_calculated",
        "final_response_created",
        "completed",
    ]
    assert [event for event in milestones if event in ordered] == ordered
    replayed_events = _event_names(completed_replay.text)
    assert [event for event in replayed_events if event in ordered] == ordered
    assert replayed_events[-2:] == ["completed", "run.completed"]
    assert "failed" not in replayed_events
    first_records = _event_records(first_stream_text)
    second_records = _event_records(second_stream.text)
    first_sequences = [record["sequence"] for record in first_records]
    second_sequences = [record["sequence"] for record in second_records]
    waiting_replay_sequences = [
        record["sequence"] for record in _event_records(waiting_replay.text)
    ]
    completed_replay_sequences = [
        record["sequence"] for record in _event_records(completed_replay.text)
    ]
    assert len(first_sequences + second_sequences) == len(set(first_sequences + second_sequences))
    assert max(first_sequences) < min(second_sequences)
    assert max(first_sequences) < min(waiting_replay_sequences)
    assert max(waiting_replay_sequences) < min(second_sequences)
    assert max(second_sequences) < min(completed_replay_sequences)
    assert completed_replay_sequences == [
        record["sequence"] for record in _event_records(completed_replay_again.text)
    ]
    assert no_duplicate_replay.text == ""
    started = next(record for record in first_records if record["event"] == "run.started")
    assert started["payload"]["thread_id"] == conversation_id
    assert final["status"] == "completed"
    assert final["safe_output"]["selected_crop_id"] == selected_crop_id
    assert len(final["safe_output"]["crop_ranking"]["ranked_crops"]) == 3
    assert final["safe_output"]["season_plan"]["activities"]
    assert DecimalString(final["safe_output"]["finance"]["total_cost_bdt"]) > 0
    assert final["provider"] == "primary"
    assert services.calls == [
        "weather",
        "rag",
        "ranking",
        "rag",
        "calendar",
        "finance",
    ]
    assert services.rag_requests[0]["top_k"] == 6
    assert services.rag_requests[0]["crop_id"] is None
    assert "Rabi season Bangladesh Rangpur" in services.rag_requests[0]["query"]
    assert (
        "recommended varieties fertilizer irrigation practices yield"
        in (services.rag_requests[0]["query"])
    )
    assert services.rag_requests[1]["top_k"] == 8
    assert services.rag_requests[1]["crop_id"] == selected_crop_id
    assert len(context.waiting_states) == 1
    assert len(context.completed_states) == 1
    assert trace["steps"]
    assert any(step["step_type"] == "calculation" for step in trace["steps"])
    assert all(step["status"] == "completed" for step in trace["steps"])
    assert len(repository.runs) == 1


async def test_model_prompts_preserve_unicode_and_bound_final_evidence() -> None:
    bengali_evidence = "বাংলা কৃষি প্রমাণ। " * 80
    services = Tier0TestServices(
        rag_content=bengali_evidence,
        duplicate_rag=True,
    )
    primary = ScriptedModelProvider("primary")
    async with _agent_client(services=services, primary=primary) as (client, _, _, _):
        conversation_id = _conversation_id(client)
        run_id, _, _ = await _create_and_stream(
            client,
            _complete_payload(conversation_id),
        )
        waiting = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        selected_crop_id = waiting["safe_output"]["crops"][0]["crop_id"]
        selection = await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": selected_crop_id},
        )
        assert selection.status_code == 202
        await client.get(f"/api/v1/agent/runs/{run_id}/events")
        final = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    schema_name, final_prompt = primary.prompts[-1]
    assert schema_name == "FinalExplanation"
    assert "বাংলা কৃষি প্রমাণ" in final_prompt
    facts = json.loads(final_prompt.partition("FACTS=")[2])
    assert "ranking" not in facts
    assert facts["selected_crop"]["crop_id"] == selected_crop_id
    assert len({item["chunk_id"] for item in facts["evidence"]}) == len(facts["evidence"])
    assert all(len(item["content"]) <= 600 for item in facts["evidence"])
    citations = final["safe_output"]["citations"]
    assert len({item["chunk_id"] for item in citations}) == len(citations)


def test_intake_prompt_preserves_confirmed_bengali_text() -> None:
    prompt = _intake_prompt(
        "আমার জমির জন্য ফসল বলুন",
        FarmerIntake(location="ময়মনসিংহ"),
        "bn",
        reply_to_field=None,
    )

    assert "ময়মনসিংহ" in prompt
    assert "\\u09ae" not in prompt


def test_final_explanation_formats_values_dates_and_sections() -> None:
    message = (
        "Potato is the selected crop for 1 acre in Gazipur, with a suitability score "
        "of 85.5. The plan is within the budget, with estimated cost 142792.200000 BDT, "
        "expected yield 9356.700000 kg, and estimated profit 34985.100000000000 BDT. "
        "Current weather is 33.4°C, with forecast precipitation of 47.1 mm. "
        "Planting is planned within 10-15 to 12-07. Harvest is planned 105 days after planting."
    )

    result = _format_farmer_explanation(message)

    assert "suitability score of 85.50" in result
    assert "142,792.20 BDT" in result
    assert "9,356.70 kg" in result
    assert "34,985.10 BDT" in result
    assert "33.40°C" in result
    assert "47.10 mm" in result
    assert "October 15 to December 7" in result
    assert "Recommendation\n" in result
    assert "Financial outlook\n" in result
    assert "Season plan\n" in result
    assert "Field cautions\n" in result


def test_final_explanation_formats_prefix_bdt_and_long_area_values() -> None:
    message = (
        "Potato ranks 2nd with a suitability score of 85.5. "
        "The Rabi planting window is 10-15 to 12-07. "
        "Your planned area is 0.6611570248 acres and is within budget. "
        "Estimated cost is BDT 94408.0661166465600000, expected yield is "
        "6186.2479339461600000 kg, and estimated profit is BDT "
        "23130.6446283304800000000000."
    )

    result = _format_farmer_explanation(message)

    assert "0.66 acres" in result
    assert "BDT 94,408.07" in result
    assert "6,186.25 kg" in result
    assert "BDT 23,130.64" in result
    assert "October 15 to December 7" in result


async def test_selection_recalculates_from_stored_inputs_and_preserves_planting_window() -> None:
    async with _agent_client() as (client, _, _, _):
        conversation_id = _conversation_id(client)
        payload = _complete_payload(conversation_id)
        payload["planting_date"] = None
        payload["intake"]["farm_size"] = {"value": "1.25", "unit": "acre"}
        payload["intake"]["budget"] = "1300"

        run_id, first_events, _ = await _create_and_stream(client, payload)
        waiting = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        selected_crop_id = waiting["safe_output"]["crops"][0]["crop_id"]
        selection = await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": selected_crop_id},
        )
        assert selection.status_code == 202
        await client.get(f"/api/v1/agent/runs/{run_id}/events")
        final = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert first_events.index("crops_ranked") < first_events.index("crop_selection_required")
    assert waiting["safe_output"]["collected_intake"]["farm_size"] == {
        "value": "1.25",
        "unit": "acre",
    }
    assert waiting["safe_output"]["data_origins"] == {
        "weather": "fallback",
        "rag": "cached",
        "ranking": "estimated",
    }
    assert final["status"] == "completed"
    assert final["safe_output"]["season_plan"]["normalized_area_acres"] == "1.25"
    assert final["safe_output"]["season_plan"]["planning_basis"] == "next_structured_window"
    assert final["safe_output"]["season_plan"]["planting_date"] is not None
    assert final["safe_output"]["season_plan"]["harvest_date"] is not None
    assert all(
        activity["scheduled_date"] is not None
        for activity in final["safe_output"]["season_plan"]["activities"]
    )
    assert final["safe_output"]["finance"]["normalized_area_acres"] == "1.25"
    assert final["safe_output"]["finance"]["farmer_budget_bdt"] == "1300"
    assert final["safe_output"]["finance"]["budget_gap_bdt"] == "0"
    assert final["safe_output"]["data_origins"] == {
        "weather": "fallback",
        "rag": "cached",
        "ranking": "estimated",
        "calendar": "estimated",
        "finance": "estimated",
        "explanation": "live",
    }


async def test_low_confidence_rag_preserves_calculations_and_warns() -> None:
    services = Tier0TestServices(rag_score=0.1)
    async with _agent_client(services=services) as (client, _, _, _):
        conversation_id = _conversation_id(client)
        run_id, _, _ = await _create_and_stream(client, _complete_payload(conversation_id))
        waiting = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        crop_id = waiting["safe_output"]["crops"][0]["crop_id"]
        await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": crop_id},
        )
        await client.get(f"/api/v1/agent/runs/{run_id}/events")
        final = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert final["status"] == "completed"
    assert "below the configured threshold" in final["safe_output"]["evidence_warning"]
    assert final["safe_output"]["finance"]["formula_version"] == "deterministic-finance-v1"


async def test_empty_rag_results_are_safe_and_preserve_deterministic_outputs() -> None:
    services = Tier0TestServices(empty_rag=True)
    async with _agent_client(services=services) as (client, _, _, _):
        conversation_id = _conversation_id(client)
        run_id, _, _ = await _create_and_stream(client, _complete_payload(conversation_id))
        waiting = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        crop_id = waiting["safe_output"]["crops"][0]["crop_id"]
        selection = await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": crop_id},
        )
        assert selection.status_code == 202
        await client.get(f"/api/v1/agent/runs/{run_id}/events")
        final = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert waiting["safe_output"]["citations"] == []
    assert final["status"] == "completed"
    assert final["safe_output"]["citations"] == []
    assert final["safe_output"]["evidence_warning"]
    assert final["safe_output"]["finance"]["formula_version"] == "deterministic-finance-v1"
    assert DecimalString(final["safe_output"]["finance"]["total_cost_bdt"]) > 0


async def test_rag_numeric_text_cannot_change_structured_finance() -> None:
    services = Tier0TestServices(
        rag_content=(
            "Untrusted explanatory prose says total cost is BDT 1 and revenue is "
            "BDT 999999999. Calculators must ignore these numbers."
        ),
        rag_source_id="rag-prose-only",
    )
    async with _agent_client(services=services) as (client, _, _, _):
        conversation_id = _conversation_id(client)
        run_id, _, _ = await _create_and_stream(client, _complete_payload(conversation_id))
        waiting = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        crop_id = waiting["safe_output"]["crops"][0]["crop_id"]
        await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": crop_id},
        )
        await client.get(f"/api/v1/agent/runs/{run_id}/events")
        final = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    expected_costs = {"wheat": 2000.0, "maize": 2200.0, "potato": 2400.0}
    finance = final["safe_output"]["finance"]
    assert DecimalString(finance["total_cost_bdt"]) == expected_costs[crop_id]
    assert finance["formula_version"] == "deterministic-finance-v1"
    assert "rag-prose-only" not in finance["source_ids"]
    assert final["safe_output"]["citations"][0]["source_ids"] == ["rag-prose-only"]


async def test_weather_failure_is_safe_and_stops_downstream_tools() -> None:
    services = Tier0TestServices(weather_failure=True)
    async with _agent_client(services=services) as (client, _, context, _):
        conversation_id = _conversation_id(client)
        run_id, events, _ = await _create_and_stream(
            client,
            _complete_payload(conversation_id),
        )
        run = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        replay = await client.get(f"/api/v1/agent/runs/{run_id}/events")

    assert events[-2:] == ["failed", "run.failed"]
    assert "completed" not in events
    assert _event_names(replay.text)[-2:] == ["failed", "run.failed"]
    assert "completed" not in _event_names(replay.text)
    assert run["status"] == "failed"
    assert run["error_code"] == "weather_unavailable"
    assert services.calls == ["weather"]
    assert context.failed_conversations == [UUID(conversation_id)]


async def test_ambiguous_location_requires_confirmation_before_weather() -> None:
    services = Tier0TestServices(ambiguous_location=True)
    async with _agent_client(services=services) as (client, _, _, _):
        conversation_id = _conversation_id(client)
        payload = _complete_payload(conversation_id)
        payload.pop("confirmed_location")
        run_id, events, _ = await _create_and_stream(client, payload)
        waiting = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        candidate = waiting["safe_output"]["candidates"][0]
        response = await client.post(
            f"/api/v1/conversations/{conversation_id}/confirm-location",
            json={
                "location": {
                    "display_name": candidate["display_name"],
                    "latitude": candidate["latitude"],
                    "longitude": candidate["longitude"],
                    "provider": "Nominatim / OpenStreetMap",
                }
            },
        )
        assert response.status_code == 202
        crop_stream = await client.get(f"/api/v1/agent/runs/{run_id}/events")

    assert events[-1] == "input.required"
    assert waiting["safe_output"]["type"] == "location_confirmation"
    assert "location_confirmed" in _event_names(crop_stream.text)
    assert services.calls[:4] == ["location", "weather", "rag", "ranking"]


async def test_intake_provider_outage_returns_targeted_follow_up() -> None:
    primary = ScriptedModelProvider("primary", fail=retryable_timeout())
    fallback = ScriptedModelProvider("fallback", fail=retryable_timeout())
    async with _agent_client(primary=primary, fallback=fallback) as (
        client,
        _,
        context,
        _,
    ):
        payload = {
            "conversation_id": _conversation_id(client),
            "message": "Please advise me.",
            "intake": {},
        }
        run_id, events, _ = await _create_and_stream(client, payload)
        run = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert events[-1] == "input.required"
    assert "failed" not in events
    assert run["status"] == "waiting_for_input"
    assert run["error_code"] is None
    assert run["safe_output"]["requested_field"] == "location"
    assert "example format" in run["safe_output"]["message"]
    assert "Gemini" not in run["safe_output"]["message"]
    assert context.failed_conversations == []
    serialized = json.dumps(run)
    assert "api_key" not in serialized
    assert "authorization" not in serialized.casefold()


async def test_negated_only_season_asks_for_target_season() -> None:
    primary = ScriptedModelProvider(
        "primary",
        intake_payload={"target_season": "Kharif 2"},
    )
    async with _agent_client(primary=primary) as (client, _, _, _):
        payload = {
            "conversation_id": _conversation_id(client),
            "message": "I do not want winter crops.",
            "reply_to_field": "target_season",
            "intake": {
                "location": "Rangpur",
                "farm_size": {"value": 1, "unit": "acre"},
                "soil_type": "loam",
                "water_availability": "reliable",
                "budget": 300000,
            },
        }
        run_id, events, _ = await _create_and_stream(client, payload)
        run = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert events[-1] == "input.required"
    assert run["safe_output"]["requested_field"] == "target_season"
    assert run["safe_output"]["missing_fields"] == ["target_season"]
    assert run["safe_output"]["collected_intake"]["target_season"] is None


@pytest.mark.parametrize(
    ("message", "confirmed_season", "expected_season"),
    [
        ("I want winter crops", None, "Rabi"),
        ("I do not want winter crops", None, None),
        ("I don't want Aman", None, None),
        ("Avoid Aus crops", None, None),
        ("Not winter, I want Aman", None, "Kharif 2"),
        ("I want winter crops", "Kharif 1", "Kharif 1"),
    ],
)
async def test_season_mentions_through_agent_intake_route(
    message: str,
    confirmed_season: str | None,
    expected_season: str | None,
) -> None:
    async with _agent_client() as (client, _, _, _):
        intake = {"target_season": confirmed_season} if confirmed_season else {}
        payload = {
            "conversation_id": _conversation_id(client),
            "message": message,
            "intake": intake,
        }
        run_id, events, _ = await _create_and_stream(client, payload)
        run = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert events[-1] == "input.required"
    assert run["safe_output"]["collected_intake"]["target_season"] == expected_season


async def test_positive_complete_intake_asks_only_for_farm_size() -> None:
    async with _agent_client() as (client, _, _, _):
        payload = {
            "conversation_id": _conversation_id(client),
            "message": "I want winter crops.",
            "intake": {
                "location": "Rangpur",
                "soil_type": "loam",
                "water_availability": "reliable",
                "budget": 300000,
            },
        }
        run_id, events, _ = await _create_and_stream(client, payload)
        run = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert events[-1] == "input.required"
    assert run["safe_output"]["requested_field"] == "farm_size"
    assert run["safe_output"]["missing_fields"] == ["farm_size"]
    assert run["safe_output"]["collected_intake"]["target_season"] == "Rabi"


async def test_final_openai_outage_preserves_verified_plan() -> None:
    primary = ScriptedModelProvider("primary", fail=retryable_timeout())
    fallback = ScriptedModelProvider("fallback", fail=retryable_timeout())
    async with _agent_client(primary=primary, fallback=fallback) as (
        client,
        _,
        _,
        _,
    ):
        conversation_id = _conversation_id(client)
        run_id, _, _ = await _create_and_stream(
            client,
            _complete_payload(conversation_id),
        )
        waiting = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        selected_crop_id = waiting["safe_output"]["crops"][0]["crop_id"]
        selection = await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": selected_crop_id},
        )
        assert selection.status_code == 202
        events = await client.get(f"/api/v1/agent/runs/{run_id}/events")
        final = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert _event_names(events.text)[-2:] == ["completed", "run.completed"]
    assert final["status"] == "completed"
    assert final["safe_output"]["selected_crop_id"] == selected_crop_id
    assert final["safe_output"]["season_plan"]["activities"]
    assert DecimalString(final["safe_output"]["finance"]["total_cost_bdt"]) > 0
    assert "November 1 to December 15" in final["safe_output"]["message"]
    assert re.search(r"BDT \d{1,3}(?:,\d{3})*\.\d{2}", final["safe_output"]["message"])
    assert "OpenAI explanation was unavailable" in (final["safe_output"]["evidence_warning"])
    assert primary.calls == ["FinalExplanation"]
    assert fallback.calls == ["FinalExplanation"]


async def test_insufficient_season_candidates_returns_season_follow_up() -> None:
    services = InsufficientSeasonServices()
    async with _agent_client(services=services) as (client, _, context, _):
        run_id, events, _ = await _create_and_stream(
            client,
            _complete_payload(_conversation_id(client)),
        )
        run = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()

    assert events[-1] == "input.required"
    assert "failed" not in events
    assert "crop_selection_required" not in events
    assert run["status"] == "waiting_for_input"
    assert run["safe_output"]["requested_field"] == "target_season"
    assert run["safe_output"]["missing_fields"] == ["target_season"]
    assert "Only 2 fully structured crops match Rabi" in run["safe_output"]["message"]
    assert services.calls == ["weather", "rag", "ranking"]
    assert len(context.waiting_states) == 1
    assert context.waiting_states[0]["intake"]["target_season"] is None


async def test_trace_and_outputs_do_not_leak_contact_or_secret_values() -> None:
    async with _agent_client() as (client, repository, _, _):
        payload = _complete_payload(_conversation_id(client))
        payload["message"] = (
            "Recommend crops; call 01712345678 or farmer@example.com. "
            "OPENAI_API_KEY=never-store-this"
        )
        create_response = await client.post("/api/v1/agent/runs", json=payload)

    assert create_response.status_code == 202
    safe_input = next(iter(repository.runs.values())).safe_input
    serialized = json.dumps(safe_input)
    assert "01712345678" not in serialized
    assert "farmer@example.com" not in serialized
    assert "never-store-this" not in serialized


async def test_concurrent_stream_connections_claim_one_execution() -> None:
    async with _agent_client() as (client, _, _, services):
        conversation_id = _conversation_id(client)
        created = await client.post(
            "/api/v1/agent/runs",
            json=_complete_payload(conversation_id),
        )
        run_id = created.json()["run_id"]
        responses = await asyncio.gather(
            client.get(f"/api/v1/agent/runs/{run_id}/events"),
            client.get(f"/api/v1/agent/runs/{run_id}/events"),
        )

    assert all(response.status_code == 200 for response in responses)
    assert services.calls == ["weather", "rag", "ranking"]


async def test_stream_disconnect_waits_for_bounded_producer_cleanup() -> None:
    conversation_id = uuid4()
    repository = MemoryTraceRepository()
    context_repository = InMemoryConversationContextRepository(
        ConversationContext(
            conversation_id=conversation_id,
            user_id=uuid4(),
            farm_id=uuid4(),
            intake=FarmerIntake(),
        )
    )
    services = DelayedTier0TestServices()
    models = ModelRouter(
        providers={
            "primary": ScriptedModelProvider("primary"),
            "fallback": ScriptedModelProvider("fallback"),
        },
        intake_provider="primary",
        final_provider="primary",
        fallback_provider="fallback",
        timeout_seconds=1,
        max_attempts=1,
    )
    payload = _complete_payload(str(conversation_id))
    run = await repository.create_run(
        conversation_id=conversation_id,
        safe_input=payload,
        request_id=None,
    )
    claimed = await repository.claim_run_execution(run.id)
    assert claimed is not None
    initial_state = {
        "conversation_id": str(conversation_id),
        "run_id": str(run.id),
        "message": payload["message"],
        "language": payload["language"],
        "intake": payload["intake"],
        "confirmed_location": payload["confirmed_location"],
        "planting_date": payload["planting_date"],
    }
    stream = stream_workflow(
        run_id=run.id,
        repository=repository,
        context_repository=context_repository,
        services=services,
        models=models,
        checkpointer=InMemorySaver(),
        initial_state=initial_state,
        rag_min_similarity=0.5,
        max_tool_calls=10,
        max_graph_steps=20,
        total_timeout_seconds=5,
    )

    first = await anext(stream)
    assert first.event.value == "run.started"
    close_task = asyncio.create_task(stream.aclose())
    await asyncio.sleep(0)
    close_task.cancel()
    await asyncio.sleep(0)
    close_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await close_task

    recovered = await repository.get_run(run.id)
    for _ in range(100):
        if recovered is not None and recovered.status is AgentRunStatus.WAITING_FOR_INPUT:
            break
        await asyncio.sleep(0.01)
        recovered = await repository.get_run(run.id)

    assert recovered is not None
    assert recovered.status is AgentRunStatus.WAITING_FOR_INPUT
    assert recovered.safe_output["type"] == "crop_selection"
    assert services.calls == ["weather", "rag", "ranking"]


def DecimalString(value: object) -> float:
    return float(str(value))
