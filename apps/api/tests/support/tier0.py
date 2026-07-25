from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from agrisense_api.agent.model_routing import (
    ModelFailureCode,
    ModelProviderError,
    StructuredModelProvider,
)
from agrisense_api.agent.services import AgentServiceError
from agrisense_api.engines.calendar import DeterministicSeasonCalendarEngine
from agrisense_api.engines.finance import DeterministicFinancialEngine
from agrisense_api.engines.ranking import DeterministicCropRankingEngine
from agrisense_api.engines.repository import InMemoryCropDataRepository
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
from agrisense_api.rag.schemas import RagRetrievalResult
from agrisense_api.schemas.agent import ConfirmedLocation
from agrisense_api.schemas.common import DataOrigin
from agrisense_api.schemas.intake import FarmerIntake
from agrisense_api.schemas.location import LocationCandidate
from agrisense_api.schemas.weather import (
    CurrentWeather,
    DailyForecast,
    DailyForecastItem,
    HourlyForecast,
    WeatherProviderMeta,
    WeatherResult,
)
from tests.support.crop_engines import crop_bundle


class ScriptedModelProvider(StructuredModelProvider):
    def __init__(
        self,
        name: str,
        *,
        fail: ModelProviderError | None = None,
        intake_payload: dict[str, Any] | None = None,
    ) -> None:
        self.name = name
        self.model = f"{name}-test-model"
        self.fail = fail
        self.intake_payload = intake_payload or {}
        self.calls: list[str] = []
        self.prompts: list[tuple[str, str]] = []

    async def generate_json(
        self,
        *,
        prompt: str,
        schema_name: str,
        json_schema: dict[str, Any],
    ) -> tuple[dict[str, Any], int | None, int | None]:
        del json_schema
        self.calls.append(schema_name)
        self.prompts.append((schema_name, prompt))
        if self.fail is not None:
            raise self.fail
        if schema_name == "IntakeExtraction":
            return (
                {
                    "intake": self.intake_payload,
                    "explicit_fields": sorted(self.intake_payload),
                },
                10,
                5,
            )
        return (
            {
                "message": (
                    "The selected crop uses the supplied weather, structured calendar, "
                    "financial projection, and cited evidence."
                ),
                "highlights": ["Scores and finances were calculated deterministically."],
                "citation_ids": [],
                "evidence_warning": None,
            },
            20,
            10,
        )


def retryable_timeout() -> ModelProviderError:
    return ModelProviderError(
        ModelFailureCode.TIMEOUT,
        "The model provider timed out.",
        retryable=True,
    )


