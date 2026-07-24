from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import Depends, Request, status
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from pydantic import SecretStr

from agrisense_api.core.config import Settings
from agrisense_api.core.errors import APIError


def postgres_checkpoint_connection_string(value: SecretStr) -> str:
    """Return a psycopg connection string without ever formatting it into logs."""
    raw = value.get_secret_value()
    return raw.replace("postgresql+psycopg://", "postgresql://", 1)


async def setup_postgres_checkpointer(settings: Settings) -> None:
    """Idempotently create only the official LangGraph checkpoint tables."""
    if settings.database_url_direct is None:
        raise ValueError("DATABASE_URL_DIRECT is required for checkpointer setup.")
    connection_string = postgres_checkpoint_connection_string(settings.database_url_direct)
    async with AsyncPostgresSaver.from_conn_string(connection_string) as saver:
        await saver.setup()


async def get_graph_checkpointer(
    request: Request,
) -> AsyncIterator[BaseCheckpointSaver[Any]]:
    settings: Settings = request.app.state.settings
    if settings.database_url is None:
        raise APIError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="CHECKPOINTER_UNAVAILABLE",
            message="Graph checkpointing is not configured.",
            retryable=True,
        )
    connection_string = postgres_checkpoint_connection_string(settings.database_url)
    async with AsyncPostgresSaver.from_conn_string(connection_string) as saver:
        yield saver


GraphCheckpointerDependency = Annotated[
    BaseCheckpointSaver[Any],
    Depends(get_graph_checkpointer),
]
