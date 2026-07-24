from __future__ import annotations

from httpx import ASGITransport, AsyncClient

from agrisense_api.core.config import Settings
from agrisense_api.main import create_app


async def test_configured_origin_receives_cors_headers() -> None:
    app = create_app(
        Settings(
            app_env="test",
            cors_origins="https://web.example.invalid",
            cors_allow_credentials=True,
        )
    )
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        response = await http_client.options(
            "/health",
            headers={
                "Origin": "https://web.example.invalid",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Last-Event-ID, X-Request-ID",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://web.example.invalid"
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "Last-Event-ID" in response.headers["access-control-allow-headers"]
    assert response.headers["x-request-id"]


async def test_unconfigured_origin_is_not_allowed() -> None:
    app = create_app(Settings(app_env="test", cors_origins="https://web.example.invalid"))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        response = await http_client.get(
            "/health",
            headers={"Origin": "https://untrusted.example.invalid"},
        )

    assert "access-control-allow-origin" not in response.headers
