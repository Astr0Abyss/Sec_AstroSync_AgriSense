from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from agrisense_api.tools.interfaces import (
    DEFAULT_TOOL_TIMEOUT_SECONDS,
    CalendarToolInput,
    CalendarToolOutput,
    CropRankingToolInput,
    CropRankingToolOutput,
    FinanceToolInput,
    FinanceToolOutput,
    MockSource,
    ToolErrorCode,
    ToolExecutionError,
    ToolRegistry,
    WeatherToolInput,
    WeatherToolOutput,
)

_MOCK_WARNING = "MOCK ONLY: replace this fixture before agricultural use."


class MockWeatherTool:
    name = "weather.mock"
    timeout_seconds = DEFAULT_TOOL_TIMEOUT_SECONDS
    max_retries = 0

    def __init__(self, *, should_fail: bool = False) -> None:
        self.should_fail = should_fail

    async def invoke(self, tool_input: WeatherToolInput) -> WeatherToolOutput:
        if self.should_fail:
            raise ToolExecutionError(
                code=ToolErrorCode.MOCK_FAILURE,
                message="The mocked weather tool failed.",
                retryable=False,
            )
        return WeatherToolOutput(
            source=MockSource(
                provider=self.name,
                attribution="Deterministic development fixture; not Open-Meteo data.",
            ),
            observed_at=datetime(2026, 7, 24, tzinfo=UTC),
            temperature_c=Decimal("30.0"),
            precipitation_mm=Decimal("0.0"),
            warning=_MOCK_WARNING,
        )


class MockCropRankingTool:
    name = "crop_ranking.mock"
    timeout_seconds = DEFAULT_TOOL_TIMEOUT_SECONDS
    max_retries = 0

    async def invoke(self, tool_input: CropRankingToolInput) -> CropRankingToolOutput:
        return CropRankingToolOutput(
            source=MockSource(
                provider=self.name,
                attribution="Static ordering fixture; no suitability scoring was performed.",
            ),
            crop_ids=["mock-crop-a", "mock-crop-b", "mock-crop-c"],
            warning=_MOCK_WARNING,
        )


class MockCalendarTool:
    name = "calendar.mock"
    timeout_seconds = DEFAULT_TOOL_TIMEOUT_SECONDS
    max_retries = 0

    async def invoke(self, tool_input: CalendarToolInput) -> CalendarToolOutput:
        return CalendarToolOutput(
            source=MockSource(
                provider=self.name,
                attribution="Empty calendar fixture; no dates were calculated.",
            ),
            implementation_status="not_implemented",
            activities=[],
            warning=_MOCK_WARNING,
        )


class MockFinanceTool:
    name = "finance.mock"
    timeout_seconds = DEFAULT_TOOL_TIMEOUT_SECONDS
    max_retries = 0

    async def invoke(self, tool_input: FinanceToolInput) -> FinanceToolOutput:
        return FinanceToolOutput(
            source=MockSource(
                provider=self.name,
                attribution="Empty finance fixture; no arithmetic was performed.",
            ),
            implementation_status="not_implemented",
            line_items=[],
            warning=_MOCK_WARNING,
        )


def get_mock_tool_registry(*, weather_should_fail: bool = False) -> ToolRegistry:
    return ToolRegistry(
        weather=MockWeatherTool(should_fail=weather_should_fail),
        crop_ranking=MockCropRankingTool(),
        calendar=MockCalendarTool(),
        finance=MockFinanceTool(),
    )
