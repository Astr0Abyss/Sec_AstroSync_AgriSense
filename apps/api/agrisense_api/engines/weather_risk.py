from __future__ import annotations

from decimal import Decimal

from agrisense_api.engines.schemas import (
    WeatherRisk,
    WeatherRiskCode,
    WeatherRiskRequest,
    WeatherRiskResponse,
)

HEAVY_RAIN_MM = Decimal("20")
MODERATE_RAIN_MM = Decimal("10")
HIGH_WIND_KPH = Decimal("40")
HIGH_TEMPERATURE_C = Decimal("35")


class DeterministicWeatherRiskEngine:
    """Convert inspectable weather values into stable machine-readable flags."""

    def evaluate(self, request: WeatherRiskRequest) -> WeatherRiskResponse:
        weather = request.weather
        risks: list[WeatherRisk] = []

        if weather.max_daily_rain_mm > HEAVY_RAIN_MM:
            risks.extend(
                [
                    WeatherRisk(
                        code=WeatherRiskCode.HEAVY_RAIN,
                        severity="high",
                        observed_value=weather.max_daily_rain_mm,
                        unit="mm/day",
                        message="Heavy rain may disrupt field operations.",
                    ),
                    WeatherRisk(
                        code=WeatherRiskCode.IRRIGATION_REDUCTION,
                        severity="high",
                        observed_value=weather.max_daily_rain_mm,
                        unit="mm/day",
                        message="Reduce or skip irrigation after checking field moisture.",
                    ),
                    WeatherRisk(
                        code=WeatherRiskCode.FERTILIZER_AVOIDANCE,
                        severity="high",
                        observed_value=weather.max_daily_rain_mm,
                        unit="mm/day",
                        message="Avoid fertilizer application during heavy rain.",
                    ),
                ]
            )
        elif weather.max_daily_rain_mm > MODERATE_RAIN_MM:
            risks.extend(
                [
                    WeatherRisk(
                        code=WeatherRiskCode.MODERATE_RAIN,
                        severity="medium",
                        observed_value=weather.max_daily_rain_mm,
                        unit="mm/day",
                        message="Moderate rain may affect field operations.",
                    ),
                    WeatherRisk(
                        code=WeatherRiskCode.IRRIGATION_REDUCTION,
                        severity="medium",
                        observed_value=weather.max_daily_rain_mm,
                        unit="mm/day",
                        message="Reduce irrigation after checking field moisture.",
                    ),
                ]
            )

        if weather.max_wind_kph >= HIGH_WIND_KPH:
            risks.append(
                WeatherRisk(
                    code=WeatherRiskCode.HIGH_WIND,
                    severity="high",
                    observed_value=weather.max_wind_kph,
                    unit="km/h",
                    message="High wind may affect spraying and exposed field work.",
                )
            )
        if weather.temperature_c >= HIGH_TEMPERATURE_C:
            risks.append(
                WeatherRisk(
                    code=WeatherRiskCode.HIGH_TEMPERATURE,
                    severity="high",
                    observed_value=weather.temperature_c,
                    unit="Celsius",
                    message="High temperature may increase crop and irrigation stress.",
                )
            )
        if weather.is_stale:
            risks.append(
                WeatherRisk(
                    code=WeatherRiskCode.STALE_WEATHER_DATA,
                    severity="high",
                    message="Weather data is stale and must be refreshed before field action.",
                )
            )

        risks.sort(key=lambda item: item.code.value)
        return WeatherRiskResponse(
            risks=risks,
            codes=[item.code for item in risks],
            assumptions=[
                "Rain thresholds use Open-Meteo millimetres per forecast day.",
                "Wind is evaluated in kilometres per hour and temperature in Celsius.",
            ],
        )
