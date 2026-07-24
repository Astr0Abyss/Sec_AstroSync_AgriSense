from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Sequence
from typing import Any, cast
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.db.base import Base
from agrisense_api.db.models.entities import RagChunk, RagDocument
from agrisense_api.rag.embeddings import EmbeddingProvider
from agrisense_api.rag.handoff import HandoffBundle, LoadedTable, canonical_sha256, split_source_ids
from agrisense_api.rag.schemas import (
    DevelopmentVerification,
    RagIngestionStats,
    TableIngestionStats,
)


class IngestionConflictError(ValueError):
    pass


def dry_run_stats(
    bundle: HandoffBundle,
    *,
    embedding_model: str,
    embedding_dimensions: int,
    vector_only: bool = False,
) -> RagIngestionStats:
    structured = (
        {}
        if vector_only
        else {
            table.spec.table_name: TableIngestionStats(
                input_rows=len(table.rows),
                created=len(table.rows),
            )
            for table in bundle.tables
        }
    )
    document_count = len({chunk.source for chunk in bundle.rag_chunks})
    return RagIngestionStats(
        dry_run=True,
        structured=structured,
        structured_core_records=0 if vector_only else bundle.structured_core_records,
        structured_total_records=0 if vector_only else bundle.structured_total_records,
        documents=TableIngestionStats(input_rows=document_count, created=document_count),
        chunks=TableIngestionStats(
            input_rows=len(bundle.rag_chunks),
            created=len(bundle.rag_chunks),
        ),
        embeddings_generated=len(bundle.rag_chunks),
        embedding_model=embedding_model,
        embedding_dimensions=embedding_dimensions,
    )


async def _sync_structured_table(
    session: AsyncSession,
    table: LoadedTable,
) -> TableIngestionStats:
    model = table.spec.model
    model_any = cast(Any, model)
    id_column = getattr(model_any, table.spec.id_field)
    record_ids = [row[table.spec.id_field] for row in table.rows]
    existing_rows = await session.execute(
        select(id_column, model_any.content_sha256).where(id_column.in_(record_ids))
    )
    existing = {str(record_id): content_hash for record_id, content_hash in existing_rows}
    stats = TableIngestionStats(input_rows=len(table.rows))

    for row in table.rows:
        record_id = str(row[table.spec.id_field])
        previous_hash = existing.get(record_id)
        if previous_hash == row["content_sha256"]:
            stats.unchanged += 1
            continue
        statement = pg_insert(model).values(**row)
        excluded = statement.excluded
        update_values = {
            key: getattr(excluded, key)
            for key in row
            if key not in {table.spec.id_field, "created_at"}
        }
        if "updated_at" in model_any.__table__.columns:
            update_values["updated_at"] = func.now()
        statement = statement.on_conflict_do_update(
            index_elements=[table.spec.id_field],
            set_=update_values,
        )
        await session.execute(statement)
        if previous_hash is None:
            stats.created += 1
        else:
            stats.updated += 1
    return stats


