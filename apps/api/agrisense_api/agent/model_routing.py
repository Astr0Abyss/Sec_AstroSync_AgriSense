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
from agrisense_api.schemas.intake import FarmerIntake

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
        self.safe_message = (
            "The explanation service is temporarily unavailable. "
            "No recommendation values were changed."
        )


class IntakeExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intake: FarmerIntake = Field(default_factory=FarmerIntake)
    explicit_fields: list[str] = Field(default_factory=list)


class FinalExplanation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=5000)
    highlights: list[str] = Field(default_factory=list, max_length=8)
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
    """Bounded JSON-schema adapter for OpenAI, NVIDIA-compatible, or Gemini APIs."""

    def __init__(
        self,
        *,
        name: str,
        model: str,
        api_key: SecretStr,
        base_url: str,
        api_style: str,
        timeout_seconds: float,
    ) -> None:
        self.name = name
        self.model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._api_style = api_style
        self._timeout_seconds = timeout_seconds

    async def generate_json(
        self,
        *,
        prompt: str,
        schema_name: str,
        json_schema: dict[str, Any],
    ) -> tuple[dict[str, Any], int | None, int | None]:
        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                response = await self._request(
                    client,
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
        try:
            body = response.json()
            content = self._response_content(body)
            decoded = json.loads(content) if isinstance(content, str) else content
            if not isinstance(decoded, dict):
                raise TypeError
            usage = body.get("usage") if isinstance(body, dict) else None
            input_tokens = _usage_value(usage, "input_tokens", "prompt_tokens")
            output_tokens = _usage_value(usage, "output_tokens", "completion_tokens")
            return decoded, input_tokens, output_tokens
        except (IndexError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            raise ModelProviderError(
                ModelFailureCode.INVALID_RESPONSE,
                "The model provider returned an invalid structured response.",
                retryable=True,
            ) from None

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
        if self._api_style == "responses":
            return await client.post(
                f"{self._base_url}/responses",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": self.model,
                    "input": prompt,
                    "reasoning": {"effort": "medium"},
                    "max_output_tokens": 2500,
                    "text": {
                        "format": {
                            "type": "json_schema",
                            "name": schema_name,
                            "schema": strict_schema,
                            "strict": True,
                        }
                    },
                },
            )
        if self._api_style == "gemini":
            return await client.post(
                f"{self._base_url}/models/{self.model}:generateContent",
                params={"key": key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "responseJsonSchema": json_schema,
                    },
                },
            )
        return await client.post(
            f"{self._base_url}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
                "max_tokens": 2500,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema_name,
                        "strict": True,
                        "schema": strict_schema,
                    },
                },
            },
        )

    def _response_content(self, body: dict[str, Any]) -> object:
        if self._api_style == "responses":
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
        if self._api_style == "gemini":
            return body["candidates"][0]["content"]["parts"][0]["text"]
        return body["choices"][0]["message"]["content"]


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
                if not error.retryable or attempt + 1 >= self._max_attempts:
                    break
        raise AllModelProvidersFailed()


def build_model_router(settings: Settings) -> ModelRouter:
    providers: dict[str, StructuredModelProvider] = {}
    if settings.openai_api_key is not None:
        providers["openai"] = HttpStructuredModelProvider(
            name="openai",
            model=settings.openai_primary_model,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            api_style="responses",
            timeout_seconds=settings.agent_model_timeout_seconds,
        )
    if settings.nvidia_api_key is not None:
        providers["nvidia"] = HttpStructuredModelProvider(
            name="nvidia",
            model=settings.nvidia_model,
            api_key=settings.nvidia_api_key,
            base_url=settings.nvidia_base_url,
            api_style="chat",
            timeout_seconds=settings.agent_model_timeout_seconds,
        )
    if settings.gemini_api_key is not None:
        providers["gemini"] = HttpStructuredModelProvider(
            name="gemini",
            model=settings.gemini_backup_model,
            api_key=settings.gemini_api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta",
            api_style="gemini",
            timeout_seconds=settings.agent_model_timeout_seconds,
        )
    return ModelRouter(
        providers=providers,
        intake_provider=settings.agent_intake_provider,
        final_provider=settings.agent_final_provider,
        fallback_provider=settings.agent_fallback_provider,
        timeout_seconds=settings.agent_model_timeout_seconds,
        max_attempts=settings.agent_model_max_attempts,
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
