from __future__ import annotations

import re
from datetime import UTC, date
from decimal import Decimal
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.core.config import Settings
from agrisense_api.engines.calendar import DeterministicSeasonCalendarEngine
from agrisense_api.engines.finance import DeterministicFinancialEngine
from agrisense_api.engines.ranking import DeterministicCropRankingEngine
from agrisense_api.engines.repository import SqlAlchemyCropDataRepository
from agrisense_api.engines.schemas import (
    AreaUnit,
    CalendarRequest,
    CalendarResult,
    CropRankingRequest,
    CropRankingResponse,
    FinanceRequest,
    FinancialProjectionResult,
    WaterAvailability,
    WeatherObservation,
)
from agrisense_api.rag.embeddings import OpenAIEmbeddingProvider
from agrisense_api.rag.retrieval import PgvectorRetriever
from agrisense_api.rag.schemas import RagRetrievalQuery, RagRetrievalResult
from agrisense_api.schemas.agent import ConfirmedLocation
from agrisense_api.schemas.intake import FarmerIntake
from agrisense_api.schemas.location import LocationCandidate, LocationSearchInput
from agrisense_api.schemas.weather import WeatherRequest, WeatherResult
from agrisense_api.services.location import LocationSearchService
from agrisense_api.services.weather import get_weather


