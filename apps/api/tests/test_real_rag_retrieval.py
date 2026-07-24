from __future__ import annotations

import os

import pytest
from sqlalchemy.engine import make_url

from agrisense_api.core.config import Settings
from agrisense_api.db.session import DatabaseManager
from agrisense_api.rag.embeddings import FakeEmbeddingProvider
from agrisense_api.rag.retrieval import PgvectorRetriever
from agrisense_api.rag.schemas import RagRetrievalQuery


@pytest.mark.integration
async def test_neon_pgvector_returns_filtered_citation_metadata() -> None:
    raw_url = os.getenv("DATABASE_URL")
    if not raw_url:
        pytest.skip("DATABASE_URL is not configured")
    if not (make_url(raw_url).host or "").lower().endswith(".neon.tech"):
        pytest.skip("DATABASE_URL is not an approved Neon target")

    database = DatabaseManager(Settings(app_env="development"))
    provider = FakeEmbeddingProvider(dimensions=1536)
    try:
        async with database.session() as session:
            results = await PgvectorRetriever(session, provider).retrieve(
                RagRetrievalQuery(
                    query="wheat fertilizer and irrigation guidance",
                    crop_id="wheat",
                    status="accepted_by_project_owner",
                    top_k=3,
                )
            )
    finally:
        await database.dispose()

    assert results
    assert all(result.crop_id == "wheat" for result in results)
    assert all(result.source_ids for result in results)
    assert all(result.source_title and result.organization for result in results)
    assert all(result.content for result in results)
