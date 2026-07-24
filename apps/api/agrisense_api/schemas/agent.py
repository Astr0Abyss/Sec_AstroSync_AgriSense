from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from agrisense_api.engines.schemas import (
    CalendarResult,
    CropRankingResponse,
    FinancialProjectionResult,
    RankedCrop,
    WeatherObservation,
)
from agrisense_api.schemas.common import APIModel, DataOrigin
from agrisense_api.schemas.intake import FarmerIntake, RequiredIntakeField
from agrisense_api.schemas.location import LocationCandidate


class AgentRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_FOR_INPUT = "waiting_for_input"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentStepStatus(StrEnum):
    STARTED = "started"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRYING = "retrying"


class ConfirmedLocation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=500)
    latitude: Decimal = Field(ge=-90, le=90)
    longitude: Decimal = Field(ge=-180, le=180)
    provider: str = Field(default="farmer-confirmed", min_length=1, max_length=100)


class AgentRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: UUID
    message: str = Field(min_length=1, max_length=4000)
    language: str = Field(default="en", min_length=2, max_length=16)
    intake: FarmerIntake = Field(default_factory=FarmerIntake)
    reply_to_field: RequiredIntakeField | None = None
    confirmed_location: ConfirmedLocation | None = None
    planting_date: date | None = None


class CropSelectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crop_id: str = Field(min_length=1, max_length=100)


class LocationConfirmationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location: ConfirmedLocation


class AgentRunAccepted(BaseModel):
    run_id: UUID
    status: AgentRunStatus
    stream_url: str


class AgentCitation(APIModel):
    chunk_id: str
    source_ids: list[str]
    source_title: str
    organization: str
    source_url: str | None = None
    similarity_score: float
    data_origin: DataOrigin = DataOrigin.CACHED


class EmptyAgentSafeOutput(APIModel):
    """Queued runs intentionally have no result payload yet."""


class IntakeFollowUpSafeOutput(APIModel):
    message: str
    missing_fields: list[str]
    requested_field: str | None
    collected_intake: FarmerIntake = Field(default_factory=FarmerIntake)
    data_origins: dict[str, DataOrigin] = Field(default_factory=dict)


class LocationConfirmationSafeOutput(APIModel):
    type: Literal["location_confirmation"]
    message: str
    candidates: list[LocationCandidate]
    collected_intake: FarmerIntake = Field(default_factory=FarmerIntake)
    data_origins: dict[str, DataOrigin] = Field(default_factory=dict)


class CropSelectionSafeOutput(APIModel):
    type: Literal["crop_selection"]
    message: str
    crops: list[RankedCrop]
    weather: WeatherObservation
    citations: list[AgentCitation]
    evidence_warning: str | None = None
    collected_intake: FarmerIntake = Field(default_factory=FarmerIntake)
    data_origins: dict[str, DataOrigin] = Field(default_factory=dict)


class CompletedAgentSafeOutput(APIModel):
    message: str
    highlights: list[str]
    evidence_warning: str | None = None
    selected_crop_id: str
    crop_ranking: CropRankingResponse
    season_plan: CalendarResult
    finance: FinancialProjectionResult
    weather: WeatherObservation
    citations: list[AgentCitation]
    source_ids: list[str]
    collected_intake: FarmerIntake = Field(default_factory=FarmerIntake)
    data_origins: dict[str, DataOrigin] = Field(default_factory=dict)


class FailedAgentSafeOutput(APIModel):
    message: str
    retryable: bool
    error_code: str
    collected_intake: FarmerIntake = Field(default_factory=FarmerIntake)
    data_origins: dict[str, DataOrigin] = Field(default_factory=dict)


AgentSafeOutput = (
    EmptyAgentSafeOutput
    | IntakeFollowUpSafeOutput
    | LocationConfirmationSafeOutput
    | CropSelectionSafeOutput
    | CompletedAgentSafeOutput
    | FailedAgentSafeOutput
)


class AgentRunView(BaseModel):
    run_id: UUID
    conversation_id: UUID
    status: AgentRunStatus
    safe_output: AgentSafeOutput = Field(default_factory=EmptyAgentSafeOutput)
    error_code: str | None = None
    error_message: str | None = None
    provider: str | None = None
    model: str | None = None
    fallback_reason: str | None = None


class TraceStepView(BaseModel):
    sequence: int
    step_type: str
    name: str
    status: AgentStepStatus
    safe_input: dict[str, Any] = Field(default_factory=dict)
    safe_output: dict[str, Any] = Field(default_factory=dict)
    source_metadata: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int | None = None
    error_class: str | None = None
    error_message: str | None = None


class AgentTraceView(BaseModel):
    run: AgentRunView
    steps: list[TraceStepView]


class ProgressEventType(StrEnum):
    INTAKE_STARTED = "intake_started"
    MISSING_FIELDS_DETECTED = "missing_fields_detected"
    LOCATION_CONFIRMED = "location_confirmed"
    WEATHER_FETCHED = "weather_fetched"
    RAG_RETRIEVED = "rag_retrieved"
    CROPS_RANKED = "crops_ranked"
    CROP_SELECTION_REQUIRED = "crop_selection_required"
    SEASON_PLAN_CREATED = "season_plan_created"
    FINANCE_CALCULATED = "finance_calculated"
    FINAL_RESPONSE_CREATED = "final_response_created"
    COMPLETED = "completed"
    FAILED = "failed"
    RUN_STARTED = "run.started"
    NODE_STARTED = "node.started"
    NODE_COMPLETED = "node.completed"
    NODE_FAILED = "node.failed"
    TOOL_STARTED = "tool.started"
    TOOL_COMPLETED = "tool.completed"
    TOOL_FAILED = "tool.failed"
    INPUT_REQUIRED = "input.required"
    RUN_COMPLETED = "run.completed"
    RUN_FAILED = "run.failed"


class ProgressEvent(BaseModel):
    event: ProgressEventType
    run_id: UUID
    sequence: int = Field(ge=0)
    occurred_at: datetime
    name: str
    status: str
    payload: dict[str, Any] = Field(default_factory=dict)
