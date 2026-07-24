"""Bounded Phase 3 ingestion, verification, and retrieval commands."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import NoReturn

from sqlalchemy.engine import make_url

from agrisense_api.core.config import Settings
from agrisense_api.db.session import DatabaseManager
from agrisense_api.rag.embeddings import FakeEmbeddingProvider, OpenAIEmbeddingProvider
from agrisense_api.rag.handoff import (
    TABLE_SPECS,
    HandoffBundle,
    load_handoff,
    load_rag_chunks_file,
    load_source_references_file,
    split_source_ids,
)
from agrisense_api.rag.ingestion import (
    dry_run_stats,
    ingest_bundle,
    ingest_vectors,
    verify_development_data,
)
from agrisense_api.rag.retrieval import PgvectorRetriever
from agrisense_api.rag.schemas import RagRetrievalQuery


def _fail(message: str) -> NoReturn:
    raise SystemExit(message)


def _require_development_database(settings: Settings) -> DatabaseManager:
    if settings.app_env != "development":
        _fail("Phase 3 database commands require APP_ENV=development.")
    if settings.database_url is None:
        _fail("DATABASE_URL is required.")
    try:
        host = make_url(settings.database_url.get_secret_value()).host or ""
    except Exception:
        _fail("DATABASE_URL is invalid.")
    if not host.lower().endswith(".neon.tech"):
        _fail("DATABASE_URL must target an approved Neon development database.")

    database = DatabaseManager(settings)
    if database.session_factory is None:
        _fail("DATABASE_URL could not initialize the async database client.")
    return database


def _embedding_provider(
    settings: Settings,
    *,
    fake: bool,
) -> FakeEmbeddingProvider | OpenAIEmbeddingProvider:
    if fake:
        return FakeEmbeddingProvider(
            model="fake-text-embedding-3-large",
            dimensions=settings.openai_embedding_dimensions,
        )
    if settings.openai_api_key is None:
        _fail("OPENAI_API_KEY is required for real embeddings.")
    return OpenAIEmbeddingProvider(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        model=settings.openai_embedding_model,
        dimensions=settings.openai_embedding_dimensions,
    )


async def _ingest(args: argparse.Namespace) -> None:
    settings = Settings()
    bundle = load_handoff(args.handoff_root.resolve())
    if args.dry_run:
        output = dry_run_stats(
            bundle,
            embedding_model=settings.openai_embedding_model,
            embedding_dimensions=settings.openai_embedding_dimensions,
        )
        print(output.model_dump_json(indent=2))
        return

    database = _require_development_database(settings)
    provider = _embedding_provider(settings, fake=args.fake_embeddings)
    try:
        async with database.session() as session:
            output = await ingest_bundle(
                session,
                bundle,
                provider,
                batch_size=settings.rag_ingestion_batch_size,
            )
        print(output.model_dump_json(indent=2))
    finally:
        await provider.close()
        await database.dispose()


async def _ingest_vectors(args: argparse.Namespace) -> None:
    settings = Settings()
    chunks = load_rag_chunks_file(args.chunks_file.resolve())
    source_references = load_source_references_file(args.source_manifest.resolve())
    source_ids = frozenset(
        source_id for chunk in chunks for source_id in split_source_ids(chunk.source)
    )
    unresolved = source_ids - source_references.keys()
    if unresolved:
        _fail(f"Source manifest does not resolve chunk source IDs: {sorted(unresolved)}")
    bundle = HandoffBundle(
        tables=(),
        rag_chunks=chunks,
        source_ids=source_ids,
        source_references=source_references,
    )
    if args.dry_run:
        output = dry_run_stats(
            bundle,
            embedding_model=settings.openai_embedding_model,
            embedding_dimensions=settings.openai_embedding_dimensions,
            vector_only=True,
        )
        print(output.model_dump_json(indent=2))
        return

    database = _require_development_database(settings)
    provider = _embedding_provider(settings, fake=args.fake_embeddings)
    try:
        async with database.session() as session:
            output = await ingest_vectors(
                session,
                bundle,
                provider,
                batch_size=settings.rag_ingestion_batch_size,
            )
        print(output.model_dump_json(indent=2))
    finally:
        await provider.close()
        await database.dispose()


async def _verify(_: argparse.Namespace) -> None:
    settings = Settings()
    database = _require_development_database(settings)
    try:
        async with database.session() as session:
            output = await verify_development_data(
                session,
                [spec.model for spec in TABLE_SPECS],
            )
        print(output.model_dump_json(indent=2))
    finally:
        await database.dispose()


async def _retrieve(args: argparse.Namespace) -> None:
    settings = Settings()
    database = _require_development_database(settings)
    provider = _embedding_provider(settings, fake=args.fake_embeddings)
    request = RagRetrievalQuery(
        query=args.query,
        crop_id=args.crop_id,
        topic=args.topic,
        status=args.status,
        top_k=args.top_k,
    )
    try:
        async with database.session() as session:
            results = await PgvectorRetriever(session, provider).retrieve(request)
        print(
            json.dumps(
                [result.model_dump(mode="json") for result in results],
                ensure_ascii=False,
                indent=2,
            )
        )
    finally:
        await provider.close()
        await database.dispose()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest_parser = subparsers.add_parser("ingest")
    ingest_parser.add_argument(
        "--handoff-root",
        type=Path,
        default=Path("data/phase2_crop_handoff"),
    )
    ingest_parser.add_argument("--dry-run", action="store_true")
    ingest_parser.add_argument("--fake-embeddings", action="store_true", help=argparse.SUPPRESS)
    ingest_parser.set_defaults(handler=_ingest)

    vector_parser = subparsers.add_parser(
        "ingest-vectors",
        help="Incrementally ingest only RAG documents, chunks, and required embeddings.",
    )
    vector_parser.add_argument("--chunks-file", type=Path, required=True)
    vector_parser.add_argument("--source-manifest", type=Path, required=True)
    vector_parser.add_argument("--dry-run", action="store_true")
    vector_parser.add_argument("--fake-embeddings", action="store_true", help=argparse.SUPPRESS)
    vector_parser.set_defaults(handler=_ingest_vectors)

    verify_parser = subparsers.add_parser("verify")
    verify_parser.set_defaults(handler=_verify)

    retrieve_parser = subparsers.add_parser("retrieve")
    retrieve_parser.add_argument("--query", required=True)
    retrieve_parser.add_argument("--crop-id")
    retrieve_parser.add_argument("--topic")
    retrieve_parser.add_argument("--status")
    retrieve_parser.add_argument("--top-k", type=int, default=5)
    retrieve_parser.add_argument("--fake-embeddings", action="store_true", help=argparse.SUPPRESS)
    retrieve_parser.set_defaults(handler=_retrieve)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if sys.platform == "win32":
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            runner.run(args.handler(args))
    else:
        asyncio.run(args.handler(args))


if __name__ == "__main__":
    main()
