from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime
from time import monotonic
from typing import Any, Literal, cast
from uuid import UUID

from langgraph.graph import END, START, StateGraph

from agrisense_api.agent.intake import build_targeted_follow_up, detect_missing_fields
from agrisense_api.agent.routing import AgentIntent, route_intent
from agrisense_api.agent.state import AgriSenseState
from agrisense_api.schemas.agent import (
    AgentRunStatus,
    AgentStepStatus,
    ProgressEvent,
    ProgressEventType,
)
from agrisense_api.schemas.intake import FarmerIntake
from agrisense_api.tools.interfaces import (
    CalendarToolInput,
    CropRankingToolInput,
    FinanceToolInput,
    ToolErrorCode,
    ToolExecutionError,
    ToolRegistry,
    WeatherToolInput,
)
from agrisense_api.tracing.repository import TraceRepository

EventSink = Callable[[ProgressEvent], Awaitable[None]]
NodeResult = dict[str, Any]
NodeOperation = Callable[[], Awaitable[NodeResult]]


class IntakeTraceWorkflow:
    """One controlled LangGraph skeleton with replaceable typed tools."""

    def __init__(
        self,
        *,
        run_id: UUID,
        repository: TraceRepository,
        tools: ToolRegistry,
        emit: EventSink,
    ) -> None:
        self._run_id = run_id
        self._repository = repository
        self._tools = tools
        self._emit_sink = emit
        self._event_sequence = 0
        self._step_sequence = 0
        self._graph = self._build_graph()

    async def execute(self, initial_state: AgriSenseState) -> AgriSenseState:
        await self._repository.update_run(self._run_id, status=AgentRunStatus.RUNNING)
        await self._emit(
            ProgressEventType.RUN_STARTED,
            name="intake_trace_workflow",
            status=AgentRunStatus.RUNNING.value,
            payload={"mock_tools": True},
        )
        try:
            result = cast(
                AgriSenseState,
                await self._graph.ainvoke(initial_state),
            )
            missing_fields = result.get("missing_fields", [])
            final_response = result.get("final_response", {})
            if missing_fields:
                await self._repository.update_run(
                    self._run_id,
                    status=AgentRunStatus.WAITING_FOR_INPUT,
                    safe_output=final_response,
                )
                await self._emit(
                    ProgressEventType.INPUT_REQUIRED,
                    name="farmer_intake",
                    status=AgentRunStatus.WAITING_FOR_INPUT.value,
                    payload=final_response,
                )
            else:
                await self._repository.update_run(
                    self._run_id,
                    status=AgentRunStatus.COMPLETED,
                    safe_output=final_response,
                )
                await self._emit(
                    ProgressEventType.RUN_COMPLETED,
                    name="intake_trace_workflow",
                    status=AgentRunStatus.COMPLETED.value,
                    payload=final_response,
                )
            return result
        except ToolExecutionError as exc:
            safe_output = {
                "message": exc.safe_message,
                "retryable": exc.retryable,
                "mock_tools": True,
            }
            await self._repository.update_run(
                self._run_id,
                status=AgentRunStatus.FAILED,
                safe_output=safe_output,
                error_code=exc.code.value,
                error_message=exc.safe_message,
            )
            await self._emit(
                ProgressEventType.RUN_FAILED,
                name="intake_trace_workflow",
                status=AgentRunStatus.FAILED.value,
                payload={"error_code": exc.code.value, **safe_output},
            )
            return {**initial_state, "final_response": safe_output}
        except Exception:
            safe_output = {
                "message": "The workflow could not complete this run.",
                "retryable": False,
                "mock_tools": True,
            }
            await self._repository.update_run(
                self._run_id,
                status=AgentRunStatus.FAILED,
                safe_output=safe_output,
                error_code="workflow_error",
                error_message="The workflow failed.",
            )
            await self._emit(
                ProgressEventType.RUN_FAILED,
                name="intake_trace_workflow",
                status=AgentRunStatus.FAILED.value,
                payload={"error_code": "workflow_error", **safe_output},
            )
            return {**initial_state, "final_response": safe_output}

    def _build_graph(self) -> Any:
        builder = StateGraph(AgriSenseState)
        builder.add_node("route_intent", self._route_intent_node)
        builder.add_node("detect_missing", self._detect_missing_node)
        builder.add_node("ask_followup", self._ask_followup_node)
        builder.add_node("fetch_weather_mock", self._weather_node)
        builder.add_node("rank_crops_mock", self._crop_ranking_node)
        builder.add_node("build_calendar_mock", self._calendar_node)
        builder.add_node("calculate_finance_mock", self._finance_node)
        builder.add_node("finalize", self._finalize_node)

        builder.add_edge(START, "route_intent")
        builder.add_edge("route_intent", "detect_missing")
        builder.add_conditional_edges(
            "detect_missing",
            self._route_after_intake,
            {
                "ask_followup": "ask_followup",
                "recommendations": "fetch_weather_mock",
                "plan": "build_calendar_mock",
                "finalize": "finalize",
            },
        )
        builder.add_edge("ask_followup", END)
        builder.add_edge("fetch_weather_mock", "rank_crops_mock")
        builder.add_edge("rank_crops_mock", "finalize")
        builder.add_edge("build_calendar_mock", "calculate_finance_mock")
        builder.add_edge("calculate_finance_mock", "finalize")
        builder.add_edge("finalize", END)
        return builder.compile(name="agrisense_intake_trace_skeleton")

    async def _route_intent_node(self, state: AgriSenseState) -> NodeResult:
        intake = FarmerIntake.model_validate(state.get("intake", {}))
        missing = detect_missing_fields(intake)

        async def operation() -> NodeResult:
            intent = route_intent(state.get("message", ""), missing)
            return {"intent": intent.value}

        return await self._run_node(
            name="route_intent",
            safe_input={"missing_field_count": len(missing)},
            operation=operation,
        )

    async def _detect_missing_node(self, state: AgriSenseState) -> NodeResult:
        intake = FarmerIntake.model_validate(state.get("intake", {}))
        provided_fields = [
            field_name for field_name, value in intake.model_dump().items() if value is not None
        ]

        async def operation() -> NodeResult:
            return {"missing_fields": detect_missing_fields(intake)}

        return await self._run_node(
            name="detect_missing",
            safe_input={"provided_fields": provided_fields},
            operation=operation,
        )

    async def _ask_followup_node(self, state: AgriSenseState) -> NodeResult:
        missing = state.get("missing_fields", [])

        async def operation() -> NodeResult:
            question = build_targeted_follow_up(missing)
            return {
                "follow_up_question": question,
                "final_response": {
                    "message": question,
                    "missing_fields": missing,
                    "requested_field": missing[0] if missing else None,
                },
            }

        return await self._run_node(
            name="ask_followup",
            safe_input={"missing_fields": missing},
            operation=operation,
        )

    async def _weather_node(self, state: AgriSenseState) -> NodeResult:
        intake = FarmerIntake.model_validate(state["intake"])
        tool_input = WeatherToolInput(
            location=cast(str, intake.location),
            target_season=cast(str, intake.target_season),
        )
        output = await self._run_tool_node(
            node_name="fetch_weather_mock",
            tool_name=self._tools.weather.name,
            timeout_seconds=self._tools.weather.timeout_seconds,
            safe_input=tool_input.model_dump(mode="json"),
            invoke=lambda: self._tools.weather.invoke(tool_input),
        )
        return {"weather_result": output}

    async def _crop_ranking_node(self, state: AgriSenseState) -> NodeResult:
        intake = FarmerIntake.model_validate(state["intake"])
        from agrisense_api.tools.interfaces import WeatherToolOutput

        tool_input = CropRankingToolInput(
            intake=intake,
            weather=WeatherToolOutput.model_validate(state["weather_result"]),
        )
        output = await self._run_tool_node(
            node_name="rank_crops_mock",
            tool_name=self._tools.crop_ranking.name,
            timeout_seconds=self._tools.crop_ranking.timeout_seconds,
            safe_input={
                "intake_fields": list(intake.model_fields_set),
                "weather_source": tool_input.weather.source.provider,
            },
            invoke=lambda: self._tools.crop_ranking.invoke(tool_input),
        )
        return {"crop_ranking_result": output}

    async def _calendar_node(self, state: AgriSenseState) -> NodeResult:
        intake = FarmerIntake.model_validate(state["intake"])
        tool_input = CalendarToolInput(
            crop_id="mock-selected-crop",
            target_season=cast(str, intake.target_season),
        )
        output = await self._run_tool_node(
            node_name="build_calendar_mock",
            tool_name=self._tools.calendar.name,
            timeout_seconds=self._tools.calendar.timeout_seconds,
            safe_input=tool_input.model_dump(mode="json"),
            invoke=lambda: self._tools.calendar.invoke(tool_input),
        )
        return {"calendar_result": output}

    async def _finance_node(self, state: AgriSenseState) -> NodeResult:
        intake = FarmerIntake.model_validate(state["intake"])
        tool_input = FinanceToolInput(intake=intake, crop_id="mock-selected-crop")
        output = await self._run_tool_node(
            node_name="calculate_finance_mock",
            tool_name=self._tools.finance.name,
            timeout_seconds=self._tools.finance.timeout_seconds,
            safe_input={
                "crop_id": tool_input.crop_id,
                "intake_fields": list(intake.model_fields_set),
            },
            invoke=lambda: self._tools.finance.invoke(tool_input),
        )
        return {"finance_result": output}

    async def _finalize_node(self, state: AgriSenseState) -> NodeResult:
        intent = AgentIntent(state["intent"])

        async def operation() -> NodeResult:
            if intent is AgentIntent.RECOMMENDATIONS:
                return {
                    "final_response": {
                        "message": "Mock crop candidates are ready for interface testing only.",
                        "mock_tools": True,
                        "crop_ranking": state.get("crop_ranking_result", {}),
                    }
                }
            if intent in {AgentIntent.CROP_SELECTION, AgentIntent.SEASON_PLAN}:
                return {
                    "final_response": {
                        "message": "Mock calendar and finance placeholders are ready.",
                        "mock_tools": True,
                        "calendar": state.get("calendar_result", {}),
                        "finance": state.get("finance_result", {}),
                    }
                }
            return {
                "final_response": {
                    "message": (
                        "Your intake is complete. Ask for crop recommendations or a season plan."
                    ),
                    "mock_tools": True,
                }
            }

        return await self._run_node(
            name="finalize",
            safe_input={"intent": intent.value},
            operation=operation,
        )

    def _route_after_intake(
        self, state: AgriSenseState
    ) -> Literal["ask_followup", "recommendations", "plan", "finalize"]:
        if state.get("missing_fields"):
            return "ask_followup"
        intent = AgentIntent(state["intent"])
        if intent is AgentIntent.RECOMMENDATIONS:
            return "recommendations"
        if intent in {AgentIntent.CROP_SELECTION, AgentIntent.SEASON_PLAN}:
            return "plan"
        return "finalize"

    async def _run_node(
        self,
        *,
        name: str,
        safe_input: dict[str, Any],
        operation: NodeOperation,
    ) -> NodeResult:
        step = await self._start_step("node", name, safe_input)
        started = monotonic()
        await self._emit(
            ProgressEventType.NODE_STARTED,
            name=name,
            status=AgentStepStatus.STARTED.value,
            payload=safe_input,
        )
        try:
            output = await operation()
        except Exception as exc:
            duration_ms = _duration_ms(started)
            await self._repository.finish_step(
                step.id,
                status=AgentStepStatus.FAILED,
                duration_ms=duration_ms,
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
        duration_ms = _duration_ms(started)
        await self._repository.finish_step(
            step.id,
            status=AgentStepStatus.COMPLETED,
            safe_output=output,
            duration_ms=duration_ms,
        )
        await self._emit(
            ProgressEventType.NODE_COMPLETED,
            name=name,
            status=AgentStepStatus.COMPLETED.value,
            payload=output,
        )
        return output

    async def _run_tool_node(
        self,
        *,
        node_name: str,
        tool_name: str,
        timeout_seconds: int,
        safe_input: dict[str, Any],
        invoke: Callable[[], Awaitable[Any]],
    ) -> dict[str, Any]:
        node_step = await self._start_step("node", node_name, safe_input)
        node_started = monotonic()
        await self._emit(
            ProgressEventType.NODE_STARTED,
            name=node_name,
            status=AgentStepStatus.STARTED.value,
            payload=safe_input,
        )
        tool_step = await self._start_step("tool", tool_name, safe_input)
        tool_started = monotonic()
        await self._emit(
            ProgressEventType.TOOL_STARTED,
            name=tool_name,
            status=AgentStepStatus.STARTED.value,
            payload={"mock": True},
        )
        try:
            async with asyncio.timeout(timeout_seconds):
                tool_output = await invoke()
            output = tool_output.model_dump(mode="json")
            source_metadata = output.get("source", {})
            await self._repository.finish_step(
                tool_step.id,
                status=AgentStepStatus.COMPLETED,
                safe_output=output,
                source_metadata=source_metadata,
                duration_ms=_duration_ms(tool_started),
            )
            await self._emit(
                ProgressEventType.TOOL_COMPLETED,
                name=tool_name,
                status=AgentStepStatus.COMPLETED.value,
                payload={"source": source_metadata, "mock": True},
            )
            await self._repository.finish_step(
                node_step.id,
                status=AgentStepStatus.COMPLETED,
                safe_output=output,
                source_metadata=source_metadata,
                duration_ms=_duration_ms(node_started),
            )
            await self._emit(
                ProgressEventType.NODE_COMPLETED,
                name=node_name,
                status=AgentStepStatus.COMPLETED.value,
                payload={"mock": True},
            )
            return cast(dict[str, Any], output)
        except TimeoutError:
            exc = ToolExecutionError(
                code=ToolErrorCode.TIMEOUT,
                message=f"{tool_name} timed out.",
                retryable=True,
            )
            await self._finish_failed_tool_node(
                node_step_id=node_step.id,
                tool_step_id=tool_step.id,
                node_name=node_name,
                tool_name=tool_name,
                node_started=node_started,
                tool_started=tool_started,
                exc=exc,
            )
            raise exc from None
        except ToolExecutionError as exc:
            await self._finish_failed_tool_node(
                node_step_id=node_step.id,
                tool_step_id=tool_step.id,
                node_name=node_name,
                tool_name=tool_name,
                node_started=node_started,
                tool_started=tool_started,
                exc=exc,
            )
            raise

    async def _finish_failed_tool_node(
        self,
        *,
        node_step_id: UUID,
        tool_step_id: UUID,
        node_name: str,
        tool_name: str,
        node_started: float,
        tool_started: float,
        exc: ToolExecutionError,
    ) -> None:
        error_class = type(exc).__name__
        await self._repository.finish_step(
            tool_step_id,
            status=AgentStepStatus.FAILED,
            duration_ms=_duration_ms(tool_started),
            error_class=error_class,
            error_message=exc.safe_message,
        )
        await self._emit(
            ProgressEventType.TOOL_FAILED,
            name=tool_name,
            status=AgentStepStatus.FAILED.value,
            payload={"error_code": exc.code, "retryable": exc.retryable},
        )
        await self._repository.finish_step(
            node_step_id,
            status=AgentStepStatus.FAILED,
            duration_ms=_duration_ms(node_started),
            error_class=error_class,
            error_message=exc.safe_message,
        )
        await self._emit(
            ProgressEventType.NODE_FAILED,
            name=node_name,
            status=AgentStepStatus.FAILED.value,
            payload={"error_code": exc.code},
        )

    async def _start_step(
        self,
        step_type: str,
        name: str,
        safe_input: dict[str, Any],
    ) -> Any:
        sequence = self._step_sequence
        self._step_sequence += 1
        return await self._repository.start_step(
            run_id=self._run_id,
            sequence=sequence,
            step_type=step_type,
            name=name,
            safe_input=safe_input,
        )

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
            payload=payload,
        )
        self._event_sequence += 1
        await self._emit_sink(progress)


async def stream_workflow(
    *,
    run_id: UUID,
    repository: TraceRepository,
    tools: ToolRegistry,
    initial_state: AgriSenseState,
) -> AsyncIterator[ProgressEvent]:
    queue: asyncio.Queue[ProgressEvent | None] = asyncio.Queue()

    async def emit(event: ProgressEvent) -> None:
        await queue.put(event)

    workflow = IntakeTraceWorkflow(
        run_id=run_id,
        repository=repository,
        tools=tools,
        emit=emit,
    )

    async def execute() -> None:
        try:
            await workflow.execute(initial_state)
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
            task.cancel()


def _duration_ms(started: float) -> int:
    return max(0, round((monotonic() - started) * 1000))


def _safe_error_message(exc: Exception) -> str:
    if isinstance(exc, ToolExecutionError):
        return exc.safe_message
    return "The workflow step failed."
