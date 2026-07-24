"""Mocked contract tests for GET /api/v1/location/search."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest
import respx
from httpx import ASGITransport, AsyncClient, Response

from agrisense_api.core.config import Settings
from agrisense_api.main import create_app

_NOMINATIM_BASE = "https://nominatim.test"
_SEARCH_URL = f"{_NOMINATIM_BASE}/search"
_CANDIDATES = [
    {
        "place_id": 100,
        "lat": "24.7471",
        "lon": "90.4203",
        "display_name": "Mymensingh Sadar, Mymensingh District, Bangladesh",
        "type": "administrative",
        "importance": 0.61,
        "address": {"country": "Bangladesh", "country_code": "bd"},
    },
    {
        "place_id": 101,
        "lat": "23.7",
        "lon": "90.4",
        "display_name": "Wrong-country result",
        "type": "city",
        "importance": 0.1,
        "address": {"country": "Elsewhere", "country_code": "xx"},
    },
]


@asynccontextmanager
async def _client(
    *,
    cache_ttl_seconds: int = 0,
    max_attempts: int = 1,
) -> AsyncIterator[AsyncClient]:
    app = create_app(
        Settings(
            app_env="test",
            database_url=None,
            database_url_direct=None,
            nominatim_base_url=_NOMINATIM_BASE,
            nominatim_user_agent=(
                "AgriSense-Tests/0.1 (+https://github.com/Astr0Abyss/Sec_AstroSync_AgriSense)"
            ),
            nominatim_min_interval_seconds=0,
            nominatim_cache_ttl_seconds=cache_ttl_seconds,
            provider_max_attempts=max_attempts,
            provider_retry_backoff_seconds=0,
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client


@respx.mock
async def test_location_search_builds_bangladesh_query_and_returns_candidates() -> None:
    route = respx.get(_SEARCH_URL).mock(return_value=Response(200, json=_CANDIDATES))
    async with _client() as client:
        response = await client.get(
            "/api/v1/location/search",
            params={"district": "Mymensingh", "upazila": "Mymensingh Sadar"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "Mymensingh Sadar, Mymensingh, Bangladesh"
    assert body["cached"] is False
    assert body["provider_meta"] == {
        "provider": "Nominatim / OpenStreetMap",
        "country_code": "bd",
        "result_limit": 5,
    }
    assert "OpenStreetMap" in body["attribution"]
    assert len(body["candidates"]) == 1
    assert body["candidates"][0]["latitude"] == pytest.approx(24.7471)
    assert body["candidates"][0]["longitude"] == pytest.approx(90.4203)
    assert route.called

    request = route.calls[0].request
    assert request.url.params["q"] == "Mymensingh Sadar, Mymensingh, Bangladesh"
    assert request.url.params["countrycodes"] == "bd"
    assert request.url.params["format"] == "jsonv2"
    assert request.url.params["addressdetails"] == "1"
    assert request.url.params["limit"] == "5"


@respx.mock
async def test_location_search_uses_configured_identifying_user_agent() -> None:
    route = respx.get(_SEARCH_URL).mock(return_value=Response(200, json=[]))
    async with _client() as client:
        response = await client.get(
            "/api/v1/location/search",
            params={"district": "Rangpur", "upazila": "Mithapukur"},
        )

    assert response.status_code == 200
    user_agent = route.calls[0].request.headers["user-agent"]
    assert user_agent.startswith("AgriSense-Tests/0.1")
    assert "github.com/Astr0Abyss" in user_agent


@respx.mock
async def test_location_search_normalizes_whitespace() -> None:
    route = respx.get(_SEARCH_URL).mock(return_value=Response(200, json=[]))
    async with _client() as client:
        response = await client.get(
            "/api/v1/location/search",
            params={"district": "  Cox's   Bazar ", "upazila": "  Teknaf  "},
        )

    assert response.status_code == 200
    assert response.json()["query"] == "Teknaf, Cox's Bazar, Bangladesh"
    assert route.calls[0].request.url.params["q"] == "Teknaf, Cox's Bazar, Bangladesh"


@respx.mock
async def test_location_search_caches_successful_result() -> None:
    route = respx.get(_SEARCH_URL).mock(return_value=Response(200, json=_CANDIDATES[:1]))
    async with _client(cache_ttl_seconds=60) as client:
        params = {"district": "Mymensingh", "upazila": "Mymensingh Sadar"}
        first = await client.get("/api/v1/location/search", params=params)
        second = await client.get("/api/v1/location/search", params=params)

    assert first.status_code == 200
    assert first.json()["cached"] is False
    assert second.status_code == 200
    assert second.json()["cached"] is True
    assert len(route.calls) == 1


@respx.mock
async def test_location_search_retries_one_transient_failure() -> None:
    route = respx.get(_SEARCH_URL).mock(
        side_effect=[Response(503), Response(200, json=_CANDIDATES[:1])]
    )
    async with _client(max_attempts=2) as client:
        response = await client.get(
            "/api/v1/location/search",
            params={"district": "Mymensingh", "upazila": "Trishal"},
        )

    assert response.status_code == 200
    assert len(route.calls) == 2


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"upazila": "Trishal"}, "query.district"),
        ({"district": "Mymensingh"}, "query.upazila"),
        ({"district": "", "upazila": "Trishal"}, "query.district"),
        ({"district": "Mymensingh", "upazila": ""}, "query.upazila"),
        ({"district": "x" * 101, "upazila": "Trishal"}, "query.district"),
    ],
)
async def test_location_invalid_inputs_return_safe_422(
    params: dict[str, str],
    field: str,
) -> None:
    async with _client() as client:
        response = await client.get("/api/v1/location/search", params=params)

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["retryable"] is False
    assert body["error"]["details"]["errors"][0]["field"] == field
    assert body["request_id"] == response.headers["x-request-id"]


async def test_location_rejects_component_injection_with_safe_422() -> None:
    async with _client() as client:
        response = await client.get(
            "/api/v1/location/search",
            params={"district": "Dhaka, India", "upazila": "Savar"},
        )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "nominatim" not in response.text.casefold()


@respx.mock
async def test_location_provider_failure_is_sanitized_503() -> None:
    respx.get(_SEARCH_URL).mock(return_value=Response(418, text="sensitive upstream diagnostics"))
    async with _client() as client:
        response = await client.get(
            "/api/v1/location/search",
            params={"district": "Dhaka", "upazila": "Savar"},
        )

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "LOCATION_SERVICE_UNAVAILABLE"
    assert body["error"]["retryable"] is False
    assert "sensitive upstream diagnostics" not in response.text
    assert _NOMINATIM_BASE not in response.text
    assert body["request_id"] == response.headers["x-request-id"]


@respx.mock
async def test_location_network_failure_is_sanitized_retryable_503() -> None:
    respx.get(_SEARCH_URL).mock(side_effect=httpx.ConnectError("internal-host refused"))
    async with _client() as client:
        response = await client.get(
            "/api/v1/location/search",
            params={"district": "Dhaka", "upazila": "Savar"},
        )

    assert response.status_code == 503
    assert response.json()["error"]["retryable"] is True
    assert "internal-host" not in response.text
