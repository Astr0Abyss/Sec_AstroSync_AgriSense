from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated, Any, Protocol
from uuid import UUID, uuid4

from fastapi import Depends
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.db.models.entities import AgentRun, AgentStep
from agrisense_api.db.session import get_db_session
from agrisense_api.schemas.agent import AgentRunStatus, AgentStepStatus


@dataclass
class RunTraceRecord:
    id: UUID
    conversation_id: UUID
    status: AgentRunStatus
    safe_input: dict[str, Any] = field(default_factory=dict)
    safe_output: dict[str, Any] = field(default_factory=dict)
    error_code: str | None = None
    error_message: str | None = None
    provider: str | None = None
    model: str | None = None
    fallback_reason: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class StepTraceRecord:
    id: UUID
    agent_run_id: UUID
    sequence: int
    step_type: str
    name: str
    status: AgentStepStatus
    safe_input: dict[str, Any] = field(default_factory=dict)
    safe_output: dict[str, Any] = field(default_factory=dict)
    source_metadata: dict[str, Any] = field(default_factory=dict)
    duration_ms: int | None = None
    error_class: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class TraceRepository(Protocol):
    async def create_run(
        self,
        *,
        conversation_id: UUID,
        safe_input: dict[str, Any],
        request_id: str | None,
    ) -> RunTraceRecord: ...

    async def get_run(self, run_id: UUID) -> RunTraceRecord | None: ...

    async def get_latest_run(self, conversation_id: UUID) -> RunTraceRecord | None: ...

    async def get_waiting_run(self, conversation_id: UUID) -> RunTraceRecord | None: ...

    async def claim_run_execution(self, run_id: UUID) -> RunTraceRecord | None: ...

    async def claim_run_for_resume(
        self,
        run_id: UUID,
        *,
        safe_input: dict[str, Any],
    ) -> RunTraceRecord | None: ...

    async def update_safe_input(
        self,
        run_id: UUID,
        *,
        safe_input: dict[str, Any],
    ) -> RunTraceRecord: ...

    async def update_run(
        self,
        run_id: UUID,
        *,
        status: AgentRunStatus,
        safe_input: dict[str, Any] | None = None,
        safe_output: dict[str, Any] | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
        provider: str | None = None,
        model_name: str | None = None,
        fallback_reason: str | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        latency_ms: int | None = None,
    ) -> RunTraceRecord: ...

    async def start_step(
        self,
        *,
        run_id: UUID,
        sequence: int,
        step_type: str,
        name: str,
        safe_input: dict[str, Any],
    ) -> StepTraceRecord: ...

    async def finish_step(
        self,
        step_id: UUID,
        *,
        status: AgentStepStatus,
        safe_output: dict[str, Any] | None = None,
        source_metadata: dict[str, Any] | None = None,
        duration_ms: int,
        error_class: str | None = None,
        error_message: str | None = None,
    ) -> StepTraceRecord: ...

    async def flush_steps(self) -> None: ...

    async def rollback(self) -> None: ...

    async def list_steps(self, run_id: UUID) -> list[StepTraceRecord]: ...


def _run_record(model: AgentRun) -> RunTraceRecord:
    return RunTraceRecord(
        id=model.id,
        conversation_id=model.conversation_id,
        status=AgentRunStatus(model.status),
        safe_input=model.safe_input,
        safe_output=model.safe_output,
        error_code=model.error_code,
        error_message=model.error_message,
        provider=model.provider,
        model=model.model,
        fallback_reason=model.fallback_reason,
        input_tokens=model.input_tokens,
        output_tokens=model.output_tokens,
        latency_ms=model.latency_ms,
        started_at=model.started_at,
        completed_at=model.completed_at,
        created_at=model.created_at,
    )


def _step_record(model: AgentStep) -> StepTraceRecord:
    return StepTraceRecord(
        id=model.id,
        agent_run_id=model.agent_run_id,
        sequence=model.sequence,
        step_type=model.step_type,
        name=model.name,
        status=AgentStepStatus(model.status),
        safe_input=model.safe_input,
        safe_output=model.safe_output,
        source_metadata=model.source_metadata,
        duration_ms=model.duration_ms,
        error_class=model.error_class,
        error_message=model.error_message,
        started_at=model.started_at,
        completed_at=model.completed_at,
    )


class SqlTraceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._pending_steps: dict[UUID, AgentStep] = {}

    async def create_run(
        self,
        *,
        conversation_id: UUID,
        safe_input: dict[str, Any],
        request_id: str | None,
    ) -> RunTraceRecord:
        now = datetime.now(UTC)
        model = AgentRun(
            id=uuid4(),
            conversation_id=conversation_id,
            status=AgentRunStatus.QUEUED.value,
            request_id=request_id,
            safe_input=safe_input,
            safe_output={},
            created_at=now,
        )
        self._session.add(model)
        await self._session.commit()
        return _run_record(model)

    async def get_run(self, run_id: UUID) -> RunTraceRecord | None:
        model = await self._session.get(
            AgentRun,
            run_id,
            populate_existing=True,
        )
        return _run_record(model) if model is not None else None

    async def get_latest_run(self, conversation_id: UUID) -> RunTraceRecord | None:
        model = await self._session.scalar(
            select(AgentRun)
            .where(AgentRun.conversation_id == conversation_id)
            .order_by(AgentRun.created_at.desc(), AgentRun.id.desc())
            .limit(1)
        )
        return _run_record(model) if model is not None else None

    async def get_waiting_run(self, conversation_id: UUID) -> RunTraceRecord | None:
        model = await self._session.scalar(
            select(AgentRun)
            .where(
                AgentRun.conversation_id == conversation_id,
                AgentRun.status == AgentRunStatus.WAITING_FOR_INPUT.value,
            )
            .order_by(AgentRun.created_at.desc())
            .limit(1)
        )
        return _run_record(model) if model is not None else None

    async def claim_run_execution(self, run_id: UUID) -> RunTraceRecord | None:
        now = datetime.now(UTC)
        model = await self._session.scalar(
            update(AgentRun)
            .where(
                AgentRun.id == run_id,
                AgentRun.status == AgentRunStatus.QUEUED.value,
            )
            .values(
                status=AgentRunStatus.RUNNING.value,
                started_at=now,
            )
            .returning(AgentRun)
        )
        await self._session.commit()
        return _run_record(model) if model is not None else None

    async def claim_run_for_resume(
        self,
        run_id: UUID,
        *,
        safe_input: dict[str, Any],
    ) -> RunTraceRecord | None:
        model = await self._session.scalar(
            update(AgentRun)
            .where(
                AgentRun.id == run_id,
                AgentRun.status == AgentRunStatus.WAITING_FOR_INPUT.value,
            )
            .values(
                status=AgentRunStatus.QUEUED.value,
                safe_input=safe_input,
                safe_output={},
                error_code=None,
                error_message=None,
                completed_at=None,
            )
            .returning(AgentRun)
        )
        await self._session.commit()
        return _run_record(model) if model is not None else None

    async def update_safe_input(
        self,
        run_id: UUID,
        *,
        safe_input: dict[str, Any],
    ) -> RunTraceRecord:
        model = await self._require_run(run_id)
        model.safe_input = safe_input
        await self._session.commit()
        return _run_record(model)

    async def update_run(
        self,
        run_id: UUID,
        *,
        status: AgentRunStatus,
        safe_input: dict[str, Any] | None = None,
        safe_output: dict[str, Any] | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
        provider: str | None = None,
        model_name: str | None = None,
        fallback_reason: str | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        latency_ms: int | None = None,
    ) -> RunTraceRecord:
        model = await self._require_run(run_id)
        now = datetime.now(UTC)
        model.status = status.value
        if status is AgentRunStatus.RUNNING and model.started_at is None:
            model.started_at = now
        if status in {AgentRunStatus.COMPLETED, AgentRunStatus.FAILED}:
            model.completed_at = now
        if safe_output is not None:
            model.safe_output = safe_output
        if safe_input is not None:
            model.safe_input = safe_input
        model.error_code = error_code
        model.error_message = error_message
        if provider is not None:
            model.provider = provider
        if model_name is not None:
            model.model = model_name
        if fallback_reason is not None:
            model.fallback_reason = fallback_reason
        if input_tokens is not None:
            model.input_tokens = input_tokens
        if output_tokens is not None:
            model.output_tokens = output_tokens
        if latency_ms is not None:
            model.latency_ms = latency_ms
        await self._session.commit()
        return _run_record(model)

    async def start_step(
        self,
        *,
        run_id: UUID,
        sequence: int,
        step_type: str,
        name: str,
        safe_input: dict[str, Any],
    ) -> StepTraceRecord:
        now = datetime.now(UTC)
        model = AgentStep(
            id=uuid4(),
            agent_run_id=run_id,
            sequence=sequence,
            step_type=step_type,
            name=name,
            status=AgentStepStatus.STARTED.value,
            safe_input=safe_input,
            safe_output={},
            source_metadata={},
            started_at=now,
            created_at=now,
        )
        self._session.add(model)
        # Keep the start record pending in this request-scoped repository.
        # SSE already exposes the live "started" state; committing once when
        # the step settles avoids a second cross-region Neon transaction.
        self._pending_steps[model.id] = model
        return _step_record(model)

    async def finish_step(
        self,
        step_id: UUID,
        *,
        status: AgentStepStatus,
        safe_output: dict[str, Any] | None = None,
        source_metadata: dict[str, Any] | None = None,
        duration_ms: int,
        error_class: str | None = None,
        error_message: str | None = None,
    ) -> StepTraceRecord:
        model = self._pending_steps.pop(step_id, None)
        if model is None:
            model = await self._session.get(AgentStep, step_id)
        if model is None:
            raise LookupError("Agent step not found")
        model.status = status.value
        model.safe_output = safe_output or {}
        model.source_metadata = source_metadata or {}
        model.duration_ms = duration_ms
        model.error_class = error_class
        model.error_message = error_message
        model.completed_at = datetime.now(UTC)
        return _step_record(model)

    async def flush_steps(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()
        self._pending_steps.clear()

    async def list_steps(self, run_id: UUID) -> list[StepTraceRecord]:
        result = await self._session.scalars(
            select(AgentStep).where(AgentStep.agent_run_id == run_id).order_by(AgentStep.sequence)
        )
        return [_step_record(model) for model in result.all()]

    async def _require_run(self, run_id: UUID) -> AgentRun:
        model = await self._session.get(AgentRun, run_id)
        if model is None:
            raise LookupError("Agent run not found")
        return model


SessionDependency = Annotated[AsyncSession, Depends(get_db_session)]


async def get_trace_repository(session: SessionDependency) -> AsyncIterator[TraceRepository]:
    yield SqlTraceRepository(session)
