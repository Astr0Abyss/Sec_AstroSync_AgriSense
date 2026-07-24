from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

from httpx import ASGITransport, AsyncClient

from agrisense_api.core.config import Settings
from agrisense_api.main import create_app


async def test_health_is_available_without_secrets(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-request-id"]


async def test_health_is_unversioned(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


async def test_ready_is_safe_when_database_is_not_configured(client: AsyncClient) -> None:
    response = await client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {
            "api": "ok",
            "configuration": "ok",
            "database": "not_configured",
            "vector": "not_checked",
            "pgcrypto": "not_checked",
            "openai": "not_configured",
        },
    }
    assert "url" not in response.text.lower()
    assert "host" not in response.text.lower()


class _ScalarValues:
    def __init__(self, values: list[str]) -> None:
        self._values = values

    def all(self) -> list[str]:
        return self._values


class _Result:
    def __init__(self, values: list[str] | None = None) -> None:
        self._values = values or []

    def scalars(self) -> _ScalarValues:
        return _ScalarValues(self._values)


class _Connection:
    def __init__(self, extensions: list[str]) -> None:
        self.extensions = extensions
        self.statements: list[str] = []

    async def execute(self, statement: Any) -> _Result:
        sql = str(statement)
        self.statements.append(sql)
        if "pg_extension" in sql:
            return _Result(self.extensions)
        return _Result()


class _ConnectionContext(AbstractAsyncContextManager[_Connection]):
    def __init__(self, connection: _Connection) -> None:
        self.connection = connection

    async def __aenter__(self) -> _Connection:
        return self.connection

    async def __aexit__(self, *_: object) -> None:
        return None


class _Engine:
    def __init__(self, extensions: list[str]) -> None:
        self.connection = _Connection(extensions)

    def connect(self) -> AbstractAsyncContextManager[_Connection]:
        return _ConnectionContext(self.connection)


class _Database:
    def __init__(self, extensions: list[str]) -> None:
        self.engine = _Engine(extensions)
        self.configuration_error = None

    async def dispose(self) -> None:
        return None


@asynccontextmanager
async def _client_with_extensions(
    extensions: list[str],
) -> AsyncIterator[tuple[AsyncClient, _Database]]:
    app = create_app(
        Settings(
            app_env="test",
            database_url=None,
            openai_api_key="test-only-placeholder",
        )
    )
    database = _Database(extensions)
    app.state.database = database
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client, database


async def test_ready_checks_select_and_required_extensions() -> None:
    async with _client_with_extensions(["vector", "pgcrypto"]) as (
        http_client,
        database,
    ):
        response = await http_client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["checks"] == {
        "api": "ok",
        "configuration": "ok",
        "database": "ok",
        "vector": "ok",
        "pgcrypto": "ok",
        "openai": "ok",
    }
    assert any("SELECT 1" in statement for statement in database.engine.connection.statements)
    assert any("pg_extension" in statement for statement in database.engine.connection.statements)


async def test_ready_fails_when_an_extension_is_missing() -> None:
    async with _client_with_extensions(["pgcrypto"]) as (http_client, _):
        response = await http_client.get("/ready")

    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "ok"
    assert response.json()["checks"]["vector"] == "missing"
    assert response.json()["checks"]["pgcrypto"] == "ok"


async def test_ready_reports_invalid_database_configuration_safely() -> None:
    app = create_app(
        Settings(
            app_env="test",
            database_url="sqlite:///must-not-appear.db",
        )
    )
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        response = await http_client.get("/ready")

    assert response.status_code == 503
    assert response.json()["checks"]["configuration"] == "invalid"
    assert response.json()["checks"]["database"] == "invalid"
    assert "must-not-appear" not in response.text
