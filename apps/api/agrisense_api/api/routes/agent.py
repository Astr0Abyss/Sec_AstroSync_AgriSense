from __future__ import annotations

import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import StreamingResponse

from agrisense_api.agent.state import AgriSenseState
from agrisense_api.agent.workflow import stream_workflow
from agrisense_api.core.errors import APIError
from agrisense_api.schemas.agent import (
    AgentRunAccepted,
    AgentRunCreate,
    AgentRunStatus,
    AgentRunView,
    AgentStepStatus,
    AgentTraceView,
    ProgressEvent,
    ProgressEventType,
    TraceStepView,
)
from agrisense_api.tools.interfaces import ToolRegistry
from agrisense_api.tools.mocks import get_mock_tool_registry
from agrisense_api.tracing.repository import (
    RunTraceRecord,
    TraceRepository,
    get_trace_repository,
)

router = APIRouter(prefix="/agent/runs", tags=["agent"])

TraceRepositoryDependency = Annotated[TraceRepository, Depends(get_trace_repository)]

_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<!\d)(?:\+?880)?0?1[3-9]\d{8}(?!\d)")


def get_tool_registry() -> ToolRegistry:
    """Development-only registry; replace dependency when real tools land."""
    return get_mock_tool_registry()


ToolRegistryDependency = Annotated[ToolRegistry, Depends(get_tool_registry)]


@router.post(
    "",
    response_model=AgentRunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_agent_run(
    payload: AgentRunCreate,
    request: Request,
    repository: TraceRepositoryDependency,
) -> AgentRunAccepted:
    safe_input = payload.model_dump(mode="json")
    safe_input["message"] = _sanitize_message(payload.message)
    run = await repository.create_run(
        conversation_id=payload.conversation_id,
        safe_input=safe_input,
        request_id=str(getattr(request.state, "request_id", "")) or None,
    )
    return AgentRunAccepted(
        run_id=run.id,
        status=run.status,
        stream_url=f"/api/v1/agent/runs/{run.id}/events",
    )


@router.get("/{run_id}", response_model=AgentRunView)
async def get_agent_run(
    run_id: UUID,
    repository: TraceRepositoryDependency,
) -> AgentRunView:
    run = await _require_run(repository, run_id)
    return _run_view(run)


@router.get("/{run_id}/trace", response_model=AgentTraceView)
async def get_agent_trace(
    run_id: UUID,
    repository: TraceRepositoryDependency,
) -> AgentTraceView:
    run = await _require_run(repository, run_id)
    steps = await repository.list_steps(run_id)
    return AgentTraceView(
        run=_run_view(run),
        steps=[
            TraceStepView(
                sequence=step.sequence,
                step_type=step.step_type,
                name=step.name,
                status=step.status,
                safe_input=step.safe_input,
                safe_output=step.safe_output,
                source_metadata=step.source_metadata,
                duration_ms=step.duration_ms,
                error_class=step.error_class,
                error_message=step.error_message,
            )
            for step in steps
        ],
    )


@router.get("/{run_id}/events")
async def stream_agent_run_events(
    run_id: UUID,
    repository: TraceRepositoryDependency,
    tools: ToolRegistryDependency,
) -> StreamingResponse:
    run = await _require_run(repository, run_id)

    async def events() -> AsyncIterator[str]:
        if run.status is AgentRunStatus.QUEUED:
            initial_state = _initial_state(run)
            async for event in stream_workflow(
                run_id=run.id,
                repository=repository,
                tools=tools,
                initial_state=initial_state,
            ):
                yield _encode_sse(event)
            return

        async for event in _replay_events(repository, run):
            yield _encode_sse(event)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _require_run(repository: TraceRepository, run_id: UUID) -> RunTraceRecord:
    run = await repository.get_run(run_id)
    if run is None:
        raise APIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="AGENT_RUN_NOT_FOUND",
            message="The requested agent run was not found.",
        )
    return run


def _initial_state(run: RunTraceRecord) -> AgriSenseState:
    safe_input = run.safe_input
    return {
        "conversation_id": str(run.conversation_id),
        "message": str(safe_input.get("message", "")),
        "language": str(safe_input.get("language", "en")),
        "intake": dict(safe_input.get("intake", {})),
    }


async def _replay_events(
    repository: TraceRepository,
    run: RunTraceRecord,
) -> AsyncIterator[ProgressEvent]:
    sequence = 0
    yield ProgressEvent(
        event=ProgressEventType.RUN_STARTED,
        run_id=run.id,
        sequence=sequence,
        occurred_at=run.started_at or run.created_at,
        name="intake_trace_workflow",
        status=AgentRunStatus.RUNNING.value,
        payload={"replay": True, "mock_tools": True},
    )
    sequence += 1
    for step in await repository.list_steps(run.id):
        event_type = (
            ProgressEventType.TOOL_COMPLETED
            if step.step_type == "tool" and step.status is AgentStepStatus.COMPLETED
            else ProgressEventType.TOOL_FAILED
            if step.step_type == "tool"
            else ProgressEventType.NODE_COMPLETED
            if step.status is AgentStepStatus.COMPLETED
            else ProgressEventType.NODE_FAILED
        )
        yield ProgressEvent(
            event=event_type,
            run_id=run.id,
            sequence=sequence,
            occurred_at=step.completed_at or step.started_at or run.created_at,
            name=step.name,
            status=step.status.value,
            payload={"replay": True},
        )
        sequence += 1

    terminal_type = (
        ProgressEventType.INPUT_REQUIRED
        if run.status is AgentRunStatus.WAITING_FOR_INPUT
        else ProgressEventType.RUN_FAILED
        if run.status is AgentRunStatus.FAILED
        else ProgressEventType.RUN_COMPLETED
    )
    yield ProgressEvent(
        event=terminal_type,
        run_id=run.id,
        sequence=sequence,
        occurred_at=run.completed_at or datetime.now(UTC),
        name="intake_trace_workflow",
        status=run.status.value,
        payload=run.safe_output,
    )


def _run_view(run: RunTraceRecord) -> AgentRunView:
    return AgentRunView(
        run_id=run.id,
        conversation_id=run.conversation_id,
        status=run.status,
        safe_output=run.safe_output,
        error_code=run.error_code,
        error_message=run.error_message,
    )


def _encode_sse(event: ProgressEvent) -> str:
    return f"id: {event.sequence}\nevent: {event.event.value}\ndata: {event.model_dump_json()}\n\n"


def _sanitize_message(message: str) -> str:
    redacted = _EMAIL.sub("[redacted-email]", message)
    return _PHONE.sub("[redacted-phone]", redacted)
