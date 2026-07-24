"""Thin route for current, hourly, and daily Open-Meteo forecasts."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request, status

from agrisense_api.core.config import Settings
from agrisense_api.core.errors import APIError
from agrisense_api.providers.open_meteo import OpenMeteoError
from agrisense_api.schemas.weather import WeatherRequest, WeatherResult
from agrisense_api.services.weather import get_weather

router = APIRouter(prefix="/weather", tags=["weather"])


@router.get(
    "",
    response_model=WeatherResult,
    summary="Get weather for confirmed farm coordinates",
)
async def weather_forecast(
    request: Request,
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    forecast_days: int = Query(default=7, ge=1, le=16),
) -> WeatherResult:
    settings: Settings = request.app.state.settings
    try:
        tool_input = WeatherRequest(
            latitude=latitude,
            longitude=longitude,
            forecast_days=forecast_days,
        )
        return await get_weather(
            tool_input=tool_input,
            settings=settings,
        )
    except ValueError as exc:
        raise APIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message=str(exc),
            retryable=False,
        ) from exc
    except OpenMeteoError as exc:
        raise APIError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="WEATHER_SERVICE_UNAVAILABLE",
            message="Weather data is temporarily unavailable. Please try again.",
            retryable=exc.retryable,
        ) from exc
