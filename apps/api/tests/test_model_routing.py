from __future__ import annotations

import json
from typing import Any, cast

import httpx
import pytest
from pydantic import SecretStr

from agrisense_api.agent.model_routing import (
    AllModelProvidersFailed,
    FinalExplanation,
    HttpStructuredModelProvider,
    IntakeExtraction,
    ModelFailureCode,
    ModelProviderError,
    ModelRouter,
    ModelTask,
    _strict_json_schema,
    build_model_router,
)
from agrisense_api.core.config import Settings
from tests.support.tier0 import ScriptedModelProvider, retryable_timeout


class RecordingHttpClient:
    def __init__(self) -> None:
        self.url: str | None = None
        self.payload: dict[str, Any] | None = None

    def build_request(self, method: str, url: str, **kwargs: Any) -> httpx.Request:
        request = httpx.Request(method, url, **kwargs)
        self.url = url
        self.payload = cast(dict[str, Any], json.loads(request.content))
        return request

    async def send(self, request: httpx.Request, *, stream: bool = False) -> httpx.Response:
        del stream
        return httpx.Response(status_code=200, request=request, json={})


def test_build_router_keeps_gemini_out_of_the_active_tier0_runtime() -> None:
    router = build_model_router(
        Settings(
            app_env="test",
            database_url=None,
            database_url_direct=None,
            openai_api_key=None,
        )
    )

    assert router._providers == {}
    assert router._intake_provider == "openai-intake"
    assert router._fallback_provider == "openai-terra"


async def test_final_timeout_uses_configured_terra_fallback() -> None:
    primary = ScriptedModelProvider("primary", fail=retryable_timeout())
    fallback = ScriptedModelProvider("fallback")
    router = ModelRouter(
        providers={"primary": primary, "fallback": fallback},
        intake_provider="primary",
        final_provider="primary",
        fallback_provider="fallback",
        timeout_seconds=1,
        max_attempts=1,
    )

    result, metadata = await router.generate(
        task=ModelTask.FINAL_EXPLANATION,
        prompt="Explain deterministic results.",
        output_type=FinalExplanation,
    )

    assert result.message
    assert metadata.provider == "fallback"
    assert metadata.model == "fallback-test-model"
    assert metadata.fallback_reason == "model_timeout"
    assert primary.calls == ["FinalExplanation"]
    assert fallback.calls == ["FinalExplanation"]


async def test_intake_timeout_uses_configured_terra_fallback() -> None:
    primary = ScriptedModelProvider("intake", fail=retryable_timeout())
    fallback = ScriptedModelProvider(
        "terra",
        intake_payload={"location": "Rangpur"},
    )
    router = ModelRouter(
        providers={"intake": primary, "terra": fallback},
        intake_provider="intake",
        final_provider="intake",
        fallback_provider="terra",
        timeout_seconds=1,
        max_attempts=1,
    )

    result, metadata = await router.generate(
        task=ModelTask.INTAKE,
        prompt="Extract only the stated farm details.",
        output_type=IntakeExtraction,
    )

    assert result.intake.location == "Rangpur"
    assert metadata.provider == "terra"
    assert metadata.fallback_reason == "model_timeout"
    assert fallback.calls == ["IntakeExtraction"]


async def test_all_provider_failure_raises_one_sanitized_error() -> None:
    primary = ScriptedModelProvider("primary", fail=retryable_timeout())
    fallback = ScriptedModelProvider("fallback", fail=retryable_timeout())
    router = ModelRouter(
        providers={"primary": primary, "fallback": fallback},
        intake_provider="primary",
        final_provider="primary",
        fallback_provider="fallback",
        timeout_seconds=1,
        max_attempts=1,
    )

    with pytest.raises(AllModelProvidersFailed) as exc_info:
        await router.generate(
            task=ModelTask.FINAL_EXPLANATION,
            prompt="Explain deterministic results.",
            output_type=FinalExplanation,
        )

    assert exc_info.value.safe_message
    assert "key" not in exc_info.value.safe_message.casefold()


async def test_final_unavailable_does_not_use_terra_fallback() -> None:
    primary = ScriptedModelProvider(
        "luna",
        fail=ModelProviderError(
            ModelFailureCode.UNAVAILABLE,
            "The provider is unavailable.",
            retryable=True,
        ),
    )
    fallback = ScriptedModelProvider("terra")
    router = ModelRouter(
        providers={"luna": primary, "terra": fallback},
        intake_provider="luna",
        final_provider="luna",
        fallback_provider="terra",
        timeout_seconds=1,
        max_attempts=1,
    )

    with pytest.raises(AllModelProvidersFailed):
        await router.generate(
            task=ModelTask.FINAL_EXPLANATION,
            prompt="Explain deterministic results.",
            output_type=FinalExplanation,
        )

    assert fallback.calls == []


def test_strict_json_schema_requires_every_object_property() -> None:
    schema = _strict_json_schema(IntakeExtraction.model_json_schema())

    assert schema["required"] == ["intake", "explicit_fields"]
    intake = schema["$defs"]["FarmerIntake"]
    assert intake["required"] == list(intake["properties"])
    assert all("default" not in field for field in intake["properties"].values())
    assert schema["$defs"]["FarmSize"]["required"] == ["value", "unit"]
    assert "pattern" not in schema["$defs"]["FarmSize"]["properties"]["value"]["anyOf"][1]


def test_responses_parser_skips_reasoning_items() -> None:
    provider = HttpStructuredModelProvider(
        name="openai",
        model="test-model",
        api_key=SecretStr("test-key"),
        base_url="https://example.invalid/v1",
        timeout_seconds=1,
    )

    content = provider._response_content(
        {
            "output": [
                {"type": "reasoning", "content": []},
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": '{"intake": {}}'}],
                },
            ]
        }
    )

    assert content == '{"intake": {}}'


async def test_luna_request_streams_with_none_reasoning_and_low_verbosity() -> None:
    provider = HttpStructuredModelProvider(
        name="openai",
        model="gpt-5.6-luna",
        api_key=SecretStr("test-key"),
        base_url="https://example.invalid/v1",
        timeout_seconds=1,
        reasoning_effort="none",
        verbosity="low",
        stream=True,
        max_output_tokens=600,
    )
    client = RecordingHttpClient()

    response = await provider._request(
        cast(httpx.AsyncClient, client),
        prompt="Extract explicit intake.",
        schema_name="IntakeExtraction",
        json_schema=IntakeExtraction.model_json_schema(),
    )

    assert response.status_code == 200
    assert client.url == "https://example.invalid/v1/responses"
    assert client.payload is not None
    assert client.payload["reasoning"] == {"effort": "none"}
    assert client.payload["text"]["verbosity"] == "low"
    assert client.payload["stream"] is True
    assert client.payload["max_output_tokens"] == 600
    assert client.payload["store"] is False
    await response.aclose()
