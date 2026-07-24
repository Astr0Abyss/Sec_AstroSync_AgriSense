from __future__ import annotations

import os
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy.engine import make_url

from agrisense_api.core.config import Settings
from agrisense_api.db.session import DatabaseManager
from agrisense_api.engines.calendar import DeterministicSeasonCalendarEngine
from agrisense_api.engines.finance import DeterministicFinancialEngine
from agrisense_api.engines.ranking import DeterministicCropRankingEngine
from agrisense_api.engines.repository import SqlAlchemyCropDataRepository
from agrisense_api.engines.schemas import (
    AreaUnit,
    CalendarRequest,
    CropRankingRequest,
    FinanceRequest,
    WaterAvailability,
    WeatherObservation,
)


@pytest.mark.integration
async def test_neon_development_repository_supports_all_deterministic_engines() -> None:
    raw_url = os.getenv("DATABASE_URL")
    if not raw_url:
        pytest.skip("DATABASE_URL is not configured")
    if not (make_url(raw_url).host or "").lower().endswith(".neon.tech"):
        pytest.skip("DATABASE_URL is not an approved Neon target")

    database = DatabaseManager(Settings(app_env="development"))
    assert database.session_factory is not None
    weather = WeatherObservation(
        observed_at=datetime(2026, 11, 15, tzinfo=UTC),
        temperature_c=Decimal("24"),
        forecast_precipitation_mm=Decimal("8"),
        max_daily_rain_mm=Decimal("4"),
        max_wind_kph=Decimal("12"),
    )
    try:
        async with database.session() as session:
            repository = SqlAlchemyCropDataRepository(session)
            crops = await repository.list_active_crops()
            ranking = await DeterministicCropRankingEngine(repository).rank(
                CropRankingRequest(
                    location="Mithapukur, Rangpur",
                    season="Rabi",
                    soil_type="loam",
                    water_availability=WaterAvailability.RELIABLE,
                    budget_bdt=Decimal("200000"),
                    farm_size=Decimal("1"),
                    farm_size_unit=AreaUnit.ACRE,
                    weather=weather,
                    top_k=3,
                )
            )
            finance = await DeterministicFinancialEngine(repository).calculate(
                FinanceRequest(
                    crop_id="wheat",
                    farm_size=Decimal("1"),
                    farm_size_unit=AreaUnit.ACRE,
                )
            )
            calendar = await DeterministicSeasonCalendarEngine(repository).build(
                CalendarRequest(
                    crop_id="wheat",
                    season="Rabi",
                    planting_date=date(2026, 11, 15),
                    location="Mithapukur, Rangpur",
                    farm_size=Decimal("1"),
                    farm_size_unit=AreaUnit.ACRE,
                    weather=weather,
                )
            )
    finally:
        await database.dispose()

    assert len(crops) == 7
    assert len(ranking.ranked_crops) == 3
    assert finance.total_cost_bdt > 0
    assert finance.source_ids
    assert calendar.harvest_date > calendar.planting_date
    assert len(calendar.activities) >= 5
