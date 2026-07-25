from __future__ import annotations

import asyncio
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
        self._claim_lock = asyncio.Lock()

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

    async def get_latest_run(self, conversation_id: UUID) -> RunTraceRecord | None:
        matches = [run for run in self.runs.values() if run.conversation_id == conversation_id]
        return (
            sorted(
                matches,
                key=lambda run: (run.created_at, run.id.int),
                reverse=True,
            )[0]
            if matches
            else None
        )

    async def get_waiting_run(self, conversation_id: UUID) -> RunTraceRecord | None:
        matches = [
            run
            for run in self.runs.values()
            if run.conversation_id == conversation_id
            and run.status is AgentRunStatus.WAITING_FOR_INPUT
        ]
        return sorted(matches, key=lambda run: run.created_at, reverse=True)[0] if matches else None

    async def claim_run_execution(self, run_id: UUID) -> RunTraceRecord | None:
        async with self._claim_lock:
            run = self.runs[run_id]
            if run.status is not AgentRunStatus.QUEUED:
                return None
            run.status = AgentRunStatus.RUNNING
            return run

    async def claim_run_for_resume(
        self,
        run_id: UUID,
        *,
        safe_input: dict[str, Any],
    ) -> RunTraceRecord | None:
        async with self._claim_lock:
            run = self.runs[run_id]
            if run.status is not AgentRunStatus.WAITING_FOR_INPUT:
                return None
            run.status = AgentRunStatus.QUEUED
            run.safe_input = safe_input
            run.safe_output = {}
            run.error_code = None
            run.error_message = None
            run.completed_at = None
            return run

    async def update_safe_input(
        self,
        run_id: UUID,
        *,
        safe_input: dict[str, Any],
    ) -> RunTraceRecord:
        run = self.runs[run_id]
        run.safe_input = safe_input
        return run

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
        run = self.runs[run_id]
        run.status = status
        if status is AgentRunStatus.RUNNING:
            run.started_at = datetime.now(UTC)
        if status in {AgentRunStatus.COMPLETED, AgentRunStatus.FAILED}:
            run.completed_at = datetime.now(UTC)
        if safe_output is not None:
            run.safe_output = safe_output
        if safe_input is not None:
            run.safe_input = safe_input
        run.error_code = error_code
        run.error_message = error_message
        if provider is not None:
            run.provider = provider
        if model_name is not None:
            run.model = model_name
        if fallback_reason is not None:
            run.fallback_reason = fallback_reason
        if input_tokens is not None:
            run.input_tokens = input_tokens
        if output_tokens is not None:
            run.output_tokens = output_tokens
        if latency_ms is not None:
            run.latency_ms = latency_ms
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

    async def flush_steps(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def list_steps(self, run_id: UUID) -> list[StepTraceRecord]:
        return sorted(
            (step for step in self.steps.values() if step.agent_run_id == run_id),
            key=lambda step: step.sequence,
        )
