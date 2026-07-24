"""Bounded async Open-Meteo forecast client."""

from __future__ import annotations

import asyncio
import logging
from types import TracebackType
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
_CURRENT_VARIABLES = (
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "precipitation",
    "rain",
    "weather_code",
    "wind_speed_10m",
    "wind_direction_10m",
    "surface_pressure",
    "cloud_cover",
    "is_day",
)
_HOURLY_VARIABLES = (
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation_probability",
    "precipitation",
    "rain",
    "weather_code",
    "wind_speed_10m",
    "et0_fao_evapotranspiration",
)
_DAILY_VARIABLES = (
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


class OpenMeteoError(Exception):
    """Sanitized Open-Meteo provider failure."""

    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


class OpenMeteoClient:
    """Fetch current, hourly, and daily forecasts with bounded retries."""

    def __init__(
        self,
        *,
        base_url: str,
        connect_timeout: float,
        read_timeout: float,
        max_attempts: int,
        retry_backoff_seconds: float,
    ) -> None:
        timeout = httpx.Timeout(
            connect=connect_timeout,
            read=read_timeout,
            write=5.0,
            pool=5.0,
        )
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers={"Accept": "application/json", "User-Agent": "AgriSense-AI/0.1"},
            timeout=timeout,
            follow_redirects=False,
        )
        self._max_attempts = max_attempts
        self._retry_backoff_seconds = retry_backoff_seconds

    async def __aenter__(self) -> OpenMeteoClient:
        await self._client.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self._client.__aexit__(exc_type, exc_value, traceback)

    async def get_forecast(
        self,
        *,
        latitude: float,
        longitude: float,
        forecast_days: int,
    ) -> dict[str, Any]:
        params: dict[str, str | int | float] = {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": "Asia/Dhaka",
            "forecast_days": forecast_days,
            "current": ",".join(_CURRENT_VARIABLES),
            "hourly": ",".join(_HOURLY_VARIABLES),
            "daily": ",".join(_DAILY_VARIABLES),
        }
        last_error: OpenMeteoError | None = None

        for attempt in range(1, self._max_attempts + 1):
            try:
                response = await self._client.get("/v1/forecast", params=params)
            except httpx.TimeoutException as exc:
                logger.warning("open_meteo_timeout")
                last_error = OpenMeteoError(
                    "The weather provider did not respond in time.",
                    retryable=True,
                )
                last_error.__cause__ = exc
            except httpx.RequestError as exc:
                logger.warning("open_meteo_request_error")
                last_error = OpenMeteoError(
                    "The weather provider could not be reached.",
                    retryable=True,
                )
                last_error.__cause__ = exc
            else:
                if response.status_code in _RETRYABLE_STATUS_CODES:
                    logger.warning(
                        "open_meteo_temporary_failure",
                        extra={"status_code": response.status_code},
                    )
                    last_error = OpenMeteoError(
                        "The weather provider returned a temporary failure.",
                        retryable=True,
                    )
                elif not response.is_success:
                    logger.warning(
                        "open_meteo_unexpected_status",
                        extra={"status_code": response.status_code},
                    )
                    raise OpenMeteoError(
                        "The weather provider rejected the request.",
                        retryable=False,
                    )
                else:
                    return self._decode_response(response)

            if attempt < self._max_attempts and self._retry_backoff_seconds:
                await asyncio.sleep(self._retry_backoff_seconds * attempt)

        if last_error is None:
            raise OpenMeteoError(
                "The weather provider failed.",
                retryable=False,
            )
        raise last_error

    @staticmethod
    def _decode_response(response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError as exc:
            logger.warning("open_meteo_unreadable_response")
            raise OpenMeteoError(
                "The weather provider returned an unreadable response.",
                retryable=False,
            ) from exc

        if not isinstance(data, dict) or data.get("error") is True:
            logger.warning("open_meteo_unexpected_response_shape")
            raise OpenMeteoError(
                "The weather provider returned an unexpected response.",
                retryable=False,
            )
        return data
