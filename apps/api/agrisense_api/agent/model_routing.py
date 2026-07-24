from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from enum import StrEnum
from time import monotonic
from typing import Any, Protocol, TypeVar

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

from agrisense_api.core.config import Settings
from agrisense_api.schemas.intake import FarmerIntake, RequiredIntakeField

OutputModelT = TypeVar("OutputModelT", bound=BaseModel)


class ModelTask(StrEnum):
    INTAKE = "intake"
    FINAL_EXPLANATION = "final_explanation"


class ModelFailureCode(StrEnum):
    TIMEOUT = "model_timeout"
    RATE_LIMIT = "model_rate_limit"
    UNAVAILABLE = "model_unavailable"
    INVALID_RESPONSE = "model_invalid_response"
    NOT_CONFIGURED = "model_not_configured"


class ModelProviderError(RuntimeError):
    def __init__(self, code: ModelFailureCode, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.code = code
        self.safe_message = message
        self.retryable = retryable


class AllModelProvidersFailed(RuntimeError):
    def __init__(self) -> None:
        super().__init__("All configured model providers failed.")
        self.code = "all_model_providers_failed"
        self.safe_message = "The OpenAI language service is temporarily unavailable."


class IntakeExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intake: FarmerIntake = Field(default_factory=FarmerIntake)
    explicit_fields: list[RequiredIntakeField] = Field(default_factory=list)


class FinalExplanation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=1200)
    highlights: list[str] = Field(default_factory=list, max_length=4)
    citation_ids: list[str] = Field(default_factory=list, max_length=30)
    evidence_warning: str | None = Field(default=None, max_length=1000)


@dataclass(frozen=True)
class ModelCallMetadata:
    task: ModelTask
    provider: str
    model: str
    latency_ms: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    fallback_reason: str | None = None

    def safe_dict(self) -> dict[str, Any]:
        return {
            "task": self.task.value,
            "provider": self.provider,
            "model": self.model,
            "latency_ms": self.latency_ms,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "fallback_reason": self.fallback_reason,
        }


@dataclass(frozen=True)
class ModelResult:
    data: dict[str, Any]
    metadata: ModelCallMetadata


class StructuredModelProvider(Protocol):
    name: str
    model: str

    async def generate_json(
        self,
        *,
        prompt: str,
        schema_name: str,
        json_schema: dict[str, Any],
    ) -> tuple[dict[str, Any], int | None, int | None]: ...


