from __future__ import annotations

import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.agent.checkpoint import GraphCheckpointerDependency
from agrisense_api.agent.context import (
    ConversationContextRepository,
    SqlConversationContextRepository,
)
from agrisense_api.agent.model_routing import ModelRouter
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
from agrisense_api.schemas.intake import REQUIRED_INTAKE_FIELDS, RequiredIntakeField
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
    embedding_provider = getattr(request.app.state, "embedding_provider", None)
    return RealAgentServices(
        session=session,
        settings=settings,
        location_service=location_service,
        embedding_provider=embedding_provider,
    )


AgentServicesDependency = Annotated[AgentServices, Depends(get_agent_services)]


def get_model_router(request: Request) -> ModelRouter:
    return request.app.state.model_router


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
    run = await _require_latest_run(repository, conversation_id)
    resume = {"crop_id": payload.crop_id}
    if run.status is not AgentRunStatus.WAITING_FOR_INPUT:
        if run.safe_input.get("resume") == resume and run.status in {
            AgentRunStatus.QUEUED,
            AgentRunStatus.RUNNING,
            AgentRunStatus.COMPLETED,
        }:
            return _accepted(run)
        raise _input_not_expected()
    if run.safe_output.get("type") != "crop_selection":
        raise _input_not_expected()
    offered = {
        str(item.get("crop_id"))
        for item in run.safe_output.get("crops", [])
        if isinstance(item, dict) and item.get("budget_status") == "WITHIN_BUDGET"
    }
    if payload.crop_id not in offered:
        raise APIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="INVALID_CROP_SELECTION",
            message="Select a ranked crop that is within the confirmed budget.",
        )
    queued = await repository.claim_run_for_resume(
        run.id,
        safe_input={**run.safe_input, "resume": resume},
    )
    if queued is not None:
        return _accepted(queued)
    current = await _require_run(repository, run.id)
    if current.safe_input.get("resume") == resume:
        return _accepted(current)
    raise _input_not_expected()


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
    run = await _require_latest_run(repository, conversation_id)
    resume = {"location": payload.location.model_dump(mode="json")}
    if run.status is not AgentRunStatus.WAITING_FOR_INPUT:
        if run.safe_input.get("resume") == resume and run.status in {
            AgentRunStatus.QUEUED,
            AgentRunStatus.RUNNING,
            AgentRunStatus.COMPLETED,
        }:
            return _accepted(run)
        raise _input_not_expected()
    if run.safe_output.get("type") != "location_confirmation":
        raise _input_not_expected()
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
    queued = await repository.claim_run_for_resume(
        run.id,
        safe_input={**run.safe_input, "resume": resume},
    )
    if queued is not None:
        return _accepted(queued)
    current = await _require_run(repository, run.id)
    if current.safe_input.get("resume") == resume:
        return _accepted(current)
    raise _input_not_expected()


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
    last_event_id = _parse_last_event_id(request.headers.get("last-event-id"))

    async def events() -> AsyncIterator[str]:
        claimed = await repository.claim_run_execution(run.id)
        if claimed is not None:
            current = claimed
            resume = current.safe_input.get("resume")
            initial_state = None if isinstance(resume, dict) else _initial_state(current)
            async for event in stream_workflow(
                run_id=current.id,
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
                total_timeout_seconds=min(settings.agent_total_timeout_seconds, 75.0),
            ):
                if last_event_id is None or event.sequence > last_event_id:
                    yield _encode_sse(event)
            return

        current = await _require_run(repository, run.id)
        replay_start = _replay_sequence_start(current)
        if last_event_id is not None and last_event_id == replay_start - 1:
            return
        async for event in _replay_events(repository, current):
            if last_event_id is None or event.sequence > last_event_id:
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


async def _require_latest_run(
    repository: TraceRepository,
    conversation_id: UUID,
) -> RunTraceRecord:
    run = await repository.get_latest_run(conversation_id)
    if run is None:
        raise _input_not_expected()
    return run


def _input_not_expected() -> APIError:
    return APIError(
        status_code=status.HTTP_409_CONFLICT,
        code="AGENT_INPUT_NOT_EXPECTED",
        message="The conversation is not waiting for this input.",
    )


