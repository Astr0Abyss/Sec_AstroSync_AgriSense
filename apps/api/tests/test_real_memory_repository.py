from __future__ import annotations

import os
from uuid import uuid4

import pytest
from sqlalchemy import delete
from sqlalchemy.engine import make_url

from agrisense_api.core.config import Settings
from agrisense_api.db.models.entities import Conversation, Farm, User
from agrisense_api.db.session import DatabaseManager
from agrisense_api.memory.repository import SqlMemoryRepository


@pytest.mark.integration
async def test_sql_memory_repository_isolates_development_scopes() -> None:
    raw_url = os.getenv("DATABASE_URL")
    if not raw_url:
        pytest.skip("DATABASE_URL is not configured")
    if not (make_url(raw_url).host or "").lower().endswith(".neon.tech"):
        pytest.skip("DATABASE_URL is not an approved Neon target")

    settings = Settings(app_env="development")
    database = DatabaseManager(settings)
    assert database.session_factory is not None

    first_user_id, second_user_id = uuid4(), uuid4()
    first_farm_id, second_farm_id = uuid4(), uuid4()
    first_conversation_id, second_conversation_id = uuid4(), uuid4()
    try:
        async with database.session() as session:
            session.add_all(
                [
                    User(id=first_user_id, external_subject=f"phase3-test-{first_user_id}"),
                    User(id=second_user_id, external_subject=f"phase3-test-{second_user_id}"),
                ]
            )
            await session.flush()
            session.add_all(
                [
                    Farm(id=first_farm_id, user_id=first_user_id, name="Phase 3 test farm"),
                    Farm(id=second_farm_id, user_id=second_user_id, name="Phase 3 test farm"),
                ]
            )
            await session.flush()
            session.add_all(
                [
                    Conversation(
                        id=first_conversation_id,
                        user_id=first_user_id,
                        farm_id=first_farm_id,
                    ),
                    Conversation(
                        id=second_conversation_id,
                        user_id=second_user_id,
                        farm_id=second_farm_id,
                    ),
                ]
            )
            await session.commit()

            repository = SqlMemoryRepository(session)
            await repository.upsert_confirmed_fact(
                user_id=first_user_id,
                farm_id=first_farm_id,
                key="soil_type",
                value={"value": "loam"},
            )
            await repository.upsert_confirmed_fact(
                user_id=second_user_id,
                farm_id=second_farm_id,
                key="soil_type",
                value={"value": "clay"},
            )
            await repository.save_summary(
                conversation_id=first_conversation_id,
                summary="First development test summary",
            )
            await repository.save_summary(
                conversation_id=second_conversation_id,
                summary="Second development test summary",
            )

            first_scope = await repository.list_confirmed_facts(
                user_id=first_user_id,
                farm_id=first_farm_id,
            )
            cross_scope = await repository.list_confirmed_facts(
                user_id=first_user_id,
                farm_id=second_farm_id,
            )
            first_summary = await repository.get_latest_summary(first_conversation_id)
            second_summary = await repository.get_latest_summary(second_conversation_id)

            assert [record.value for record in first_scope] == [{"value": "loam"}]
            assert cross_scope == []
            assert first_summary is not None
            assert second_summary is not None
            assert first_summary.summary != second_summary.summary
    finally:
        async with database.session() as cleanup_session:
            await cleanup_session.execute(
                delete(User).where(User.id.in_([first_user_id, second_user_id]))
            )
            await cleanup_session.commit()
        await database.dispose()
