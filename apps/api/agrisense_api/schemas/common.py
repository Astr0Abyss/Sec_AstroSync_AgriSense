from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HealthResponse(APIModel):
    status: Literal["ok"]


class ReadinessStatus(StrEnum):
    READY = "ready"
    NOT_READY = "not_ready"


class ReadinessCheckStatus(StrEnum):
    OK = "ok"
    MISSING = "missing"
    NOT_CONFIGURED = "not_configured"
    NOT_CHECKED = "not_checked"
    INVALID = "invalid"
    ERROR = "error"


class DataOrigin(StrEnum):
    """Truthful origin label for provider and calculated results."""

    LIVE = "live"
    CACHED = "cached"
    FALLBACK = "fallback"
    ESTIMATED = "estimated"
    UNAVAILABLE = "unavailable"


class ReadinessResponse(APIModel):
    status: ReadinessStatus
    checks: dict[str, ReadinessCheckStatus]


class ErrorDetail(APIModel):
    code: str
    message: str
    retryable: bool = False
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorEnvelope(APIModel):
    error: ErrorDetail
    request_id: str


class AgentStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_FOR_INPUT = "waiting_for_input"
    COMPLETED = "completed"
    FAILED = "failed"


class ToolCallTraceStatus(StrEnum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
