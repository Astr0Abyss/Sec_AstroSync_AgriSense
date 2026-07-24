from __future__ import annotations

from uuid import uuid4

import pytest

from agrisense_api.memory.repository import InMemoryMemoryRepository


@pytest.mark.asyncio
async def test_memory_facts_are_isolated_by_both_user_and_farm() -> None:
    repository = InMemoryMemoryRepository()
    first_user = uuid4()
    second_user = uuid4()
    first_farm = uuid4()
    second_farm = uuid4()

    await repository.upsert_confirmed_fact(
        user_id=first_user,
        farm_id=first_farm,
        key="soil_type",
        value={"value": "loam"},
    )
    await repository.upsert_confirmed_fact(
        user_id=second_user,
        farm_id=second_farm,
        key="soil_type",
        value={"value": "clay"},
    )

    first_scope = await repository.list_confirmed_facts(
        user_id=first_user,
        farm_id=first_farm,
    )
    cross_user_scope = await repository.list_confirmed_facts(
        user_id=second_user,
        farm_id=first_farm,
    )
    cross_farm_scope = await repository.list_confirmed_facts(
        user_id=first_user,
        farm_id=second_farm,
    )

    assert [record.value for record in first_scope] == [{"value": "loam"}]
    assert cross_user_scope == []
    assert cross_farm_scope == []


@pytest.mark.asyncio
async def test_conversation_summaries_are_versioned_and_isolated() -> None:
    repository = InMemoryMemoryRepository()
    first_conversation = uuid4()
    second_conversation = uuid4()

    first = await repository.save_summary(
        conversation_id=first_conversation,
        summary="First intake summary",
    )
    second = await repository.save_summary(
        conversation_id=first_conversation,
        summary="Updated intake summary",
    )
    other = await repository.save_summary(
        conversation_id=second_conversation,
        summary="Separate farmer",
    )

    assert first.version == 1
    assert second.version == 2
    assert other.version == 1
    assert await repository.get_latest_summary(first_conversation) == second
    assert await repository.get_latest_summary(second_conversation) == other
