from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from httpx import ASGITransport, AsyncClient

from agrisense_api.core.config import Settings
from agrisense_api.db.session import get_db_session
from agrisense_api.main import create_app


class RecordingSession:
    def __init__(self) -> None:
        self.models: list[Any] = []
        self.flush_positions: list[int] = []
        self.commits = 0

    def add(self, model: Any) -> None:
        self.models.append(model)

    def add_all(self, models: list[Any]) -> None:
        self.models.extend(models)

    async def flush(self) -> None:
        self.flush_positions.append(len(self.models))

    async def commit(self) -> None:
        self.commits += 1


@asynccontextmanager
async def conversation_client() -> AsyncIterator[tuple[AsyncClient, RecordingSession]]:
    session = RecordingSession()
    app = create_app(Settings(app_env="test", database_url=None))
    app.dependency_overrides[get_db_session] = lambda: session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client, session


async def test_create_conversation_builds_one_isolated_graph_thread() -> None:
    async with conversation_client() as (client, session):
        response = await client.post(
            "/api/v1/conversations",
            json={"language": "en", "farmer_name": "Test farmer"},
        )

    assert response.status_code == 201
    payload = response.json()
    assert payload["conversation_id"] == payload["thread_id"]
    assert payload["status"] == "active"
    assert len(session.models) == 4
    assert session.flush_positions == [1, 2]
    assert session.commits == 1
