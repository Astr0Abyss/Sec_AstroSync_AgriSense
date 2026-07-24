from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Request, status
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from agrisense_api.core.config import Settings
from agrisense_api.core.errors import APIError


class DatabaseConfigurationError(ValueError):
    """A safe configuration error that never includes the database URL."""


def normalize_database_url(raw_url: str) -> URL:
    """Return a psycopg 3 SQLAlchemy URL while preserving Neon query options."""
    try:
        url = make_url(raw_url)
    except ArgumentError:
        raise DatabaseConfigurationError("DATABASE_URL is not a valid SQLAlchemy URL") from None

    driver = url.drivername.lower()
    if driver in {"postgres", "postgresql"}:
        return url.set(drivername="postgresql+psycopg")
    if driver == "postgresql+psycopg":
        return url
    raise DatabaseConfigurationError(
        "DATABASE_URL must use a PostgreSQL URL compatible with psycopg 3"
    )


class DatabaseManager:
    def __init__(self, settings: Settings) -> None:
        self.engine: AsyncEngine | None = None
        self.session_factory: async_sessionmaker[AsyncSession] | None = None
        self.configuration_error: str | None = None

        if settings.database_url is None:
            return

        try:
            url = normalize_database_url(settings.database_url.get_secret_value())
            self.engine = create_async_engine(
                url,
                echo=False,
                hide_parameters=True,
                pool_pre_ping=True,
                pool_size=settings.db_pool_min_size,
                max_overflow=settings.db_pool_max_size - settings.db_pool_min_size,
                pool_timeout=settings.db_pool_timeout_seconds,
                pool_recycle=settings.db_pool_recycle_seconds,
                connect_args={"connect_timeout": settings.db_connect_timeout_seconds},
            )
            self.session_factory = async_sessionmaker(
                bind=self.engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autoflush=False,
            )
        except (ArgumentError, DatabaseConfigurationError, TypeError, ValueError):
            self.configuration_error = "invalid_database_url"
            self.engine = None
            self.session_factory = None

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        if self.session_factory is None:
            raise APIError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="DATABASE_UNAVAILABLE",
                message="Database access is not configured.",
                retryable=True,
            )
        async with self.session_factory() as session:
            yield session

    async def dispose(self) -> None:
        if self.engine is not None:
            await self.engine.dispose()


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    database: DatabaseManager = request.app.state.database
    async with database.session() as session:
        yield session