def _initial_state(run: RunTraceRecord) -> AgriSenseState:
    safe_input = run.safe_input
    state: AgriSenseState = {
        "conversation_id": str(run.conversation_id),
        "run_id": str(run.id),
        "message": str(safe_input.get("message", "")),
        "language": str(safe_input.get("language", "en")),
        "intake": dict(safe_input.get("intake", {})),
    }
    reply_to_field = safe_input.get("reply_to_field")
    if isinstance(reply_to_field, str) and reply_to_field in REQUIRED_INTAKE_FIELDS:
        state["reply_to_field"] = cast(RequiredIntakeField, reply_to_field)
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
    if run.status in {AgentRunStatus.QUEUED, AgentRunStatus.RUNNING}:
        return
    sequence = _replay_sequence_start(run)
    emitted_milestones: set[ProgressEventType] = set()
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
        if (
            step.status is AgentStepStatus.COMPLETED
            and step.name == "fetch_weather"
            and ProgressEventType.LOCATION_CONFIRMED not in emitted_milestones
        ):
            yield ProgressEvent(
                event=ProgressEventType.LOCATION_CONFIRMED,
                run_id=run.id,
                sequence=sequence,
                occurred_at=step.started_at or run.created_at,
                name="location_confirmed",
                status=AgentStepStatus.COMPLETED.value,
                payload={"replay": True},
            )
            emitted_milestones.add(ProgressEventType.LOCATION_CONFIRMED)
            sequence += 1

        milestone = (
            _REPLAY_MILESTONES.get(step.name) if step.status is AgentStepStatus.COMPLETED else None
        )
        if milestone is not None and milestone not in emitted_milestones:
            yield ProgressEvent(
                event=milestone,
                run_id=run.id,
                sequence=sequence,
                occurred_at=step.completed_at or step.started_at or run.created_at,
                name=step.name,
                status=step.status.value,
                payload={"replay": True},
            )
            emitted_milestones.add(milestone)
            sequence += 1

        yield ProgressEvent(
            event=_replay_step_event(step.step_type, step.status),
            run_id=run.id,
            sequence=sequence,
            occurred_at=step.completed_at or step.started_at or run.created_at,
            name=step.name,
            status=step.status.value,
            payload={"replay": True},
        )
        sequence += 1

    occurred_at = run.completed_at or datetime.now(UTC)
    if run.status is AgentRunStatus.WAITING_FOR_INPUT:
        yield ProgressEvent(
            event=ProgressEventType.INPUT_REQUIRED,
            run_id=run.id,
            sequence=sequence,
            occurred_at=occurred_at,
            name=str(run.safe_output.get("type", "farmer_input")),
            status=run.status.value,
            payload=run.safe_output,
        )
        return
    if run.status is AgentRunStatus.COMPLETED:
        for terminal in (
            ProgressEventType.COMPLETED,
            ProgressEventType.RUN_COMPLETED,
        ):
            yield ProgressEvent(
                event=terminal,
                run_id=run.id,
                sequence=sequence,
                occurred_at=occurred_at,
                name="agrisense_tier0",
                status=run.status.value,
                payload=run.safe_output,
            )
            sequence += 1
        return
    if run.status in {AgentRunStatus.FAILED, AgentRunStatus.CANCELLED}:
        for terminal in (ProgressEventType.FAILED, ProgressEventType.RUN_FAILED):
            yield ProgressEvent(
                event=terminal,
                run_id=run.id,
                sequence=sequence,
                occurred_at=occurred_at,
                name="agrisense_tier0",
                status=run.status.value,
                payload=run.safe_output,
            )
            sequence += 1


_REPLAY_MILESTONES = {
    "extract_intake": ProgressEventType.INTAKE_STARTED,
    "detect_missing": ProgressEventType.MISSING_FIELDS_DETECTED,
    "location_confirmed": ProgressEventType.LOCATION_CONFIRMED,
    "fetch_weather": ProgressEventType.WEATHER_FETCHED,
    "retrieve_evidence": ProgressEventType.RAG_RETRIEVED,
    "rank_crops": ProgressEventType.CROPS_RANKED,
    "request_crop_selection": ProgressEventType.CROP_SELECTION_REQUIRED,
    "build_season_plan": ProgressEventType.SEASON_PLAN_CREATED,
    "calculate_finance": ProgressEventType.FINANCE_CALCULATED,
    "explain": ProgressEventType.FINAL_RESPONSE_CREATED,
}


def _replay_step_event(
    step_type: str,
    step_status: AgentStepStatus,
) -> ProgressEventType:
    if step_type == "tool":
        if step_status is AgentStepStatus.COMPLETED:
            return ProgressEventType.TOOL_COMPLETED
        if step_status is AgentStepStatus.FAILED:
            return ProgressEventType.TOOL_FAILED
        return ProgressEventType.TOOL_STARTED
    if step_status is AgentStepStatus.FAILED:
        return ProgressEventType.NODE_FAILED
    if step_status in {AgentStepStatus.COMPLETED, AgentStepStatus.SKIPPED}:
        return ProgressEventType.NODE_COMPLETED
    return ProgressEventType.NODE_STARTED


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


def _replay_sequence_start(run: RunTraceRecord) -> int:
    value = run.safe_input.get("_event_cursor")
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _parse_last_event_id(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        parsed = int(value)
    except ValueError:
        return None
    return parsed if parsed >= 0 else None


def _sanitize_message(message: str) -> str:
    redacted = _EMAIL.sub("[redacted-email]", message)
    redacted = _PHONE.sub("[redacted-phone]", redacted)
    return _SECRET_ASSIGNMENT.sub("[redacted-secret]", redacted)
