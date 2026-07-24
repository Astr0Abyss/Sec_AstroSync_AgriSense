from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from agrisense_api.core.config import Settings
from agrisense_api.main import create_app


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    app = create_app(
        Settings(
            app_env="test",
            cors_origins="http://localhost:3000",
            database_url=None,
            database_url_direct=None,
        )
    )
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client
