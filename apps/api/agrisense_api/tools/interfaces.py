from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from agrisense_api.schemas.intake import FarmerIntake

DEFAULT_TOOL_TIMEOUT_SECONDS = 20


class ToolErrorCode(StrEnum):
    TIMEOUT = "tool_timeout"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    INVALID_INPUT = "invalid_input"
    MOCK_FAILURE = "mock_failure"


class ToolExecutionError(RuntimeError):
    def __init__(
        self,
        *,
        code: ToolErrorCode,
        message: str,
        retryable: bool,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.safe_message = message
        self.retryable = retryable


class MockSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    is_mock: bool = True
    attribution: str
    fixture_version: str = "intake-trace-v1"


class WeatherToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location: str = Field(min_length=1, max_length=500)
    target_season: str = Field(min_length=1, max_length=100)


class WeatherToolOutput(BaseModel):
    source: MockSource
    observed_at: datetime
    temperature_c: Decimal
    precipitation_mm: Decimal
    warning: str


class CropRankingToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intake: FarmerIntake
    weather: WeatherToolOutput


class CropRankingToolOutput(BaseModel):
    source: MockSource
    crop_ids: list[str]
    warning: str


class CalendarToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crop_id: str = Field(min_length=1, max_length=100)
    target_season: str = Field(min_length=1, max_length=100)


class CalendarToolOutput(BaseModel):
    source: MockSource
    implementation_status: str
    activities: list[str]
    warning: str


class FinanceToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intake: FarmerIntake
    crop_id: str = Field(min_length=1, max_length=100)


class FinanceToolOutput(BaseModel):
    source: MockSource
    implementation_status: str
    line_items: list[str]
    warning: str


class WeatherTool(Protocol):
    name: str
    timeout_seconds: int
    max_retries: int

    async def invoke(self, tool_input: WeatherToolInput) -> WeatherToolOutput: ...


class CropRankingTool(Protocol):
    name: str
    timeout_seconds: int
    max_retries: int

    async def invoke(self, tool_input: CropRankingToolInput) -> CropRankingToolOutput: ...


class CalendarTool(Protocol):
    name: str
    timeout_seconds: int
    max_retries: int

    async def invoke(self, tool_input: CalendarToolInput) -> CalendarToolOutput: ...


class FinanceTool(Protocol):
    name: str
    timeout_seconds: int
    max_retries: int

    async def invoke(self, tool_input: FinanceToolInput) -> FinanceToolOutput: ...


@dataclass(frozen=True)
class ToolRegistry:
    weather: WeatherTool
    crop_ranking: CropRankingTool
    calendar: CalendarTool
    finance: FinanceTool
