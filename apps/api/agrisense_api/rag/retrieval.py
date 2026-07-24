from __future__ import annotations

from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.db.models.entities import RagChunk, RagDocument
from agrisense_api.rag.embeddings import EmbeddingProvider
from agrisense_api.rag.schemas import RagRetrievalQuery, RagRetrievalResult


def build_retrieval_statement(
    request: RagRetrievalQuery,
    query_embedding: list[float],
) -> Select[tuple[object, ...]]:
    distance = RagChunk.embedding.cosine_distance(query_embedding).label("cosine_distance")
    statement = (
        select(RagChunk, RagDocument, distance)
        .join(RagDocument, RagDocument.id == RagChunk.document_id)
        .where(RagChunk.embedding.is_not(None))
    )
    if request.crop_id is not None:
        statement = statement.where(RagChunk.crop_id == request.crop_id)
    if request.topic is not None:
        statement = statement.where(RagChunk.topic == request.topic)
    if request.status is not None:
        if request.status == "validated":
            statement = statement.where(
                or_(
                    RagChunk.data_status == "validated",
                    RagChunk.validation_status == "accepted_by_project_owner",
                    RagChunk.validation_status.like("validated%"),
                )
            )
        else:
            statement = statement.where(
                or_(
                    RagChunk.data_status == request.status,
                    RagChunk.validation_status == request.status,
                )
            )
    return statement.order_by(distance).limit(request.top_k)


class PgvectorRetriever:
    def __init__(self, session: AsyncSession, embedding_provider: EmbeddingProvider) -> None:
        self._session = session
        self._embedding_provider = embedding_provider

    async def retrieve(self, request: RagRetrievalQuery) -> list[RagRetrievalResult]:
        embeddings = await self._embedding_provider.embed([request.query])
        statement = build_retrieval_statement(request, embeddings[0])
        rows = await self._session.execute(statement)
        results: list[RagRetrievalResult] = []
        for chunk, document, distance in rows:
            metadata = dict(chunk.chunk_metadata)
            results.append(
                RagRetrievalResult(
                    chunk_id=str(chunk.external_chunk_id),
                    crop_id=str(chunk.crop_id),
                    crop=str(chunk.crop),
                    topic=str(chunk.topic),
                    content=chunk.content,
                    similarity_score=1.0 - float(distance),
                    source_ids=list(metadata.get("source_ids", [])),
                    source_title=str(metadata.get("source_title", document.title)),
                    organization=str(metadata.get("organization", document.organization)),
                    source_url=metadata.get("source_url", document.source_url),
                    source_location=metadata.get("source_location"),
                    source_year=metadata.get("source_year", document.publication_year),
                    data_status=str(chunk.data_status),
                    validation_status=str(chunk.validation_status),
                    calculator_source=bool(metadata.get("calculator_source", False)),
                    metadata=metadata,
                )
            )
        return results
