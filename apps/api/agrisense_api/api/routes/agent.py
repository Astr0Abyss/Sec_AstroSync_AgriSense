from __future__ import annotations

import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.agent.checkpoint import GraphCheckpointerDependency
from agrisense_api.agent.context import (
    ConversationContextRepository,
    SqlConversationContextRepository,
)
from agrisense_api.agent.model_routing import ModelRouter, build_model_router
from agrisense_api.agent.services import AgentServices, RealAgentServices
from agrisense_api.agent.state import AgriSenseState
from agrisense_api.agent.workflow import stream_workflow
from agrisense_api.core.config import Settings
from agrisense_api.core.errors import APIError
from agrisense_api.db.session import get_db_session
from agrisense_api.schemas.agent import (
    AgentRunAccepted,
    AgentRunCreate,
    AgentRunStatus,
    AgentRunView,
    AgentStepStatus,
    AgentTraceView,
    CropSelectionRequest,
    LocationConfirmationRequest,
    ProgressEvent,
    ProgressEventType,
    TraceStepView,
)
from agrisense_api.services.location import LocationSearchService
from agrisense_api.tracing.repository import (
    RunTraceRecord,
    TraceRepository,
    get_trace_repository,
)

router = APIRouter(prefix="/agent/runs", tags=["agent"])
conversation_router = APIRouter(prefix="/conversations", tags=["agent"])

TraceRepositoryDependency = Annotated[TraceRepository, Depends(get_trace_repository)]
SessionDependency = Annotated[AsyncSession, Depends(get_db_session)]

_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<!\d)(?:\+?880)?0?1[3-9]\d{8}(?!\d)")
_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b[\w-]*(?:api[_-]?key|token|password|credential|secret)[\w-]*\s*=\s*\S+"
)


def get_context_repository(
    session: SessionDependency,
) -> ConversationContextRepository:
    return SqlConversationContextRepository(session)


ContextRepositoryDependency = Annotated[
    ConversationContextRepository,
    Depends(get_context_repository),
]


def get_agent_services(
    request: Request,
    session: SessionDependency,
) -> AgentServices:
    settings: Settings = request.app.state.settings
    location_service: LocationSearchService = request.app.state.location_search_service
    return RealAgentServices(
        session=session,
        settings=settings,
        location_service=location_service,
    )


AgentServicesDependency = Annotated[AgentServices, Depends(get_agent_services)]


def get_model_router(request: Request) -> ModelRouter:
    settings: Settings = request.app.state.settings
    return build_model_router(settings)


ModelRouterDependency = Annotated[ModelRouter, Depends(get_model_router)]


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
    return _accepted(run)


@conversation_router.post(
    "/{conversation_id}/select-crop",
    response_model=AgentRunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def select_crop(
    conversation_id: UUID,
    payload: CropSelectionRequest,
    repository: TraceRepositoryDependency,
) -> AgentRunAccepted:
    run = await _require_waiting_run(repository, conversation_id, "crop_selection")
    offered = {
        str(item.get("crop_id"))
        for item in run.safe_output.get("crops", [])
        if isinstance(item, dict)
    }
    if payload.crop_id not in offered:
        raise APIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="INVALID_CROP_SELECTION",
            message="Select one of the ranked crop candidates.",
        )
    safe_input = {**run.safe_input, "resume": {"crop_id": payload.crop_id}}
    await repository.update_safe_input(run.id, safe_input=safe_input)
    queued = await repository.update_run(
        run.id,
        status=AgentRunStatus.QUEUED,
        safe_output={},
    )
    return _accepted(queued)


@conversation_router.post(
    "/{conversation_id}/confirm-location",
    response_model=AgentRunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def confirm_location(
    conversation_id: UUID,
    payload: LocationConfirmationRequest,
    repository: TraceRepositoryDependency,
) -> AgentRunAccepted:
    run = await _require_waiting_run(
        repository,
        conversation_id,
        "location_confirmation",
    )
    offered = {
        (str(item.get("latitude")), str(item.get("longitude")))
        for item in run.safe_output.get("candidates", [])
        if isinstance(item, dict)
    }
    chosen = (str(payload.location.latitude), str(payload.location.longitude))
    if chosen not in offered:
        raise APIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="INVALID_LOCATION_CONFIRMATION",
            message="Confirm one of the offered location candidates.",
        )
    safe_input = {
        **run.safe_input,
        "resume": {"location": payload.location.model_dump(mode="json")},
    }
    await repository.update_safe_input(run.id, safe_input=safe_input)
    queued = await repository.update_run(
        run.id,
        status=AgentRunStatus.QUEUED,
        safe_output={},
    )
    return _accepted(queued)