class HttpStructuredModelProvider:
    """Bounded JSON-schema adapter for the OpenAI Responses API."""

    def __init__(
        self,
        *,
        name: str,
        model: str,
        api_key: SecretStr,
        base_url: str,
        timeout_seconds: float,
        reasoning_effort: str = "low",
        verbosity: str = "medium",
        stream: bool = False,
        max_output_tokens: int = 1200,
    ) -> None:
        self.name = name
        self.model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._reasoning_effort = reasoning_effort
        self._verbosity = verbosity
        self._stream = stream
        self._max_output_tokens = max_output_tokens
        self._client: httpx.AsyncClient | None = None

    async def generate_json(
        self,
        *,
        prompt: str,
        schema_name: str,
        json_schema: dict[str, Any],
    ) -> tuple[dict[str, Any], int | None, int | None]:
        try:
            response = await self._request(
                self._http_client(),
                prompt=prompt,
                schema_name=schema_name,
                json_schema=json_schema,
            )
        except (httpx.TimeoutException, TimeoutError):
            raise ModelProviderError(
                ModelFailureCode.TIMEOUT,
                "The model provider timed out.",
                retryable=True,
            ) from None
        except httpx.HTTPError:
            raise ModelProviderError(
                ModelFailureCode.UNAVAILABLE,
                "The model provider could not be reached.",
                retryable=True,
            ) from None

        try:
            if response.status_code == 429:
                raise ModelProviderError(
                    ModelFailureCode.RATE_LIMIT,
                    "The model provider is rate limited.",
                    retryable=True,
                )
            if response.status_code >= 500:
                raise ModelProviderError(
                    ModelFailureCode.UNAVAILABLE,
                    "The model provider is unavailable.",
                    retryable=True,
                )
            if response.status_code >= 400:
                raise ModelProviderError(
                    ModelFailureCode.UNAVAILABLE,
                    "The model provider rejected the request.",
                    retryable=False,
                )
            body = await self._streamed_response_body(response) if self._stream else response.json()
            content = self._response_content(body)
            decoded = json.loads(content) if isinstance(content, str) else content
            if not isinstance(decoded, dict):
                raise TypeError
            usage = body.get("usage") if isinstance(body, dict) else None
            input_tokens = _usage_value(usage, "input_tokens", "prompt_tokens")
            output_tokens = _usage_value(usage, "output_tokens", "completion_tokens")
            return decoded, input_tokens, output_tokens
        except (httpx.TimeoutException, TimeoutError):
            raise ModelProviderError(
                ModelFailureCode.TIMEOUT,
                "The model provider timed out.",
                retryable=True,
            ) from None
        except httpx.HTTPError:
            raise ModelProviderError(
                ModelFailureCode.UNAVAILABLE,
                "The model provider could not be reached.",
                retryable=True,
            ) from None
        except (IndexError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            raise ModelProviderError(
                ModelFailureCode.INVALID_RESPONSE,
                "The model provider returned an invalid structured response.",
                retryable=True,
            ) from None
        finally:
            if self._stream:
                await response.aclose()

    def _http_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self._timeout_seconds,
                limits=httpx.Limits(
                    max_connections=20,
                    max_keepalive_connections=10,
                    keepalive_expiry=30,
                ),
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _request(
        self,
        client: httpx.AsyncClient,
        *,
        prompt: str,
        schema_name: str,
        json_schema: dict[str, Any],
    ) -> httpx.Response:
        key = self._api_key.get_secret_value()
        strict_schema = _strict_json_schema(json_schema)
        request = client.build_request(
            "POST",
            f"{self._base_url}/responses",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": self.model,
                "input": prompt,
                "reasoning": {"effort": self._reasoning_effort},
                "max_output_tokens": self._max_output_tokens,
                "store": False,
                "stream": self._stream,
                "text": {
                    "verbosity": self._verbosity,
                    "format": {
                        "type": "json_schema",
                        "name": schema_name,
                        "schema": strict_schema,
                        "strict": True,
                    },
                },
            },
        )
        if self._stream:
            return await client.send(request, stream=True)
        return await client.send(request)

    def _response_content(self, body: dict[str, Any]) -> object:
        if isinstance(body.get("output_text"), str):
            return body["output_text"]
        output = body.get("output")
        if not isinstance(output, list):
            raise KeyError("output")
        for item in output:
            if not isinstance(item, dict):
                continue
            content = item.get("content")
            if not isinstance(content, list):
                continue
            for block in content:
                if isinstance(block, dict) and isinstance(block.get("text"), str):
                    return block["text"]
        raise KeyError("output_text")

    async def _streamed_response_body(
        self,
        response: httpx.Response,
    ) -> dict[str, Any]:
        deltas: list[str] = []
        completed_response: dict[str, Any] | None = None
        async for line in response.aiter_lines():
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if not payload or payload == "[DONE]":
                continue
            event = json.loads(payload)
            if not isinstance(event, dict):
                continue
            if event.get("type") == "response.output_text.delta":
                delta = event.get("delta")
                if isinstance(delta, str):
                    deltas.append(delta)
            if event.get("type") == "response.completed":
                value = event.get("response")
                if isinstance(value, dict):
                    completed_response = value
        body = completed_response or {}
        if deltas:
            body["output_text"] = "".join(deltas)
        return body


class GeminiStructuredModelProvider(HttpStructuredModelProvider):
    """Low-latency structured intake through Gemini's OpenAI-compatible API."""

    async def _request(
        self,
        client: httpx.AsyncClient,
        *,
        prompt: str,
        schema_name: str,
        json_schema: dict[str, Any],
    ) -> httpx.Response:
        key = self._api_key.get_secret_value()
        strict_schema = _strict_json_schema(json_schema)
        return await client.post(
            f"{self._base_url}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "reasoning_effort": "low",
                "max_tokens": 600,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema_name,
                        "schema": strict_schema,
                        "strict": True,
                    },
                },
            },
        )

    def _response_content(self, body: dict[str, Any]) -> object:
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise KeyError("choices")
        choice = choices[0]
        if not isinstance(choice, dict):
            raise KeyError("choice")
        message = choice.get("message")
        if not isinstance(message, dict):
            raise KeyError("message")
        content = message.get("content")
        if not isinstance(content, str):
            raise KeyError("content")
        return content


