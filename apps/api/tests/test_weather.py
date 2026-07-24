"""Mocked contract tests for GET /api/v1/weather."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx
from httpx import ASGITransport, AsyncClient, Response

from agrisense_api.core.config import Settings
from agrisense_api.main import create_app
from agrisense_api.services.weather import compute_is_stale, rain_advice

_OPEN_METEO_BASE = "https://open-meteo.test"
_FORECAST_URL = f"{_OPEN_METEO_BASE}/v1/forecast"
_WEATHER_RESPONSE: dict[str, object] = {
    "latitude": 24.75,
    "longitude": 90.42,
    "elevation": 18.0,
    "generationtime_ms": 0.25,
    "utc_offset_seconds": 21600,
    "timezone": "Asia/Dhaka",
    "timezone_abbreviation": "GMT+6",
    "model": "best_match",
    "current_units": {
        "time": "iso8601",
        "temperature_2m": "°C",
        "relative_humidity_2m": "%",
        "precipitation": "mm",
        "rain": "mm",
        "wind_speed_10m": "km/h",
    },
    "current": {
        "time": "2026-07-24T12:00",
        "temperature_2m": 31.2,
        "apparent_temperature": 37.1,
        "relative_humidity_2m": 79,
        "precipitation": 0.2,
        "rain": 0.2,
        "weather_code": 61,
        "wind_speed_10m": 12.5,
        "wind_direction_10m": 175,
        "surface_pressure": 1002.0,
        "cloud_cover": 82,
        "is_day": 1,
    },
    "hourly_units": {
        "time": "iso8601",
        "temperature_2m": "°C",
        "precipitation_probability": "%",
        "rain": "mm",
    },
    "hourly": {
        "time": ["2026-07-24T12:00", "2026-07-24T13:00"],
        "temperature_2m": [31.2, 31.5],
        "relative_humidity_2m": [79, 78],
        "precipitation_probability": [70, 75],
        "precipitation": [0.2, 0.4],
        "rain": [0.2, 0.4],
        "weather_code": [61, 61],
        "wind_speed_10m": [12.5, 13.0],
        "et0_fao_evapotranspiration": [0.3, 0.32],
    },
    "daily_units": {
        "time": "iso8601",
        "temperature_2m_max": "°C",
        "temperature_2m_min": "°C",
        "rain_sum": "mm",
    },
    "daily": {
        "time": [
            "2026-07-24",
            "2026-07-25",
            "2026-07-26",
            "2026-07-27",
            "2026-07-28",
        ],
        "temperature_2m_max": [33.0, 32.0, 34.0, 35.0, 35.0],
        "temperature_2m_min": [26.0, 26.0, 27.0, 27.0, 27.0],
        "apparent_temperature_max": [39.0, 38.0, 40.0, 41.0, 41.0],
        "apparent_temperature_min": [30.0, 30.0, 31.0, 31.0, 31.0],
        "sunrise": ["05:25", "05:25", "05:26", "05:26", "05:27"],
        "sunset": ["18:48", "18:48", "18:47", "18:47", "18:46"],
        "precipitation_sum": [21.1, 20.0, 10.0, 1.0, None],
        "rain_sum": [21.1, 20.0, 10.0, 1.0, None],
        "precipitation_hours": [8, 6, 4, 1, 0],
        "precipitation_probability_max": [95, 90, 70, 30, 10],
        "wind_speed_10m_max": [24.0, 22.0, 20.0, 18.0, 16.0],
        "et0_fao_evapotranspiration": [3.0, 3.1, 3.5, 4.0, 4.2],
        "weather_code": [65, 63, 61, 51, 1],
    },
}


@asynccontextmanager
async def _client(*, max_attempts: int = 1) -> AsyncIterator[AsyncClient]:
    app = create_app(
        Settings(
            app_env="test",
            database_url=None,
            database_url_direct=None,
            open_meteo_base_url=_OPEN_METEO_BASE,
            provider_max_attempts=max_attempts,
            provider_retry_backoff_seconds=0,
            nominatim_min_interval_seconds=0,
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client


@respx.mock
async def test_weather_returns_current_hourly_daily_and_metadata() -> None:
    route = respx.get(_FORECAST_URL).mock(return_value=Response(200, json=_WEATHER_RESPONSE))
    async with _client() as client:
        response = await client.get(
            "/api/v1/weather",
            params={"latitude": 24.7471, "longitude": 90.4203, "forecast_days": 5},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "Asia/Dhaka"
    assert body["latitude"] == pytest.approx(24.75)
    assert body["longitude"] == pytest.approx(90.42)
    assert body["current"]["temperature_2m"] == pytest.approx(31.2)
    assert len(body["hourly"]["items"]) == 2
    assert len(body["daily"]["items"]) == 5
    assert body["is_stale"] is False
    assert datetime.fromisoformat(body["retrieved_at"]).tzinfo is not None
    assert "Open-Meteo" in body["attribution"]
    assert body["provider_meta"] == {
        "provider": "Open-Meteo",
        "model": "best_match",
        "forecast_days": 5,
        "generation_time_ms": 0.25,
    }
    assert "source_url" not in body["provider_meta"]

    params = route.calls[0].request.url.params
    assert params["timezone"] == "Asia/Dhaka"
    assert params["forecast_days"] == "5"
    assert "temperature_2m" in params["current"]
    assert "precipitation_probability" in params["hourly"]
    assert "rain_sum" in params["daily"]


@respx.mock
async def test_weather_default_forecast_days_is_seven() -> None:
    route = respx.get(_FORECAST_URL).mock(return_value=Response(200, json=_WEATHER_RESPONSE))
    async with _client() as client:
        response = await client.get(
            "/api/v1/weather",
            params={"latitude": 24.7471, "longitude": 90.4203},
        )

    assert response.status_code == 200
    assert response.json()["provider_meta"]["forecast_days"] == 7
    assert route.calls[0].request.url.params["forecast_days"] == "7"


@respx.mock
async def test_weather_daily_advice_matches_all_rain_thresholds() -> None:
    respx.get(_FORECAST_URL).mock(return_value=Response(200, json=_WEATHER_RESPONSE))
    async with _client() as client:
        response = await client.get(
            "/api/v1/weather",
            params={"latitude": 24.7471, "longitude": 90.4203},
        )

    items = response.json()["daily"]["items"]
    assert [item["agricultural_advice"] for item in items] == [
        "Heavy rainfall expected. Avoid fertilizer application.",
        "Moderate rainfall expected. Reduce irrigation.",
        "Light rainfall expected.",
        "No significant rain. Irrigation may be required.",
        None,
    ]
    assert all(item["agricultural_advice"] is not None for item in items[:4])


@pytest.mark.parametrize(
    ("rain_sum", "expected"),
    [
        (20.01, "Heavy rainfall expected. Avoid fertilizer application."),
        (20.0, "Moderate rainfall expected. Reduce irrigation."),
        (10.01, "Moderate rainfall expected. Reduce irrigation."),
        (10.0, "Light rainfall expected."),
        (1.01, "Light rainfall expected."),
        (1.0, "No significant rain. Irrigation may be required."),
        (0.0, "No significant rain. Irrigation may be required."),
    ],
)
def test_rain_advice_boundaries(rain_sum: float, expected: str) -> None:
    assert rain_advice(rain_sum) == expected


def test_compute_is_stale() -> None:
    assert compute_is_stale(datetime.now(UTC) - timedelta(hours=1), 3) is False
    assert compute_is_stale(datetime.now(UTC) - timedelta(hours=4), 3) is True


@pytest.mark.parametrize(
    "params",
    [
        {"longitude": 90.4},
        {"latitude": 24.7},
        {"latitude": 91, "longitude": 90.4},
        {"latitude": 24.7, "longitude": 181},
        {"latitude": 24.7, "longitude": 90.4, "forecast_days": 0},
        {"latitude": 24.7, "longitude": 90.4, "forecast_days": 17},
        {"latitude": "not-a-number", "longitude": 90.4},
    ],
)
async def test_weather_invalid_inputs_return_safe_422(
    params: dict[str, float | int | str],
) -> None:
    async with _client() as client:
        response = await client.get("/api/v1/weather", params=params)

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["retryable"] is False
    assert body["request_id"] == response.headers["x-request-id"]
    assert "open-meteo.test" not in response.text


@respx.mock
async def test_weather_retries_transient_provider_failure() -> None:
    route = respx.get(_FORECAST_URL).mock(
        side_effect=[
            Response(503, text="upstream private diagnostic"),
            Response(200, json=_WEATHER_RESPONSE),
        ]
    )
    async with _client(max_attempts=2) as client:
        response = await client.get(
            "/api/v1/weather",
            params={"latitude": 24.7, "longitude": 90.4},
        )

    assert response.status_code == 200
    assert len(route.calls) == 2


@respx.mock
async def test_weather_provider_status_failure_is_sanitized_503() -> None:
    respx.get(_FORECAST_URL).mock(return_value=Response(400, text="upstream private diagnostic"))
    async with _client() as client:
        response = await client.get(
            "/api/v1/weather",
            params={"latitude": 24.7, "longitude": 90.4},
        )

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "WEATHER_SERVICE_UNAVAILABLE"
    assert body["error"]["retryable"] is False
    assert "upstream private diagnostic" not in response.text
    assert _OPEN_METEO_BASE not in response.text
    assert body["request_id"] == response.headers["x-request-id"]


@respx.mock
async def test_weather_network_failure_is_sanitized_retryable_503() -> None:
    respx.get(_FORECAST_URL).mock(
        side_effect=httpx.ConnectError("http://internal-weather-host refused")
    )
    async with _client() as client:
        response = await client.get(
            "/api/v1/weather",
            params={"latitude": 24.7, "longitude": 90.4},
        )

    assert response.status_code == 503
    assert response.json()["error"]["retryable"] is True
    assert "internal-weather-host" not in response.text


@respx.mock
async def test_weather_unreadable_response_is_sanitized_503() -> None:
    respx.get(_FORECAST_URL).mock(
        return_value=Response(
            200,
            content=b"not-json and no internal details",
            headers={"content-type": "application/json"},
        )
    )
    async with _client() as client:
        response = await client.get(
            "/api/v1/weather",
            params={"latitude": 24.7, "longitude": 90.4},
        )

    assert response.status_code == 503
    assert "not-json" not in response.text


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("AGRISENSE_RUN_LIVE_TESTS") != "1",
    reason="set AGRISENSE_RUN_LIVE_TESTS=1 for external-provider smoke tests",
)
async def test_location_then_weather_live_smoke() -> None:
    app = create_app(
        Settings(
            app_env="test",
            database_url=None,
            database_url_direct=None,
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
        timeout=30,
    ) as client:
        location = await client.get(
            "/api/v1/location/search",
            params={"district": "Mymensingh", "upazila": "Mymensingh Sadar"},
        )
        assert location.status_code == 200
        candidate = location.json()["candidates"][0]
        weather = await client.get(
            "/api/v1/weather",
            params={
                "latitude": candidate["latitude"],
                "longitude": candidate["longitude"],
                "forecast_days": 3,
            },
        )
        assert weather.status_code == 200
        assert weather.json()["timezone"] == "Asia/Dhaka"
