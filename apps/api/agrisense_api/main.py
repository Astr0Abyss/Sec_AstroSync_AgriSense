from __future__ import annotations

import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agrisense_api.agent.model_routing import build_model_router
from agrisense_api.api.router import api_router
from agrisense_api.api.routes.health import router as health_router
from agrisense_api.core.config import Settings, get_settings
from agrisense_api.core.errors import register_error_handlers
from agrisense_api.core.logging import configure_logging
from agrisense_api.core.middleware import RequestIDMiddleware
from agrisense_api.db.session import DatabaseManager
from agrisense_api.rag.embeddings import OpenAIEmbeddingProvider
from agrisense_api.services.location import LocationSearchService

if sys.platform == "win32":
    # psycopg async requires selector-based socket readiness on Windows.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def create_app(settings: Settings | None = None) -> FastAPI:
    application_settings = settings or get_settings()
    configure_logging(application_settings.log_level)
    database = DatabaseManager(application_settings)
    location_search_service = LocationSearchService(application_settings)
    model_router = build_model_router(application_settings)
    embedding_provider: OpenAIEmbeddingProvider | None = (
        OpenAIEmbeddingProvider(
            api_key=application_settings.openai_api_key,
            model=application_settings.openai_embedding_model,
            dimensions=application_settings.openai_embedding_dimensions,
            base_url=application_settings.openai_base_url,
            timeout_seconds=application_settings.http_read_timeout_seconds,
        )
        if application_settings.openai_api_key is not None
        else None
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            try:
                await model_router.aclose()
            finally:
                try:
                    if embedding_provider is not None:
                        await embedding_provider.close()
                finally:
                    await database.dispose()

    application = FastAPI(
        title=application_settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.settings = application_settings
    application.state.database = database
    application.state.location_search_service = location_search_service
    application.state.model_router = model_router
    application.state.embedding_provider = embedding_provider

    register_error_handlers(application)
    application.include_router(health_router)
    application.include_router(api_router, prefix=application_settings.api_v1_prefix)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(application_settings.allowed_cors_origins),
        allow_credentials=application_settings.cors_allow_credentials,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=[
            "Accept",
            "Authorization",
            "Content-Type",
            "Last-Event-ID",
            "X-Request-ID",
        ],
        expose_headers=["X-Request-ID"],
    )
    application.add_middleware(RequestIDMiddleware)
    return application


app = create_app()
