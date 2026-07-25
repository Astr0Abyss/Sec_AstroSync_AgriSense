from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from agrisense_api.engines.calendar import DeterministicSeasonCalendarEngine
from agrisense_api.engines.repository import InMemoryCropDataRepository
from agrisense_api.engines.schemas import (
    AreaUnit,
    CalendarActivityType,
    CalendarRequest,
    WeatherObservation,
    WeatherRiskCode,
)
from tests.support.crop_engines import crop_bundle


@pytest.mark.asyncio
async def test_generates_dated_full_season_calendar() -> None:
    repository = InMemoryCropDataRepository([crop_bundle("wheat", crop="Wheat")])
    engine = DeterministicSeasonCalendarEngine(repository)
    result = await engine.build(
        CalendarRequest(
            crop_id="wheat",
            season="Rabi",
            planting_date=date(2026, 11, 15),
            location="Mithapukur, Rangpur",
            farm_size=Decimal("2"),
            farm_size_unit=AreaUnit.ACRE,
            weather=WeatherObservation(
                observed_at=datetime(2026, 11, 15, tzinfo=UTC),
                temperature_c=Decimal("25"),
                forecast_precipitation_mm=Decimal("30"),
                max_daily_rain_mm=Decimal("25"),
                max_wind_kph=Decimal("12"),
            ),
        )
    )

    activity_types = {activity.activity_type for activity in result.activities}
    assert activity_types == {
        CalendarActivityType.PREPARATION,
        CalendarActivityType.PLANTING,
        CalendarActivityType.FERTILIZER,
        CalendarActivityType.IRRIGATION,
        CalendarActivityType.HARVEST,
    }
    assert result.activities[0].scheduled_date == date(2026, 11, 1)
    assert result.harvest_date == date(2027, 3, 5)
    fertilizer = next(
        item for item in result.activities if item.activity_type == CalendarActivityType.FERTILIZER
    )
    assert fertilizer.quantity == Decimal("100.0000")
    assert fertilizer.unit == "kg"
    assert fertilizer.weather_affected is True
    assert WeatherRiskCode.FERTILIZER_AVOIDANCE in fertilizer.weather_risk_codes
    assert all(activity.source_ids for activity in result.activities)


@pytest.mark.asyncio
async def test_missing_planting_date_uses_deterministic_sourced_window_anchor() -> None:
    engine = DeterministicSeasonCalendarEngine(
        InMemoryCropDataRepository([crop_bundle("wheat", crop="Wheat")])
    )

    result = await engine.build(
        CalendarRequest(
            crop_id="wheat",
            season="Rabi",
            planting_date=None,
            location="Mithapukur, Rangpur",
            farm_size=Decimal("2"),
            farm_size_unit=AreaUnit.ACRE,
            weather=WeatherObservation(
                observed_at=datetime(2026, 11, 15, tzinfo=UTC),
                temperature_c=Decimal("25"),
                forecast_precipitation_mm=Decimal("5"),
                max_daily_rain_mm=Decimal("2"),
                max_wind_kph=Decimal("8"),
            ),
        )
    )

    assert result.planning_basis == "next_structured_window"
    assert result.planting_date == date(2026, 11, 15)
    assert result.harvest_date == date(2027, 3, 5)
    assert result.planting_window_start
    assert result.planting_window_end
    assert all(activity.scheduled_date is not None for activity in result.activities)
    assert all(activity.timing_window for activity in result.activities)
