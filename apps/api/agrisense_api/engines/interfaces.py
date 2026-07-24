from __future__ import annotations

from typing import Protocol

from agrisense_api.engines.records import CropBundle
from agrisense_api.engines.schemas import (
    CalendarRequest,
    CalendarResult,
    CropRankingRequest,
    CropRankingResponse,
    FinanceRequest,
    FinancialProjectionResult,
    WeatherRiskRequest,
    WeatherRiskResponse,
)


class CropDataRepository(Protocol):
    async def list_active_crops(self) -> list[CropBundle]: ...

    async def get_crop(self, crop_id: str) -> CropBundle | None: ...


class CropRankingService(Protocol):
    async def rank(self, request: CropRankingRequest) -> CropRankingResponse: ...


class FinancialService(Protocol):
    async def calculate(self, request: FinanceRequest) -> FinancialProjectionResult: ...


class SeasonCalendarService(Protocol):
    async def build(self, request: CalendarRequest) -> CalendarResult: ...


class WeatherRiskService(Protocol):
    def evaluate(self, request: WeatherRiskRequest) -> WeatherRiskResponse: ...
