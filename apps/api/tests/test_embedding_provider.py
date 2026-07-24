from __future__ import annotations

from collections.abc import Sequence
from typing import Any, cast

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.agent.services import RealAgentServices
from agrisense_api.core.config import Settings
from agrisense_api.main import create_app
from agrisense_api.rag.embeddings import OpenAIEmbeddingProvider
from agrisense_api.rag.schemas import RagRetrievalQuery, RagRetrievalResult
from agrisense_api.services.location import LocationSearchService


class RecordingEmbeddingClient:
    instances: list[RecordingEmbeddingClient] = []

    def __init__(self, **kwargs: Any) -> None:
        self.options = kwargs
        self.calls: list[dict[str, Any]] = []
        self.closed = False
        self.instances.append(self)

    async def post(
        self,
        url: str,
        *,
        headers: dict[str, str],
        json: dict[str, Any],
    ) -> httpx.Response:
        self.calls.append({"url": url, "headers": headers, "json": json})
        data = [
            {"index": index, "embedding": [float(index), 0.5, 1.0]}
            for index, _ in enumerate(json["input"])
        ]
        return httpx.Response(
            status_code=200,
            request=httpx.Request("POST", url),
            json={"data": data},
        )

    async def aclose(self) -> None:
        self.closed = True


async def test_openai_embedding_provider_reuses_one_bounded_http_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    RecordingEmbeddingClient.instances.clear()
    monkeypatch.setattr(
        "agrisense_api.rag.embeddings.httpx.AsyncClient",
        RecordingEmbeddingClient,
    )
    provider = OpenAIEmbeddingProvider(
        api_key=SecretStr("unit-test-placeholder"),
        model="text-embedding-test",
        dimensions=3,
        base_url="https://example.invalid/v1",
        timeout_seconds=7.0,
    )

    first = await provider.embed(["soil", "water"])
    second = await provider.embed(["season"])
    await provider.close()

    assert len(RecordingEmbeddingClient.instances) == 1
    client = RecordingEmbeddingClient.instances[0]
    assert len(client.calls) == 2
    assert first == [[0.0, 0.5, 1.0], [1.0, 0.5, 1.0]]
    assert second == [[0.0, 0.5, 1.0]]
    assert client.closed is True


async def test_app_lifespan_closes_the_shared_embedding_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    RecordingEmbeddingClient.instances.clear()
    monkeypatch.setattr(
        "agrisense_api.rag.embeddings.httpx.AsyncClient",
        RecordingEmbeddingClient,
    )
    app = create_app(
        Settings(
            app_env="test",
            database_url=None,
            database_url_direct=None,
            openai_api_key=SecretStr("unit-test-placeholder"),
        )
    )
    clients = list(RecordingEmbeddingClient.instances)

    async with app.router.lifespan_context(app):
        assert clients
        assert all(client.closed is False for client in clients)

    assert all(client.closed is True for client in clients)


class SharedFakeEmbeddingProvider:
    model = "shared-test-embedding"
    dimensions = 1536

    def __init__(self) -> None:
        self.close_calls = 0

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[0.0] * self.dimensions for _ in texts]

    async def close(self) -> None:
        self.close_calls += 1


class RecordingRetriever:
    provider: SharedFakeEmbeddingProvider | None = None

    def __init__(self, session: AsyncSession, provider: SharedFakeEmbeddingProvider) -> None:
        del session
        self.__class__.provider = provider

    async def retrieve(self, query: RagRetrievalQuery) -> list[RagRetrievalResult]:
        assert query.status == "validated"
        return []


async def test_agent_services_do_not_close_the_injected_shared_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = SharedFakeEmbeddingProvider()
    RecordingRetriever.provider = None
    monkeypatch.setattr(
        "agrisense_api.agent.services.PgvectorRetriever",
        RecordingRetriever,
    )
    services = RealAgentServices(
        session=cast(AsyncSession, object()),
        settings=Settings(
            app_env="test",
            database_url=None,
            database_url_direct=None,
            openai_api_key=None,
        ),
        location_service=cast(LocationSearchService, object()),
        embedding_provider=provider,
    )

    result = await services.retrieve_evidence(query="soil guidance")

    assert result == []
    assert RecordingRetriever.provider is provider
    assert provider.close_calls == 0
