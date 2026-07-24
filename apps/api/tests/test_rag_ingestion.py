from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any
from uuid import uuid4

from agrisense_api.db.models.entities import RagChunk, RagDocument
from agrisense_api.rag.embeddings import FakeEmbeddingProvider
from agrisense_api.rag.handoff import (
    HandoffBundle,
    load_rag_chunks_file,
    load_source_references_file,
)
from agrisense_api.rag.ingestion import _sync_chunks

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class _ScalarRows:
    def __init__(self, rows: list[RagChunk]) -> None:
        self._rows = rows

    def all(self) -> list[RagChunk]:
        return self._rows


class _ChunkSession:
    def __init__(self, existing: RagChunk) -> None:
        self._existing = existing

    async def scalars(self, _statement: object) -> _ScalarRows:
        return _ScalarRows([self._existing])

    async def execute(self, _statement: object) -> list[tuple[str | None, str]]:
        return [(self._existing.external_chunk_id, self._existing.content_sha256)]

    def add(self, _model: object) -> None:
        raise AssertionError("metadata-only updates must not add a new chunk")


async def test_metadata_only_update_does_not_regenerate_embedding() -> None:
    chunk = load_rag_chunks_file(
        REPOSITORY_ROOT / "data" / "rag" / "soil-evidence-supported-crops.jsonl"
    )[0]
    source_references = load_source_references_file(
        REPOSITORY_ROOT / "data" / "rag" / "soil-evidence-source-manifest.csv"
    )
    document_id = uuid4()
    document = RagDocument(
        id=document_id,
        source_id=chunk.source,
        title=chunk.source_title,
        organization=chunk.organization,
        source_url=chunk.source_url,
        publication_year=chunk.source_year,
        language=chunk.language,
        content_sha256="document-hash",
        source_metadata={},
        ingestion_status="ready",
    )
    content_hash = hashlib.sha256(chunk.content.encode("utf-8")).hexdigest()
    existing = RagChunk(
        id=uuid4(),
        external_chunk_id=chunk.chunk_id,
        document_id=document_id,
        chunk_index=0,
        content=chunk.content,
        section_title=chunk.topic,
        crop=chunk.crop,
        crop_id=chunk.crop_id,
        topic=chunk.topic,
        season=chunk.season,
        language=chunk.language,
        data_status=chunk.data_status,
        validation_status="outdated",
        chunk_metadata={},
        content_sha256=content_hash,
        embedding=[0.0] * 1536,
        embedding_model="text-embedding-3-large",
        embedding_dimensions=1536,
    )
    session: Any = _ChunkSession(existing)
    provider = FakeEmbeddingProvider(
        model="text-embedding-3-large",
        dimensions=1536,
    )
    bundle = HandoffBundle(
        tables=(),
        rag_chunks=[chunk],
        source_ids=frozenset(source_references),
        source_references=source_references,
    )

    stats, embeddings_generated = await _sync_chunks(
        session,
        bundle,
        {chunk.source: document},
        provider,
        batch_size=42,
    )

    assert stats.updated == 1
    assert stats.created == 0
    assert stats.unchanged == 0
    assert embeddings_generated == 0
    assert provider.call_count == 0
    assert existing.validation_status == chunk.validation_status
    assert existing.chunk_metadata["chunk_id"] == chunk.chunk_id
    assert len(existing.chunk_metadata["resolved_sources"]) == 2
