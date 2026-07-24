from __future__ import annotations

import operator
import os
from typing import Annotated, TypedDict
from uuid import uuid4

import pytest
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.engine import make_url

from agrisense_api.agent.checkpoint import (
    postgres_checkpoint_connection_string,
    setup_postgres_checkpointer,
)
from agrisense_api.core.config import Settings


class CheckpointState(TypedDict):
    values: Annotated[list[int], operator.add]


@pytest.mark.integration
async def test_neon_postgres_checkpoint_resumes_same_conversation_thread() -> None:
    runtime_url = os.getenv("DATABASE_URL")
    direct_url = os.getenv("DATABASE_URL_DIRECT")
    if not runtime_url or not direct_url:
        pytest.skip("Neon development checkpoint URLs are not configured")
    if not all(
        (make_url(value).host or "").lower().endswith(".neon.tech")
        for value in (runtime_url, direct_url)
    ):
        pytest.skip("Checkpoint test is restricted to approved Neon targets")

    settings = Settings(app_env="development")
    await setup_postgres_checkpointer(settings)
    assert settings.database_url is not None
    thread_id = str(uuid4())

    async with AsyncPostgresSaver.from_conn_string(
        postgres_checkpoint_connection_string(settings.database_url)
    ) as saver:
        builder = StateGraph(CheckpointState)
        builder.add_node("preserve", lambda state: {})
        builder.add_edge(START, "preserve")
        builder.add_edge("preserve", END)
        graph = builder.compile(checkpointer=saver)
        config = {"configurable": {"thread_id": thread_id}}
        try:
            first = await graph.ainvoke({"values": [1]}, config=config)
            second = await graph.ainvoke({"values": [2]}, config=config)
        finally:
            await saver.adelete_thread(thread_id)

    assert first["values"] == [1]
    assert second["values"] == [1, 2]