class ModelRouter:
    """Task-aware primary/fallback routing with bounded retries and validation."""

    def __init__(
        self,
        *,
        providers: dict[str, StructuredModelProvider],
        intake_provider: str,
        final_provider: str,
        fallback_provider: str,
        timeout_seconds: float,
        max_attempts: int,
    ) -> None:
        self._providers = providers
        self._intake_provider = intake_provider
        self._final_provider = final_provider
        self._fallback_provider = fallback_provider
        self._timeout_seconds = timeout_seconds
        self._max_attempts = max_attempts

    async def generate(
        self,
        *,
        task: ModelTask,
        prompt: str,
        output_type: type[OutputModelT],
    ) -> tuple[OutputModelT, ModelCallMetadata]:
        primary_name = self._intake_provider if task is ModelTask.INTAKE else self._final_provider
        provider_names = list(dict.fromkeys([primary_name, self._fallback_provider]))
        fallback_reason: str | None = None

        for provider_index, provider_name in enumerate(provider_names):
            provider = self._providers.get(provider_name)
            if provider is None:
                fallback_reason = ModelFailureCode.NOT_CONFIGURED.value
                continue
            for attempt in range(self._max_attempts):
                started = monotonic()
                try:
                    async with asyncio.timeout(self._timeout_seconds):
                        payload, input_tokens, output_tokens = await provider.generate_json(
                            prompt=prompt,
                            schema_name=output_type.__name__,
                            json_schema=output_type.model_json_schema(),
                        )
                    parsed = output_type.model_validate(payload)
                    return parsed, ModelCallMetadata(
                        task=task,
                        provider=provider.name,
                        model=provider.model,
                        latency_ms=_duration_ms(started),
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        fallback_reason=fallback_reason if provider_index else None,
                    )
                except TimeoutError:
                    error = ModelProviderError(
                        ModelFailureCode.TIMEOUT,
                        "The model provider timed out.",
                        retryable=True,
                    )
                except ValidationError:
                    error = ModelProviderError(
                        ModelFailureCode.INVALID_RESPONSE,
                        "The model provider returned invalid structured data.",
                        retryable=True,
                    )
                except ModelProviderError as exc:
                    error = exc
                fallback_reason = error.code.value
                if provider_index == 0 and error.code not in {
                    ModelFailureCode.TIMEOUT,
                    ModelFailureCode.RATE_LIMIT,
                    ModelFailureCode.INVALID_RESPONSE,
                }:
                    raise AllModelProvidersFailed() from error
                if not error.retryable or attempt + 1 >= self._max_attempts:
                    break
        raise AllModelProvidersFailed()

    async def aclose(self) -> None:
        for provider in self._providers.values():
            close = getattr(provider, "aclose", None)
            if close is not None:
                await close()


def build_model_router(settings: Settings) -> ModelRouter:
    providers: dict[str, StructuredModelProvider] = {}
    bounded_timeout = min(settings.agent_model_timeout_seconds, 15.0)
    if settings.openai_api_key is not None:
        providers["openai-intake"] = HttpStructuredModelProvider(
            name="openai",
            model=settings.openai_intake_model,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            timeout_seconds=min(bounded_timeout, 8.0),
            reasoning_effort="minimal",
            verbosity="low",
            stream=False,
            max_output_tokens=400,
        )
        providers["openai-luna"] = HttpStructuredModelProvider(
            name="openai",
            model=settings.openai_primary_model,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            timeout_seconds=bounded_timeout,
            reasoning_effort="none",
            verbosity="low",
            stream=True,
            max_output_tokens=600,
        )
        providers["openai-terra"] = HttpStructuredModelProvider(
            name="openai",
            model=settings.openai_fallback_model,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            timeout_seconds=bounded_timeout,
            reasoning_effort="none",
            verbosity="low",
            stream=True,
            max_output_tokens=600,
        )
    if settings.gemini_api_key is not None:
        providers["gemini"] = GeminiStructuredModelProvider(
            name="gemini",
            model=settings.gemini_intake_model,
            api_key=settings.gemini_api_key,
            base_url=settings.gemini_base_url,
            timeout_seconds=min(bounded_timeout, 8.0),
        )
    return ModelRouter(
        providers=providers,
        intake_provider=("openai-intake" if "openai-intake" in providers else "gemini"),
        final_provider="openai-luna",
        fallback_provider="openai-terra",
        timeout_seconds=bounded_timeout,
        max_attempts=1,
    )


def _usage_value(usage: object, *names: str) -> int | None:
    if not isinstance(usage, dict):
        return None
    for name in names:
        value = usage.get(name)
        if isinstance(value, int) and value >= 0:
            return value
    return None


def _strict_json_schema(value: Any) -> Any:
    """Return the strict subset required by OpenAI-compatible JSON schemas."""
    if isinstance(value, list):
        return [_strict_json_schema(item) for item in value]
    if not isinstance(value, dict):
        return value

    normalized = {
        key: _strict_json_schema(item)
        for key, item in value.items()
        if key not in {"default", "pattern"}
    }
    properties = normalized.get("properties")
    if normalized.get("type") == "object" and isinstance(properties, dict):
        normalized["additionalProperties"] = False
        normalized["required"] = list(properties)
    return normalized


def _duration_ms(started: float) -> int:
    return max(0, round((monotonic() - started) * 1000))
