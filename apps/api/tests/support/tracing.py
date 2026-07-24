from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from agrisense_api.schemas.agent import AgentRunStatus, AgentStepStatus
from agrisense_api.tracing.repository import RunTraceRecord, StepTraceRecord


class MemoryTraceRepository:
    """Test double for PostgreSQL trace persistence; never used by the app."""

    def __init__(self) -> None:
        self.runs: dict[UUID, RunTraceRecord] = {}
        self.steps: dict[UUID, StepTraceRecord] = {}

    async def create_run(
        self,
        *,
        conversation_id: UUID,
        safe_input: dict[str, Any],
        request_id: str | None,
    ) -> RunTraceRecord:
        run = RunTraceRecord(
            id=uuid4(),
            conversation_id=conversation_id,
            status=AgentRunStatus.QUEUED,
            safe_input=safe_input,
        )
        self.runs[run.id] = run
        return run

    async def get_run(self, run_id: UUID) -> RunTraceRecord | None:
        return self.runs.get(run_id)

    async def update_run(
        self,
        run_id: UUID,
        *,
        status: AgentRunStatus,
        safe_output: dict[str, Any] | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> RunTraceRecord:
        run = self.runs[run_id]
        run.status = status
        if status is AgentRunStatus.RUNNING:
            run.started_at = datetime.now(UTC)
        if status in {AgentRunStatus.COMPLETED, AgentRunStatus.FAILED}:
            run.completed_at = datetime.now(UTC)
        if safe_output is not None:
            run.safe_output = safe_output
        run.error_code = error_code
        run.error_message = error_message
        return run

    async def start_step(
        self,
        *,
        run_id: UUID,
        sequence: int,
        step_type: str,
        name: str,
        safe_input: dict[str, Any],
    ) -> StepTraceRecord:
        step = StepTraceRecord(
            id=uuid4(),
            agent_run_id=run_id,
            sequence=sequence,
            step_type=step_type,
            name=name,
            status=AgentStepStatus.STARTED,
            safe_input=safe_input,
            started_at=datetime.now(UTC),
        )
        self.steps[step.id] = step
        return step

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
        step = self.steps[step_id]
        step.status = status
        step.safe_output = safe_output or {}
        step.source_metadata = source_metadata or {}
        step.duration_ms = duration_ms
        step.error_class = error_class
        step.error_message = error_message
        step.completed_at = datetime.now(UTC)
        return step

    async def list_steps(self, run_id: UUID) -> list[StepTraceRecord]:
        return sorted(
            (step for step in self.steps.values() if step.agent_run_id == run_id),
            key=lambda step: step.sequence,
        )