def _resolved_sources(
    source_expression: str,
    source_references: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    return [
        source_references[source_id]
        for source_id in split_source_ids(source_expression)
        if source_id in source_references
    ]


def _document_values(
    chunk: Any,
    source_references: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    source_ids = split_source_ids(chunk.source)
    metadata = {
        "source_ids": source_ids,
        "resolved_sources": _resolved_sources(chunk.source, source_references),
        "source_location": chunk.source_location,
        "data_status": chunk.data_status,
        "validation_status": chunk.validation_status,
        "calculator_source": False,
    }
    hash_input = {
        "source_id": chunk.source,
        "title": chunk.source_title,
        "organization": chunk.organization,
        "source_url": chunk.source_url,
        "publication_year": chunk.source_year,
        "language": chunk.language,
        "source_metadata": metadata,
    }
    return {
        **hash_input,
        "content_sha256": canonical_sha256(hash_input),
        "source_metadata": metadata,
        "ingestion_status": "ready",
    }


async def _sync_documents(
    session: AsyncSession,
    bundle: HandoffBundle,
) -> tuple[TableIngestionStats, dict[str, RagDocument]]:
    grouped: dict[str, Any] = {}
    for chunk in bundle.rag_chunks:
        grouped.setdefault(chunk.source, chunk)
    existing_result = await session.scalars(
        select(RagDocument).where(RagDocument.source_id.in_(list(grouped)))
    )
    existing = {document.source_id: document for document in existing_result.all()}
    stats = TableIngestionStats(input_rows=len(grouped))

    for source_id, chunk in grouped.items():
        values = _document_values(chunk, bundle.source_references)
        document = existing.get(source_id)
        if document is None:
            document = RagDocument(id=uuid4(), **values)
            session.add(document)
            existing[source_id] = document
            stats.created += 1
        elif document.content_sha256 == values["content_sha256"]:
            stats.unchanged += 1
        else:
            for key, value in values.items():
                setattr(document, key, value)
            stats.updated += 1
    await session.flush()
    return stats, existing


def _chunk_metadata(
    chunk: Any,
    source_references: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    return {
        "chunk_id": chunk.chunk_id,
        "crop_id": chunk.crop_id,
        "crop": chunk.crop,
        "topic": chunk.topic,
        "season": chunk.season,
        "keywords": chunk.keywords,
        "source_ids": split_source_ids(chunk.source),
        "resolved_sources": _resolved_sources(chunk.source, source_references),
        "source_title": chunk.source_title,
        "organization": chunk.organization,
        "source_url": chunk.source_url,
        "source_location": chunk.source_location,
        "source_year": chunk.source_year,
        "data_status": chunk.data_status,
        "validation_status": chunk.validation_status,
        "calculator_source": False,
        "notes": chunk.notes,
    }


async def _sync_chunks(
    session: AsyncSession,
    bundle: HandoffBundle,
    documents: dict[str, RagDocument],
    embedding_provider: EmbeddingProvider,
    *,
    batch_size: int,
) -> tuple[TableIngestionStats, int]:
    incoming_ids = [chunk.chunk_id for chunk in bundle.rag_chunks]
    existing_result = await session.scalars(
        select(RagChunk).where(RagChunk.external_chunk_id.in_(incoming_ids))
    )
    existing = {
        chunk.external_chunk_id: chunk
        for chunk in existing_result.all()
        if chunk.external_chunk_id is not None
    }

    incoming_hashes = {
        chunk.chunk_id: hashlib.sha256(chunk.content.encode("utf-8")).hexdigest()
        for chunk in bundle.rag_chunks
    }
    hash_result = await session.execute(
        select(RagChunk.external_chunk_id, RagChunk.content_sha256).where(
            RagChunk.content_sha256.in_(list(incoming_hashes.values()))
        )
    )
    hash_owners = {content_hash: chunk_id for chunk_id, content_hash in hash_result}
    for chunk_id, content_hash in incoming_hashes.items():
        owner = hash_owners.get(content_hash)
        if owner is not None and owner != chunk_id:
            raise IngestionConflictError("A different chunk_id already owns the same content hash")

    grouped_indices: dict[str, int] = defaultdict(int)
    pending_embeddings: list[tuple[Any, RagChunk | None, dict[str, Any]]] = []
    stats = TableIngestionStats(input_rows=len(bundle.rag_chunks))
    for chunk in sorted(bundle.rag_chunks, key=lambda item: (item.source, item.chunk_id)):
        document = documents[chunk.source]
        chunk_index = grouped_indices[chunk.source]
        grouped_indices[chunk.source] += 1
        content_hash = incoming_hashes[chunk.chunk_id]
        metadata = _chunk_metadata(chunk, bundle.source_references)
        values: dict[str, Any] = {
            "document_id": document.id,
            "chunk_index": chunk_index,
            "content": chunk.content,
            "section_title": chunk.topic,
            "crop": chunk.crop,
            "crop_id": chunk.crop_id,
            "topic": chunk.topic,
            "season": chunk.season,
            "language": chunk.language,
            "data_status": chunk.data_status,
            "validation_status": chunk.validation_status,
            "chunk_metadata": metadata,
            "content_sha256": content_hash,
            "external_chunk_id": chunk.chunk_id,
        }
        model = existing.get(chunk.chunk_id)
        needs_embedding = (
            model is None
            or model.content_sha256 != content_hash
            or model.embedding is None
            or model.embedding_model != embedding_provider.model
            or model.embedding_dimensions != embedding_provider.dimensions
        )
        if model is not None and not needs_embedding:
            unchanged_metadata = all(getattr(model, key) == value for key, value in values.items())
            if unchanged_metadata:
                stats.unchanged += 1
                continue
            for key, value in values.items():
                setattr(model, key, value)
            stats.updated += 1
            continue
        pending_embeddings.append((chunk, model, values))

    embeddings_generated = 0
    for offset in range(0, len(pending_embeddings), batch_size):
        batch = pending_embeddings[offset : offset + batch_size]
        embeddings = await embedding_provider.embed([item[0].content for item in batch])
        embeddings_generated += len(embeddings)
        for (_, model, values), embedding in zip(batch, embeddings, strict=True):
            values["embedding"] = embedding
            values["embedding_model"] = embedding_provider.model
            values["embedding_dimensions"] = embedding_provider.dimensions
            if model is None:
                session.add(RagChunk(id=uuid4(), **values))
                stats.created += 1
            else:
                for key, value in values.items():
                    setattr(model, key, value)
                stats.updated += 1
    return stats, embeddings_generated


async def ingest_vectors(
    session: AsyncSession,
    bundle: HandoffBundle,
    embedding_provider: EmbeddingProvider,
    *,
    batch_size: int = 42,
) -> RagIngestionStats:
    """Synchronize only RAG documents/chunks and embed only content that needs it."""
    try:
        document_stats, documents = await _sync_documents(session, bundle)
        chunk_stats, embeddings_generated = await _sync_chunks(
            session,
            bundle,
            documents,
            embedding_provider,
            batch_size=batch_size,
        )
        await session.commit()
    except Exception:
        await session.rollback()
        raise

    return RagIngestionStats(
        dry_run=False,
        structured={},
        structured_core_records=0,
        structured_total_records=0,
        documents=document_stats,
        chunks=chunk_stats,
        embeddings_generated=embeddings_generated,
        embedding_model=embedding_provider.model,
        embedding_dimensions=embedding_provider.dimensions,
    )


async def ingest_bundle(
    session: AsyncSession,
    bundle: HandoffBundle,
    embedding_provider: EmbeddingProvider,
    *,
    batch_size: int = 42,
) -> RagIngestionStats:
    structured: dict[str, TableIngestionStats] = {}
    try:
        for table in bundle.tables:
            structured[table.spec.table_name] = await _sync_structured_table(session, table)
        document_stats, documents = await _sync_documents(session, bundle)
        chunk_stats, embeddings_generated = await _sync_chunks(
            session,
            bundle,
            documents,
            embedding_provider,
            batch_size=batch_size,
        )
        await session.commit()
    except Exception:
        await session.rollback()
        raise

    return RagIngestionStats(
        dry_run=False,
        structured=structured,
        structured_core_records=bundle.structured_core_records,
        structured_total_records=bundle.structured_total_records,
        documents=document_stats,
        chunks=chunk_stats,
        embeddings_generated=embeddings_generated,
        embedding_model=embedding_provider.model,
        embedding_dimensions=embedding_provider.dimensions,
    )


async def verify_development_data(
    session: AsyncSession,
    structured_models: Sequence[type[Base]],
) -> DevelopmentVerification:
    structured_counts: dict[str, int] = {}
    for model in structured_models:
        model_any = cast(Any, model)
        count = await session.scalar(select(func.count()).select_from(model))
        structured_counts[model_any.__tablename__] = int(count or 0)

    document_count = int(await session.scalar(select(func.count()).select_from(RagDocument)) or 0)
    chunk_count = int(await session.scalar(select(func.count()).select_from(RagChunk)) or 0)
    embedding_count = int(
        await session.scalar(
            select(func.count()).select_from(RagChunk).where(RagChunk.embedding.is_not(None))
        )
        or 0
    )
    dimensions_result = await session.scalars(
        select(func.vector_dims(RagChunk.embedding))
        .where(RagChunk.embedding.is_not(None))
        .distinct()
    )
    dimensions = sorted(int(value) for value in dimensions_result.all())
    core_names = {
        "crop_master",
        "crop_requirements",
        "crop_calendar",
        "fertilizer_schedule",
        "irrigation_schedule",
        "crop_costs",
        "expected_yields",
        "market_price_assumptions",
        "crop_financial_baselines",
    }
    return DevelopmentVerification(
        structured_counts=structured_counts,
        structured_core_records=sum(
            count for name, count in structured_counts.items() if name in core_names
        ),
        structured_total_records=sum(structured_counts.values()),
        document_count=document_count,
        chunk_count=chunk_count,
        embedding_count=embedding_count,
        embedding_dimensions=dimensions,
    )