@router.get("/{run_id}", response_model=AgentRunView)
async def get_agent_run(
    run_id: UUID,
    repository: TraceRepositoryDependency,
) -> AgentRunView:
    return _run_view(await _require_run(repository, run_id))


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
    request: Request,
    repository: TraceRepositoryDependency,
    context_repository: ContextRepositoryDependency,
    services: AgentServicesDependency,
    models: ModelRouterDependency,
    checkpointer: GraphCheckpointerDependency,
) -> StreamingResponse:
    run = await _require_run(repository, run_id)
    settings: Settings = request.app.state.settings

    async def events() -> AsyncIterator[str]:
        if run.status is AgentRunStatus.QUEUED:
            resume = run.safe_input.get("resume")
            initial_state = None if isinstance(resume, dict) else _initial_state(run)
            async for event in stream_workflow(
                run_id=run.id,
                repository=repository,
                context_repository=context_repository,
                services=services,
                models=models,
                checkpointer=checkpointer,
                initial_state=initial_state,
                resume=resume if isinstance(resume, dict) else None,
                rag_min_similarity=settings.rag_min_similarity,
                max_tool_calls=settings.agent_max_tool_calls,
                max_graph_steps=settings.agent_max_graph_steps,
                total_timeout_seconds=settings.agent_total_timeout_seconds,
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


async def _require_run(
    repository: TraceRepository,
    run_id: UUID,
) -> RunTraceRecord:
    run = await repository.get_run(run_id)
    if run is None:
        raise APIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="AGENT_RUN_NOT_FOUND",
            message="The requested agent run was not found.",
        )
    return run


async def _require_waiting_run(
    repository: TraceRepository,
    conversation_id: UUID,
    input_type: str,
) -> RunTraceRecord:
    run = await repository.get_waiting_run(conversation_id)
    if run is None or run.safe_output.get("type") != input_type:
        raise APIError(
            status_code=status.HTTP_409_CONFLICT,
            code="AGENT_INPUT_NOT_EXPECTED",
            message="The conversation is not waiting for this input.",
        )
    return run


def _initial_state(run: RunTraceRecord) -> AgriSenseState:
    safe_input = run.safe_input
    state: AgriSenseState = {
        "conversation_id": str(run.conversation_id),
        "run_id": str(run.id),
        "message": str(safe_input.get("message", "")),
        "language": str(safe_input.get("language", "en")),
        "intake": dict(safe_input.get("intake", {})),
    }
    confirmed = safe_input.get("confirmed_location")
    if isinstance(confirmed, dict):
        state["confirmed_location"] = confirmed
    planting_date = safe_input.get("planting_date")
    if isinstance(planting_date, str):
        state["planting_date"] = planting_date
    return state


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
        name="agrisense_tier0",
        status=AgentRunStatus.RUNNING.value,
        payload={"replay": True, "thread_id": str(run.conversation_id)},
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
        name="agrisense_tier0",
        status=run.status.value,
        payload=run.safe_output,
    )


def _accepted(run: RunTraceRecord) -> AgentRunAccepted:
    return AgentRunAccepted(
        run_id=run.id,
        status=run.status,
        stream_url=f"/api/v1/agent/runs/{run.id}/events",
    )


def _run_view(run: RunTraceRecord) -> AgentRunView:
    return AgentRunView.model_validate(
        {
            "run_id": run.id,
            "conversation_id": run.conversation_id,
            "status": run.status,
            "safe_output": run.safe_output,
            "error_code": run.error_code,
            "error_message": run.error_message,
            "provider": run.provider,
            "model": run.model,
            "fallback_reason": run.fallback_reason,
        }
    )


def _encode_sse(event: ProgressEvent) -> str:
    return f"id: {event.sequence}\nevent: {event.event.value}\ndata: {event.model_dump_json()}\n\n"


def _sanitize_message(message: str) -> str:
    redacted = _EMAIL.sub("[redacted-email]", message)
    redacted = _PHONE.sub("[redacted-phone]", redacted)
    return _SECRET_ASSIGNMENT.sub("[redacted-secret]", redacted)
