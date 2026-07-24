from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.engine import make_url

from agrisense_api.core.config import Settings
from agrisense_api.db.session import DatabaseManager
from agrisense_api.rag.embeddings import FakeEmbeddingProvider, OpenAIEmbeddingProvider
from agrisense_api.rag.retrieval import PgvectorRetriever
from agrisense_api.rag.schemas import RagRetrievalQuery


def _approved_neon_settings() -> Settings:
    raw_url = os.getenv("DATABASE_URL")
    if not raw_url:
        pytest.skip("DATABASE_URL is not configured")
    if not (make_url(raw_url).host or "").lower().endswith(".neon.tech"):
        pytest.skip("DATABASE_URL is not an approved Neon target")
    return Settings(app_env="development")


@pytest.mark.integration
async def test_neon_pgvector_returns_filtered_citation_metadata() -> None:
    database = DatabaseManager(_approved_neon_settings())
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


@pytest.mark.integration
async def test_real_neon_semantic_retrieval_passes_twenty_case_evaluation() -> None:
    settings = _approved_neon_settings()
    if settings.openai_api_key is None:
        pytest.skip("OPENAI_API_KEY is not configured")

    cases_path = Path(__file__).parent / "fixtures" / "rag_evaluation_cases.json"
    cases: list[dict[str, Any]] = json.loads(cases_path.read_text(encoding="utf-8"))
    assert len(cases) == 20

    database = DatabaseManager(settings)
    provider = OpenAIEmbeddingProvider(
        api_key=settings.openai_api_key,
        model=settings.openai_embedding_model,
        dimensions=settings.openai_embedding_dimensions,
        base_url=settings.openai_base_url,
        timeout_seconds=settings.http_read_timeout_seconds,
    )
    passed: list[str] = []
    try:
        async with database.session() as session:
            retriever = PgvectorRetriever(session, provider)
            for case in cases:
                results = await retriever.retrieve(
                    RagRetrievalQuery(
                        query=case["query"],
                        crop_id=case["crop_id"],
                        topic=case["topic"],
                        status="accepted_by_project_owner",
                        top_k=1,
                    )
                )
                if (
                    results
                    and results[0].chunk_id == case["expected_chunk_id"]
                    and results[0].similarity_score >= settings.rag_min_similarity
                    and results[0].source_ids
                    and results[0].source_title
                    and results[0].organization
                    and results[0].calculator_source is False
                ):
                    passed.append(case["expected_chunk_id"])
    finally:
        await provider.close()
        await database.dispose()

    assert len(passed) == len(cases)
