from __future__ import annotations

from sqlalchemy.dialects import postgresql

from agrisense_api.rag.retrieval import build_retrieval_statement
from agrisense_api.rag.schemas import RagRetrievalQuery


def test_retrieval_statement_applies_crop_topic_status_and_top_k_filters() -> None:
    request = RagRetrievalQuery(
        query="fertilizer guidance",
        crop_id="mustard",
        topic="fertilizer",
        status="accepted_by_project_owner",
        top_k=3,
    )
    statement = build_retrieval_statement(request, [0.0] * 1536)
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": False},
        )
    )

    assert "rag_chunks.crop_id" in compiled
    assert "rag_chunks.topic" in compiled
    assert "rag_chunks.data_status" in compiled
    assert "rag_chunks.validation_status" in compiled
    assert "cosine_distance" in compiled
    assert statement._limit_clause is not None


def test_validated_status_includes_approved_and_limited_evidence() -> None:
    statement = build_retrieval_statement(
        RagRetrievalQuery(query="soil guidance", status="validated"),
        [0.0] * 1536,
    )
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": False},
        )
    )

    assert "accepted_by_project_owner" in statement.compile().params.values()
    assert "validated%" in statement.compile().params.values()
    assert "LIKE" in compiled
