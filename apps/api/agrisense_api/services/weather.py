"""Weather business logic and deterministic daily rain advice."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from agrisense_api.core.config import Settings
from agrisense_api.providers.open_meteo import OpenMeteoClient
from agrisense_api.schemas.common import DataOrigin
from agrisense_api.schemas.weather import (
    CurrentWeather,
    DailyForecast,
    DailyForecastItem,
    HourlyForecast,
    HourlyForecastItem,
    WeatherProviderMeta,
    WeatherRequest,
    WeatherResult,
)

logger = logging.getLogger(__name__)

_ATTRIBUTION = "Weather data by Open-Meteo.com (CC BY 4.0)"
_MIN_FORECAST_DAYS = 1
_MAX_FORECAST_DAYS = 16


def rain_advice(rain_sum: float) -> str:
    """Map millimetres of daily rain to the required deterministic advice."""
    if rain_sum > 20:
        return "Heavy rainfall expected. Avoid fertilizer application."
    if rain_sum > 10:
        return "Moderate rainfall expected. Reduce irrigation."
    if rain_sum > 1:
        return "Light rainfall expected."
    return "No significant rain. Irrigation may be required."


def compute_is_stale(retrieved_at: datetime, stale_hours: int) -> bool:
    """Return whether a retrieved forecast is older than its allowed age."""
    if retrieved_at.tzinfo is None:
        retrieved_at = retrieved_at.replace(tzinfo=UTC)
    return datetime.now(UTC) > retrieved_at.astimezone(UTC) + timedelta(hours=stale_hours)


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _list(value: object) -> list[Any]:
    return value if isinstance(value, list) else []


def _at(values: list[Any], index: int) -> object:
    return values[index] if index < len(values) else None


def _optional_float(value: object) -> float | None:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _optional_int(value: object) -> int | None:
    number = _optional_float(value)
    return int(number) if number is not None else None


def _optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _units(value: object) -> dict[str, str]:
    mapping = _mapping(value)
    return {str(key): str(unit) for key, unit in mapping.items()}


def _parse_current(data: dict[str, Any]) -> CurrentWeather:
    current = _mapping(data.get("current"))
    return CurrentWeather(
        time=str(current.get("time") or ""),
        temperature_2m=_optional_float(current.get("temperature_2m")),
        apparent_temperature=_optional_float(current.get("apparent_temperature")),
        relative_humidity_2m=_optional_float(current.get("relative_humidity_2m")),
        precipitation=_optional_float(current.get("precipitation")),
        rain=_optional_float(current.get("rain")),
        weather_code=_optional_int(current.get("weather_code")),
        wind_speed_10m=_optional_float(current.get("wind_speed_10m")),
        wind_direction_10m=_optional_float(current.get("wind_direction_10m")),
        surface_pressure=_optional_float(current.get("surface_pressure")),
        cloud_cover=_optional_float(current.get("cloud_cover")),
        is_day=_optional_int(current.get("is_day")),
        units=_units(data.get("current_units")),
    )


def _parse_hourly(data: dict[str, Any]) -> HourlyForecast:
    hourly = _mapping(data.get("hourly"))
    times = _list(hourly.get("time"))
    columns = {
        key: _list(hourly.get(key))
        for key in (
            "temperature_2m",
            "relative_humidity_2m",
            "precipitation_probability",
            "precipitation",
            "rain",
            "weather_code",
            "wind_speed_10m",
            "et0_fao_evapotranspiration",
        )
    }
    items = [
        HourlyForecastItem(
            time=str(value),
            temperature_2m=_optional_float(_at(columns["temperature_2m"], index)),
            relative_humidity_2m=_optional_float(_at(columns["relative_humidity_2m"], index)),
            precipitation_probability=_optional_float(
                _at(columns["precipitation_probability"], index)
            ),
            precipitation=_optional_float(_at(columns["precipitation"], index)),
            rain=_optional_float(_at(columns["rain"], index)),
            weather_code=_optional_int(_at(columns["weather_code"], index)),
            wind_speed_10m=_optional_float(_at(columns["wind_speed_10m"], index)),
            et0_fao_evapotranspiration=_optional_float(
                _at(columns["et0_fao_evapotranspiration"], index)
            ),
        )
        for index, value in enumerate(times)
    ]
    return HourlyForecast(items=items, units=_units(data.get("hourly_units")))


def _parse_daily(data: dict[str, Any]) -> DailyForecast:
    daily = _mapping(data.get("daily"))
    dates = _list(daily.get("time"))
    column_names = (
        "temperature_2m_max",
        "temperature_2m_min",
        "apparent_temperature_max",
        "apparent_temperature_min",
        "sunrise",
        "sunset",
        "precipitation_sum",
        "rain_sum",
        "precipitation_hours",
        "precipitation_probability_max",
        "wind_speed_10m_max",
        "et0_fao_evapotranspiration",
        "weather_code",
    )
    columns = {key: _list(daily.get(key)) for key in column_names}
    items: list[DailyForecastItem] = []

    for index, value in enumerate(dates):
        rain_sum = _optional_float(_at(columns["rain_sum"], index))
        items.append(
            DailyForecastItem(
                date=str(value),
                temperature_2m_max=_optional_float(_at(columns["temperature_2m_max"], index)),
                temperature_2m_min=_optional_float(_at(columns["temperature_2m_min"], index)),
                apparent_temperature_max=_optional_float(
                    _at(columns["apparent_temperature_max"], index)
                ),
                apparent_temperature_min=_optional_float(
                    _at(columns["apparent_temperature_min"], index)
                ),
                sunrise=_optional_text(_at(columns["sunrise"], index)),
                sunset=_optional_text(_at(columns["sunset"], index)),
                precipitation_sum=_optional_float(_at(columns["precipitation_sum"], index)),
                rain_sum=rain_sum,
                precipitation_hours=_optional_float(_at(columns["precipitation_hours"], index)),
                precipitation_probability_max=_optional_float(
                    _at(columns["precipitation_probability_max"], index)
                ),
                wind_speed_10m_max=_optional_float(_at(columns["wind_speed_10m_max"], index)),
                et0_fao_evapotranspiration=_optional_float(
                    _at(columns["et0_fao_evapotranspiration"], index)
                ),
                weather_code=_optional_int(_at(columns["weather_code"], index)),
                agricultural_advice=rain_advice(rain_sum) if rain_sum is not None else None,
            )
        )
    return DailyForecast(items=items, units=_units(data.get("daily_units")))


async def get_weather(
    *,
    tool_input: WeatherRequest,
    settings: Settings,
) -> WeatherResult:
    """Fetch and type a current/hourly/daily forecast for confirmed coordinates."""
    latitude = tool_input.latitude
    longitude = tool_input.longitude
    forecast_days = tool_input.forecast_days
    if not (-90 <= latitude <= 90):
        raise ValueError("Latitude must be between -90 and 90.")
    if not (-180 <= longitude <= 180):
        raise ValueError("Longitude must be between -180 and 180.")
    if not (_MIN_FORECAST_DAYS <= forecast_days <= _MAX_FORECAST_DAYS):
        raise ValueError("forecast_days must be between 1 and 16.")

    async with OpenMeteoClient(
        base_url=settings.open_meteo_base_url,
        connect_timeout=settings.http_connect_timeout_seconds,
        read_timeout=settings.http_read_timeout_seconds,
        max_attempts=settings.provider_max_attempts,
        retry_backoff_seconds=settings.provider_retry_backoff_seconds,
    ) as client:
        raw = await client.get_forecast(
            latitude=latitude,
            longitude=longitude,
            forecast_days=forecast_days,
        )

    current = _parse_current(raw)
    hourly = _parse_hourly(raw)
    daily = _parse_daily(raw)
    retrieved_at = datetime.now(UTC)
    logger.info(
        "weather_fetch_completed",
        extra={
            "forecast_days": forecast_days,
            "hourly_items": len(hourly.items),
            "daily_items": len(daily.items),
        },
    )
    response_latitude = _optional_float(raw.get("latitude"))
    response_longitude = _optional_float(raw.get("longitude"))
    return WeatherResult(
        latitude=response_latitude if response_latitude is not None else latitude,
        longitude=response_longitude if response_longitude is not None else longitude,
        elevation=_optional_float(raw.get("elevation")),
        timezone="Asia/Dhaka",
        timezone_abbreviation=_optional_text(raw.get("timezone_abbreviation")),
        utc_offset_seconds=_optional_int(raw.get("utc_offset_seconds")),
        current=current,
        hourly=hourly,
        daily=daily,
        retrieved_at=retrieved_at,
        is_stale=compute_is_stale(retrieved_at, settings.weather_stale_hours),
        data_origin=DataOrigin.LIVE,
        attribution=_ATTRIBUTION,
        provider_meta=WeatherProviderMeta(
            provider="Open-Meteo",
            model=_optional_text(raw.get("model")),
            forecast_days=forecast_days,
            generation_time_ms=_optional_float(raw.get("generationtime_ms")),
        ),
    )
