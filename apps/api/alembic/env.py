"""Alembic environment using the direct Neon connection only."""

from __future__ import annotations

import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import URL, Connection, make_url
from sqlalchemy.ext.asyncio import async_engine_from_config

from agrisense_api.core.config import Settings
from agrisense_api.db import models as _models  # noqa: F401
from agrisense_api.db.base import Base
from alembic import context

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _direct_database_url() -> URL:
    """Return a validated async SQLAlchemy URL without logging its value."""

    configured_url = Settings().database_url_direct
    if configured_url is None:
        raise RuntimeError("DATABASE_URL_DIRECT is required for Alembic")
    raw_url = configured_url.get_secret_value()

    try:
        url = make_url(raw_url)
    except Exception:
        raise RuntimeError("DATABASE_URL_DIRECT is not a valid SQLAlchemy URL") from None

    driver = url.drivername.lower()
    if driver in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql+psycopg")
    elif driver != "postgresql+psycopg":
        raise RuntimeError("DATABASE_URL_DIRECT must use PostgreSQL with psycopg 3")

    return url


def run_migrations_offline() -> None:
    """Render SQL without opening a connection."""

    context.configure(
        url=_direct_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_server_default=True,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def _run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_server_default=True,
        compare_type=True,
        transaction_per_migration=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def _run_async_migrations() -> None:
    section = config.get_section(config.config_ini_section) or {}
    section["sqlalchemy.url"] = _direct_database_url()

    connectable = async_engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        hide_parameters=True,
    )

    try:
        async with connectable.connect() as connection:
            await connection.run_sync(_run_migrations)
    finally:
        await connectable.dispose()


def run_migrations_online() -> None:
    if os.name == "nt":
        # psycopg async is incompatible with Windows' default Proactor loop.
        # Keep this runner local so application event-loop policy is unchanged.
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            runner.run(_run_async_migrations())
        return

    asyncio.run(_run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
