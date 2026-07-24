from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from typing import Protocol

import httpx
from pydantic import SecretStr


class EmbeddingProviderError(RuntimeError):
    pass


class EmbeddingProvider(Protocol):
    model: str
    dimensions: int

    async def embed(self, texts: Sequence[str]) -> list[list[float]]: ...

    async def close(self) -> None: ...


class OpenAIEmbeddingProvider:
    """Minimal OpenAI embeddings client with bounded, sanitized failures."""

    def __init__(
        self,
        *,
        api_key: SecretStr,
        model: str,
        dimensions: int,
        base_url: str = "https://api.openai.com/v1",
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self.dimensions = dimensions
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                connect=5.0,
                read=timeout_seconds,
                write=10.0,
                pool=5.0,
            ),
            limits=httpx.Limits(
                max_connections=10,
                max_keepalive_connections=5,
                keepalive_expiry=30.0,
            ),
        )

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        payload = {
            "model": self.model,
            "input": list(texts),
            "dimensions": self.dimensions,
            "encoding_format": "float",
        }
        headers = {
            "Authorization": f"Bearer {self._api_key.get_secret_value()}",
            "Content-Type": "application/json",
        }
        try:
            response = await self._client.post(
                f"{self._base_url}/embeddings",
                headers=headers,
                json=payload,
            )
        except httpx.HTTPError as exc:
            raise EmbeddingProviderError(
                f"Embedding request failed: {type(exc).__name__}"
            ) from None
        if response.status_code != 200:
            raise EmbeddingProviderError(f"Embedding provider returned HTTP {response.status_code}")
        try:
            body = response.json()
            ordered = sorted(body["data"], key=lambda item: item["index"])
            embeddings = [item["embedding"] for item in ordered]
        except (KeyError, TypeError, ValueError):
            raise EmbeddingProviderError("Embedding provider returned an invalid payload") from None
        if len(embeddings) != len(texts):
            raise EmbeddingProviderError("Embedding provider returned the wrong item count")
        if any(len(vector) != self.dimensions for vector in embeddings):
            raise EmbeddingProviderError("Embedding provider returned the wrong dimensions")
        return embeddings

    async def close(self) -> None:
        await self._client.aclose()


class FakeEmbeddingProvider:
    """Deterministic fake used by automated tests; never use for real ingestion."""

    def __init__(self, *, dimensions: int = 1536, model: str = "fake-test-embedding") -> None:
        self.model = model
        self.dimensions = dimensions
        self.call_count = 0
        self.embedded_text_count = 0

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.call_count += 1
        self.embedded_text_count += len(texts)
        return [self._vector(text) for text in texts]

    async def close(self) -> None:
        """No resources are held by the deterministic test provider."""

    def _vector(self, text: str) -> list[float]:
        seed = hashlib.sha256(text.encode("utf-8")).digest()
        values = [
            ((seed[index % len(seed)] / 255.0) * 2.0) - 1.0 for index in range(self.dimensions)
        ]
        norm = math.sqrt(sum(value * value for value in values))
        return [value / norm for value in values]
