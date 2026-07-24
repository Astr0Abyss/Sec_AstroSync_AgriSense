from __future__ import annotations

from pathlib import Path

import pytest

from agrisense_api.rag.embeddings import FakeEmbeddingProvider
from agrisense_api.rag.handoff import (
    HandoffBundle,
    load_handoff,
    load_rag_chunks_file,
    load_source_references_file,
)
from agrisense_api.rag.ingestion import dry_run_stats

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
HANDOFF_ROOT = REPOSITORY_ROOT / "data" / "phase2_crop_handoff"


def test_validated_handoff_counts_and_source_boundaries() -> None:
    bundle = load_handoff(HANDOFF_ROOT)

    assert bundle.structured_core_records == 149
    assert bundle.structured_total_records == 188
    assert len(bundle.source_ids) == 27
    assert len(bundle.rag_chunks) == 42
    assert len({chunk.content for chunk in bundle.rag_chunks}) == 42
    assert {chunk.crop_id for chunk in bundle.rag_chunks} == {
        "aman-rice",
        "aus-rice",
        "boro-rice",
        "maize",
        "mustard",
        "potato",
        "wheat",
    }
    assert all(chunk.calculator_source is False for chunk in bundle.rag_chunks)


def test_blank_numeric_values_remain_null() -> None:
    bundle = load_handoff(HANDOFF_ROOT)
    rows = [row for table in bundle.tables for row in table.rows]
    nullable_numeric_values = [
        value
        for row in rows
        for key, value in row.items()
        if key in {"value", "value_min", "value_max"}
    ]

    assert any(value is None for value in nullable_numeric_values)
    assert None in nullable_numeric_values


def test_dry_run_is_non_mutating_and_reports_expected_counts() -> None:
    bundle = load_handoff(HANDOFF_ROOT)
    stats = dry_run_stats(
        bundle,
        embedding_model="text-embedding-3-large",
        embedding_dimensions=1536,
    )

    assert stats.dry_run is True
    assert stats.structured_core_records == 149
    assert stats.structured_total_records == 188
    assert stats.documents.input_rows == 16
    assert stats.chunks.input_rows == 42
    assert stats.embeddings_generated == 42
    assert stats.embedding_dimensions == 1536


def test_vector_only_delta_is_valid_and_skips_structured_tables() -> None:
    chunks = load_rag_chunks_file(
        REPOSITORY_ROOT / "data" / "rag" / "soil-evidence-supported-crops.jsonl"
    )
    source_references = load_source_references_file(
        REPOSITORY_ROOT / "data" / "rag" / "soil-evidence-source-manifest.csv"
    )
    bundle = HandoffBundle(
        tables=(),
        rag_chunks=chunks,
        source_ids=frozenset(source_references),
        source_references=source_references,
    )

    stats = dry_run_stats(
        bundle,
        embedding_model="text-embedding-3-large",
        embedding_dimensions=1536,
        vector_only=True,
    )

    assert len(chunks) == 7
    assert {chunk.topic for chunk in chunks} == {"soil"}
    assert {chunk.crop_id for chunk in chunks} == {
        "aman-rice",
        "aus-rice",
        "boro-rice",
        "maize",
        "mustard",
        "potato",
        "wheat",
    }
    assert stats.structured == {}
    assert stats.structured_core_records == 0
    assert stats.structured_total_records == 0
    assert stats.chunks.created == 7
    assert stats.embeddings_generated == 7
    assert len(source_references) == 8


@pytest.mark.asyncio
async def test_fake_embedding_fixture_is_deterministic_and_1536_dimensions() -> None:
    provider = FakeEmbeddingProvider(dimensions=1536)

    first, second = await provider.embed(["mustard fertilizer", "mustard fertilizer"])

    assert first == second
    assert len(first) == 1536
    assert provider.embedded_text_count == 2