class AgentServiceError(RuntimeError):
    def __init__(self, code: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.safe_message = message
        self.retryable = retryable


class AgentServices(Protocol):
    async def search_locations(self, location_text: str) -> list[LocationCandidate]: ...

    async def fetch_weather(self, location: ConfirmedLocation) -> WeatherResult: ...

    async def retrieve_evidence(
        self,
        *,
        query: str,
        crop_id: str | None = None,
        top_k: int = 5,
    ) -> list[RagRetrievalResult]: ...

    async def rank_crops(
        self,
        *,
        intake: FarmerIntake,
        weather: WeatherObservation,
    ) -> CropRankingResponse: ...

    async def build_calendar(
        self,
        *,
        crop_id: str,
        intake: FarmerIntake,
        weather: WeatherObservation,
        planting_date: date | None,
    ) -> CalendarResult: ...

    async def calculate_finance(
        self,
        *,
        crop_id: str,
        intake: FarmerIntake,
    ) -> FinancialProjectionResult: ...


class RealAgentServices:
    """Adapters that connect the controlled graph to the existing real services."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        location_service: LocationSearchService,
    ) -> None:
        crop_repository = SqlAlchemyCropDataRepository(session)
        self._session = session
        self._settings = settings
        self._location_service = location_service
        self._crop_repository = crop_repository
        self._ranking = DeterministicCropRankingEngine(crop_repository)
        self._finance = DeterministicFinancialEngine(crop_repository)
        self._calendar = DeterministicSeasonCalendarEngine(crop_repository)

    async def search_locations(self, location_text: str) -> list[LocationCandidate]:
        parts = [part.strip() for part in location_text.split(",") if part.strip()]
        if not parts:
            raise AgentServiceError("invalid_location", "A Bangladesh location is required.")
        upazila = parts[0]
        district = parts[1] if len(parts) > 1 else parts[0]
        result = await self._location_service.search(
            LocationSearchInput(district=district, upazila=upazila)
        )
        return result.candidates

    async def fetch_weather(self, location: ConfirmedLocation) -> WeatherResult:
        return await get_weather(
            tool_input=WeatherRequest(
                latitude=float(location.latitude),
                longitude=float(location.longitude),
                forecast_days=7,
            ),
            settings=self._settings,
        )

    async def retrieve_evidence(
        self,
        *,
        query: str,
        crop_id: str | None = None,
        top_k: int = 5,
    ) -> list[RagRetrievalResult]:
        if self._settings.openai_api_key is None:
            raise AgentServiceError(
                "embedding_provider_not_configured",
                "Agricultural evidence retrieval is not configured.",
            )
        embedding_provider = OpenAIEmbeddingProvider(
            api_key=self._settings.openai_api_key,
            model=self._settings.openai_embedding_model,
            dimensions=self._settings.openai_embedding_dimensions,
            base_url=self._settings.openai_base_url,
            timeout_seconds=self._settings.http_read_timeout_seconds,
        )
        try:
            retriever = PgvectorRetriever(self._session, embedding_provider)
            return await retriever.retrieve(
                RagRetrievalQuery(
                    query=query,
                    crop_id=crop_id,
                    status="validated",
                    top_k=top_k,
                )
            )
        finally:
            await embedding_provider.close()

    async def rank_crops(
        self,
        *,
        intake: FarmerIntake,
        weather: WeatherObservation,
    ) -> CropRankingResponse:
        farm_size, area_unit = _area(intake)
        return await self._ranking.rank(
            CropRankingRequest(
                season=_required_text(intake.target_season, "target season"),
                soil_type=_required_text(intake.soil_type, "soil type"),
                water_availability=_water_availability(intake.water_availability),
                budget_bdt=_required_decimal(intake.budget, "budget"),
                farm_size=farm_size,
                farm_size_unit=area_unit,
                weather=weather,
                top_k=3,
            )
        )

    async def build_calendar(
        self,
        *,
        crop_id: str,
        intake: FarmerIntake,
        weather: WeatherObservation,
        planting_date: date | None,
    ) -> CalendarResult:
        farm_size, area_unit = _area(intake)
        selected_date = planting_date or await self._next_planting_date(
            crop_id,
            _required_text(intake.target_season, "target season"),
        )
        return await self._calendar.build(
            CalendarRequest(
                crop_id=crop_id,
                season=_required_text(intake.target_season, "target season"),
                planting_date=selected_date,
                farm_size=farm_size,
                farm_size_unit=area_unit,
                weather=weather,
            )
        )

    async def calculate_finance(
        self,
        *,
        crop_id: str,
        intake: FarmerIntake,
    ) -> FinancialProjectionResult:
        farm_size, area_unit = _area(intake)
        return await self._finance.calculate(
            FinanceRequest(
                crop_id=crop_id,
                farm_size=farm_size,
                farm_size_unit=area_unit,
            )
        )

    async def _next_planting_date(self, crop_id: str, season: str) -> date:
        crop = await self._crop_repository.get_crop(crop_id)
        if crop is None:
            raise AgentServiceError("crop_not_found", "The selected crop was not found.")
        normalized_season = _normalize(season)
        planting_types = {"sowing", "planting", "transplanting", "nursery_sowing"}
        rows = [
            row
            for row in crop.calendar
            if row.activity_type in planting_types
            and (
                normalized_season in _normalize(row.season or "")
                or normalized_season in _normalize(row.activity)
            )
            and row.start_month_day is not None
        ]
        if not rows:
            rows = [
                row
                for row in crop.calendar
                if row.activity_type in planting_types and row.start_month_day is not None
            ]
        if not rows:
            raise AgentServiceError(
                "calendar_data_missing",
                "The selected crop has no structured planting window.",
            )
        start_month_day = sorted(rows, key=lambda row: row.record_id)[0].start_month_day
        if start_month_day is None:
            raise AgentServiceError(
                "calendar_data_missing",
                "The selected crop has no structured planting window.",
            )
        month, day = map(int, start_month_day.split("-"))
        today = date.today()
        candidate = date(today.year, month, day)
        return candidate if candidate >= today else date(today.year + 1, month, day)


def weather_observation(result: WeatherResult) -> WeatherObservation:
    temperatures = [
        value
        for value in (
            result.current.temperature_2m,
            *(item.temperature_2m_max for item in result.daily.items),
        )
        if value is not None
    ]
    rain_values = [item.rain_sum for item in result.daily.items if item.rain_sum is not None]
    wind_values = [
        value
        for value in (
            result.current.wind_speed_10m,
            *(item.wind_speed_10m_max for item in result.daily.items),
        )
        if value is not None
    ]
    precipitation_values = [
        item.precipitation_sum for item in result.daily.items if item.precipitation_sum is not None
    ]
    if not temperatures or not rain_values or not wind_values:
        raise AgentServiceError(
            "weather_values_missing",
            "The weather provider omitted values required for deterministic planning.",
        )
    return WeatherObservation(
        observed_at=result.retrieved_at.astimezone(UTC),
        temperature_c=Decimal(str(max(temperatures))),
        forecast_precipitation_mm=Decimal(str(sum(precipitation_values))),
        max_daily_rain_mm=Decimal(str(max(rain_values))),
        max_wind_kph=Decimal(str(max(wind_values))),
        is_stale=result.is_stale,
    )


def _required_text(value: str | None, label: str) -> str:
    if value is None:
        raise AgentServiceError("missing_intake", f"The {label} is required.")
    return value


def _required_decimal(value: Decimal | None, label: str) -> Decimal:
    if value is None:
        raise AgentServiceError("missing_intake", f"The {label} is required.")
    return value


def _area(intake: FarmerIntake) -> tuple[Decimal, AreaUnit]:
    if intake.farm_size is None:
        raise AgentServiceError("missing_intake", "Farm size is required.")
    try:
        unit = AreaUnit(intake.farm_size.unit.value)
    except ValueError:
        raise AgentServiceError(
            "incompatible_area_unit",
            "Farm size must use acre, hectare, bigha, or decimal.",
        ) from None
    return intake.farm_size.value, unit


def _water_availability(value: str | None) -> WaterAvailability:
    normalized = _normalize(_required_text(value, "water availability"))
    if "rain" in normalized or "none" in normalized:
        return WaterAvailability.RAINFED
    if any(term in normalized for term in ("limited", "scarce", "low")):
        return WaterAvailability.LIMITED
    if any(term in normalized for term in ("reliable", "deep", "canal", "pump", "tube")):
        return WaterAvailability.RELIABLE
    return WaterAvailability.MODERATE


def _normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()
