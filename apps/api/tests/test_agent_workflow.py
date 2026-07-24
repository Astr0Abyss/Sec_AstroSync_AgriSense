from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from agrisense_api.api.routes.agent import get_tool_registry
from agrisense_api.core.config import Settings
from agrisense_api.main import create_app
from agrisense_api.tools.mocks import get_mock_tool_registry
from agrisense_api.tracing.repository import get_trace_repository
from tests.support.tracing import MemoryTraceRepository


def _complete_payload(message: str = "Recommend crops") -> dict[str, Any]:
    return {
        "conversation_id": str(uuid4()),
        "message": message,
        "language": "en",
        "intake": {
            "location": "Rangpur",
            "farm_size": {"value": 2, "unit": "acre"},
            "soil_type": "loam",
            "water_availability": "shallow tube well",
            "budget": 75000,
            "target_season": "Rabi",
        },
    }


@asynccontextmanager
async def _agent_client(
    *,
    weather_should_fail: bool = False,
) -> AsyncIterator[tuple[AsyncClient, MemoryTraceRepository]]:
    repository = MemoryTraceRepository()
    app = create_app(Settings(app_env="test", database_url=None))
    app.dependency_overrides[get_trace_repository] = lambda: repository
    app.dependency_overrides[get_tool_registry] = lambda: get_mock_tool_registry(
        weather_should_fail=weather_should_fail
    )
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client, repository


def _event_names(response_text: str) -> list[str]:
    return [
        line.removeprefix("event: ")
        for line in response_text.splitlines()
        if line.startswith("event: ")
    ]


async def _create_and_stream(
    client: AsyncClient,
    payload: dict[str, Any],
) -> tuple[str, list[str]]:
    create_response = await client.post("/api/v1/agent/runs", json=payload)
    assert create_response.status_code == 202
    run_id = create_response.json()["run_id"]
    stream_response = await client.get(f"/api/v1/agent/runs/{run_id}/events")
    assert stream_response.status_code == 200
    assert stream_response.headers["content-type"].startswith("text/event-stream")
    return run_id, _event_names(stream_response.text)


async def test_sse_event_order_for_complete_intake() -> None:
    async with _agent_client() as (client, _):
        _, events = await _create_and_stream(client, _complete_payload())

    assert events[0] == "run.started"
    assert events[-1] == "run.completed"
    assert events.index("node.started") < events.index("tool.started")
    assert events.index("tool.started") < events.index("tool.completed")
    assert events.index("tool.completed") < events.index("run.completed")
    assert events.count("tool.started") == 2
    assert events.count("tool.completed") == 2


async def test_trace_creation_for_missing_intake() -> None:
    payload = {
        "conversation_id": str(uuid4()),
        "message": "I want farming advice",
        "intake": {"location": "Rangpur"},
    }
    async with _agent_client() as (client, repository):
        run_id, events = await _create_and_stream(client, payload)
        trace_response = await client.get(f"/api/v1/agent/runs/{run_id}/trace")

    assert events[-1] == "input.required"
    assert trace_response.status_code == 200
    trace = trace_response.json()
    assert trace["run"]["status"] == "waiting_for_input"
    assert [step["name"] for step in trace["steps"]] == [
        "route_intent",
        "detect_missing",
        "ask_followup",
    ]
    assert all(step["status"] == "completed" for step in trace["steps"])
    assert len(repository.runs) == 1
    assert len(repository.steps) == 3
    assert trace["run"]["safe_output"]["requested_field"] == "farm_size"


async def test_tool_failure_marks_step_and_run_failed() -> None:
    async with _agent_client(weather_should_fail=True) as (client, _):
        run_id, events = await _create_and_stream(client, _complete_payload())
        trace_response = await client.get(f"/api/v1/agent/runs/{run_id}/trace")

    trace = trace_response.json()
    assert events[-3:] == ["tool.failed", "node.failed", "run.failed"]
    assert trace["run"]["status"] == "failed"
    assert trace["run"]["error_code"] == "mock_failure"
    weather_steps = [
        step for step in trace["steps"] if step["name"] in {"fetch_weather_mock", "weather.mock"}
    ]
    assert [step["status"] for step in weather_steps] == ["failed", "failed"]
    assert "temperature_c" not in trace["run"]["safe_output"]


async def test_run_creation_redacts_contact_values() -> None:
    payload = _complete_payload("Recommend crops; call 01712345678 or farmer@example.com")
    async with _agent_client() as (client, repository):
        create_response = await client.post("/api/v1/agent/runs", json=payload)

    assert create_response.status_code == 202
    safe_message = next(iter(repository.runs.values())).safe_input["message"]
    assert safe_message == "Recommend crops; call [redacted-phone] or [redacted-email]"
