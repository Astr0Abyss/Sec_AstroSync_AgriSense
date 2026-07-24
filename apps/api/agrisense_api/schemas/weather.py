"""Typed Open-Meteo values with units and source attribution."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from agrisense_api.schemas.common import APIModel, DataOrigin


class WeatherRequest(APIModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    forecast_days: int = Field(default=7, ge=1, le=16)


class CurrentWeather(APIModel):
    time: str
    temperature_2m: float | None = None
    apparent_temperature: float | None = None
    relative_humidity_2m: float | None = None
    precipitation: float | None = None
    rain: float | None = None
    weather_code: int | None = None
    wind_speed_10m: float | None = None
    wind_direction_10m: float | None = None
    surface_pressure: float | None = None
    cloud_cover: float | None = None
    is_day: int | None = None
    units: dict[str, str] = Field(default_factory=dict)


class HourlyForecastItem(APIModel):
    time: str
    temperature_2m: float | None = None
    relative_humidity_2m: float | None = None
    precipitation_probability: float | None = None
    precipitation: float | None = None
    rain: float | None = None
    weather_code: int | None = None
    wind_speed_10m: float | None = None
    et0_fao_evapotranspiration: float | None = None


class HourlyForecast(APIModel):
    items: list[HourlyForecastItem] = Field(default_factory=list)
    units: dict[str, str] = Field(default_factory=dict)


class DailyForecastItem(APIModel):
    date: str
    temperature_2m_max: float | None = None
    temperature_2m_min: float | None = None
    apparent_temperature_max: float | None = None
    apparent_temperature_min: float | None = None
    sunrise: str | None = None
    sunset: str | None = None
    precipitation_sum: float | None = None
    rain_sum: float | None = None
    precipitation_hours: float | None = None
    precipitation_probability_max: float | None = None
    wind_speed_10m_max: float | None = None
    et0_fao_evapotranspiration: float | None = None
    weather_code: int | None = None
    agricultural_advice: str | None = None


class DailyForecast(APIModel):
    items: list[DailyForecastItem] = Field(default_factory=list)
    units: dict[str, str] = Field(default_factory=dict)


class WeatherProviderMeta(APIModel):
    provider: str
    model: str | None = None
    forecast_days: int
    generation_time_ms: float | None = None


class WeatherResult(APIModel):
    latitude: float
    longitude: float
    elevation: float | None = None
    timezone: str
    timezone_abbreviation: str | None = None
    utc_offset_seconds: int | None = None
    current: CurrentWeather
    hourly: HourlyForecast
    daily: DailyForecast
    retrieved_at: datetime
    is_stale: bool
    data_origin: DataOrigin = DataOrigin.LIVE
    attribution: str
    provider_meta: WeatherProviderMeta