class Tier0TestServices:
    """Mocks external boundaries but invokes the real deterministic engines."""

    def __init__(
        self,
        *,
        weather_failure: bool = False,
        rag_score: float = 0.92,
        ambiguous_location: bool = False,
        empty_rag: bool = False,
        rag_content: str = "Validated agronomic evidence for testing.",
        rag_source_id: str | None = None,
        duplicate_rag: bool = False,
    ) -> None:
        repository = InMemoryCropDataRepository(
            [
                crop_bundle("wheat", cost_per_acre="1000", price_per_kg="24"),
                crop_bundle("maize", cost_per_acre="1100", price_per_kg="23"),
                crop_bundle("potato", cost_per_acre="1200", price_per_kg="22"),
            ]
        )
        self.ranking = DeterministicCropRankingEngine(repository)
        self.finance = DeterministicFinancialEngine(repository)
        self.calendar = DeterministicSeasonCalendarEngine(repository)
        self.weather_failure = weather_failure
        self.rag_score = rag_score
        self.ambiguous_location = ambiguous_location
        self.empty_rag = empty_rag
        self.rag_content = rag_content
        self.rag_source_id = rag_source_id
        self.duplicate_rag = duplicate_rag
        self.calls: list[str] = []
        self.rag_requests: list[dict[str, Any]] = []

    async def search_locations(self, location_text: str) -> list[LocationCandidate]:
        self.calls.append("location")
        candidates = [
            LocationCandidate(
                display_name=f"{location_text}, Bangladesh",
                latitude=Decimal("25.7439"),
                longitude=Decimal("89.2752"),
                place_type="town",
                importance=0.8,
            )
        ]
        if self.ambiguous_location:
            candidates.append(
                LocationCandidate(
                    display_name=f"{location_text} Sadar, Bangladesh",
                    latitude=Decimal("25.7500"),
                    longitude=Decimal("89.2800"),
                    place_type="administrative",
                    importance=0.7,
                )
            )
        return candidates

    async def fetch_weather(self, location: ConfirmedLocation) -> WeatherResult:
        del location
        self.calls.append("weather")
        if self.weather_failure:
            raise AgentServiceError(
                "weather_unavailable",
                "Live weather is temporarily unavailable.",
                retryable=True,
            )
        return weather_result()

    async def retrieve_evidence(
        self,
        *,
        query: str,
        crop_id: str | None = None,
        top_k: int = 5,
    ) -> list[RagRetrievalResult]:
        self.calls.append("rag")
        self.rag_requests.append(
            {
                "query": query,
                "crop_id": crop_id,
                "top_k": top_k,
            }
        )
        if self.empty_rag:
            return []
        selected = crop_id or "wheat"
        result = RagRetrievalResult(
            chunk_id=f"chunk-{selected}",
            crop_id=selected,
            crop=selected.title(),
            topic="calendar",
            content=self.rag_content,
            similarity_score=self.rag_score,
            source_ids=[self.rag_source_id or f"src-{selected}"],
            source_title="Validated crop guide",
            organization="BARI",
            source_url="https://example.invalid/source",
            source_location="section 1",
            source_year=2024,
            data_status="validated",
            validation_status="validated",
            calculator_source=False,
            metadata={},
        )
        return [result, result.model_copy()] if self.duplicate_rag else [result]

    async def rank_crops(
        self,
        *,
        intake: FarmerIntake,
        weather: WeatherObservation,
    ) -> CropRankingResponse:
        self.calls.append("ranking")
        assert intake.farm_size is not None
        assert intake.target_season is not None
        assert intake.soil_type is not None
        assert intake.budget is not None
        return await self.ranking.rank(
            CropRankingRequest(
                location=str(intake.location),
                season=intake.target_season,
                soil_type=intake.soil_type,
                water_availability=WaterAvailability.RELIABLE,
                budget_bdt=intake.budget,
                farm_size=intake.farm_size.value,
                farm_size_unit=AreaUnit(intake.farm_size.unit.value),
                weather=weather,
                top_k=7,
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
        self.calls.append("calendar")
        assert intake.farm_size is not None
        assert intake.target_season is not None
        return await self.calendar.build(
            CalendarRequest(
                crop_id=crop_id,
                season=intake.target_season,
                planting_date=planting_date,
                location=str(intake.location),
                farm_size=intake.farm_size.value,
                farm_size_unit=AreaUnit(intake.farm_size.unit.value),
                weather=weather,
            )
        )

    async def calculate_finance(
        self,
        *,
        crop_id: str,
        intake: FarmerIntake,
    ) -> FinancialProjectionResult:
        self.calls.append("finance")
        assert intake.farm_size is not None
        return await self.finance.calculate(
            FinanceRequest(
                crop_id=crop_id,
                farm_size=intake.farm_size.value,
                farm_size_unit=AreaUnit(intake.farm_size.unit.value),
                budget_bdt=intake.budget,
            )
        )


def weather_result() -> WeatherResult:
    return WeatherResult(
        latitude=25.7439,
        longitude=89.2752,
        elevation=30,
        timezone="Asia/Dhaka",
        timezone_abbreviation="+06",
        utc_offset_seconds=21600,
        current=CurrentWeather(
            time="2026-11-01T09:00",
            temperature_2m=28,
            apparent_temperature=29,
            relative_humidity_2m=70,
            precipitation=1,
            rain=1,
            weather_code=3,
            wind_speed_10m=12,
            wind_direction_10m=180,
            surface_pressure=1000,
            cloud_cover=40,
            is_day=1,
            units={"temperature_2m": "°C", "wind_speed_10m": "km/h"},
        ),
        hourly=HourlyForecast(items=[], units={}),
        daily=DailyForecast(
            items=[
                DailyForecastItem(
                    date="2026-11-01",
                    temperature_2m_max=30,
                    temperature_2m_min=20,
                    apparent_temperature_max=31,
                    apparent_temperature_min=21,
                    sunrise="06:00",
                    sunset="17:30",
                    precipitation_sum=5,
                    rain_sum=5,
                    precipitation_hours=2,
                    precipitation_probability_max=40,
                    wind_speed_10m_max=20,
                    et0_fao_evapotranspiration=3,
                    weather_code=3,
                    agricultural_advice="Light rainfall expected.",
                )
            ],
            units={
                "temperature_2m_max": "°C",
                "rain_sum": "mm",
                "wind_speed_10m_max": "km/h",
            },
        ),
        retrieved_at=datetime.now(UTC),
        is_stale=False,
        data_origin=DataOrigin.FALLBACK,
        attribution="Weather data by Open-Meteo.com (CC BY 4.0)",
        provider_meta=WeatherProviderMeta(
            provider="Open-Meteo",
            model="test-fixture",
            forecast_days=7,
            generation_time_ms=1,
        ),
    )
