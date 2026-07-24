from __future__ import annotations

import os

import pytest
from httpx import ASGITransport, AsyncClient

from agrisense_api.core.config import Settings
from agrisense_api.main import create_app


@pytest.mark.integration
async def test_real_database_readiness_when_configured() -> None:
    if not os.getenv("DATABASE_URL"):
        pytest.skip("DATABASE_URL is not configured")

    app = create_app(Settings(app_env="test"))
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as http_client:
            response = await http_client.get("/ready")
    finally:
        await app.state.database.dispose()

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {
            "api": "ok",
            "configuration": "ok",
            "database": "ok",
            "vector": "ok",
            "pgcrypto": "ok",
        },
    }
    assert "postgresql" not in response.text.lower()
