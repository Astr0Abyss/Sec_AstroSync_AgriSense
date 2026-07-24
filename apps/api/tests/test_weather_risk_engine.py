from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from agrisense_api.engines.schemas import (
    WeatherObservation,
    WeatherRiskCode,
    WeatherRiskRequest,
)
from agrisense_api.engines.weather_risk import DeterministicWeatherRiskEngine


def test_returns_all_required_machine_readable_weather_risks() -> None:
    result = DeterministicWeatherRiskEngine().evaluate(
        WeatherRiskRequest(
            weather=WeatherObservation(
                observed_at=datetime(2026, 7, 24, tzinfo=UTC),
                temperature_c=Decimal("36"),
                forecast_precipitation_mm=Decimal("45"),
                max_daily_rain_mm=Decimal("25"),
                max_wind_kph=Decimal("45"),
                is_stale=True,
            )
        )
    )

    assert set(result.codes) == {
        WeatherRiskCode.HEAVY_RAIN,
        WeatherRiskCode.IRRIGATION_REDUCTION,
        WeatherRiskCode.FERTILIZER_AVOIDANCE,
        WeatherRiskCode.HIGH_WIND,
        WeatherRiskCode.HIGH_TEMPERATURE,
        WeatherRiskCode.STALE_WEATHER_DATA,
    }


def test_moderate_rain_has_separate_code_and_no_heavy_flag() -> None:
    result = DeterministicWeatherRiskEngine().evaluate(
        WeatherRiskRequest(
            weather=WeatherObservation(
                observed_at=datetime(2026, 7, 24, tzinfo=UTC),
                temperature_c=Decimal("30"),
                forecast_precipitation_mm=Decimal("12"),
                max_daily_rain_mm=Decimal("12"),
                max_wind_kph=Decimal("10"),
            )
        )
    )

    assert result.codes == [
        WeatherRiskCode.IRRIGATION_REDUCTION,
        WeatherRiskCode.MODERATE_RAIN,
    ]
