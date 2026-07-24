from __future__ import annotations

from httpx import ASGITransport, AsyncClient

from agrisense_api.core.config import Settings
from agrisense_api.core.logging import JsonFormatter
from agrisense_api.main import create_app


async def test_valid_incoming_request_id_is_preserved(client: AsyncClient) -> None:
    response = await client.get("/health", headers={"X-Request-ID": "test-request-123"})

    assert response.status_code == 200
    assert response.headers["x-request-id"] == "test-request-123"


async def test_invalid_incoming_request_id_is_replaced(client: AsyncClient) -> None:
    response = await client.get("/health", headers={"X-Request-ID": "unsafe value"})

    assert response.status_code == 200
    assert response.headers["x-request-id"] != "unsafe value"
    assert response.headers["x-request-id"]


async def test_http_error_uses_standard_envelope(client: AsyncClient) -> None:
    response = await client.get("/does-not-exist")

    body = response.json()
    assert response.status_code == 404
    assert body["error"] == {
        "code": "NOT_FOUND",
        "message": "Not Found",
        "retryable": False,
        "details": {},
    }
    assert body["request_id"] == response.headers["x-request-id"]


async def test_validation_error_omits_raw_input() -> None:
    app = create_app(Settings(app_env="test"))

    @app.get("/_test/validated")
    async def validated(quantity: int) -> dict[str, int]:
        return {"quantity": quantity}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        response = await http_client.get("/_test/validated?quantity=secret-input")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "secret-input" not in response.text
    assert response.json()["request_id"] == response.headers["x-request-id"]


async def test_internal_error_is_sanitized() -> None:
    app = create_app(Settings(app_env="test"))

    @app.get("/_test/failure")
    async def failure() -> None:
        raise RuntimeError("password=must-not-leak")

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        response = await http_client.get("/_test/failure")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "must-not-leak" not in response.text
    assert response.json()["request_id"] == response.headers["x-request-id"]


def test_json_logging_redacts_database_urls_and_tokens() -> None:
    import logging

    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=(
            "failed postgresql://farmer:password@db.example.invalid/agrisense token=must-not-leak"
        ),
        args=(),
        exc_info=None,
    )

    output = JsonFormatter().format(record)

    assert "db.example.invalid" not in output
    assert "must-not-leak" not in output
    assert "<redacted" in output
