from __future__ import annotations

from datetime import date
from typing import Any
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.agent.context import (
    SqlConversationContextRepository,
    _anchored_planting_window,
    long_term_memory_enabled,
)
from agrisense_api.agent.state import AgriSenseState
from agrisense_api.db.models.entities import Conversation, Farm, FarmProfile, User


class RecordingMemoryRepository:
    def __init__(self) -> None:
        self.facts: list[dict[str, Any]] = []
        self.summaries: list[dict[str, Any]] = []

    async def upsert_confirmed_fact(self, **kwargs: Any) -> None:
        self.facts.append(kwargs)

    async def save_summary(self, **kwargs: Any) -> None:
        self.summaries.append(kwargs)


def _completed_state(
    *,
    conversation_id: UUID,
    user_id: UUID,
    farm_id: UUID,
) -> AgriSenseState:
    return {
        "conversation_id": str(conversation_id),
        "user_id": str(user_id),
        "farm_id": str(farm_id),
        "run_id": str(uuid4()),
        "message": "Use my confirmed farm details.",
        "language": "en",
        "intake": {
            "location": "Mymensingh Sadar, Mymensingh",
            "farm_size": {"value": 2, "unit": "acre"},
            "soil_type": "clay loam",
            "water_availability": "reliable tube well",
            "budget": 75000,
            "target_season": "Rabi",
        },
        "missing_fields": [],
        "selected_crop_id": "wheat",
        "final_response": {"message": "Completed farmer plan."},
    }


async def _persist_profile_for_subject(
    external_subject: str | None,
) -> RecordingMemoryRepository:
    conversation_id = uuid4()
    user_id = uuid4()
    farm_id = uuid4()
    conversation = Conversation(
        id=conversation_id,
        user_id=user_id,
        farm_id=farm_id,
        status="active",
        language="en",
        current_stage="intake",
    )
    farm = Farm(id=farm_id, user_id=user_id, name="Test farm")
    user = User(id=user_id, external_subject=external_subject)
    profile = FarmProfile(id=uuid4(), farm_id=farm_id)

    session = AsyncMock(spec=AsyncSession)
    session.add = Mock()

    async def get_entity(model: type[Any], _: UUID) -> object | None:
        return {
            Conversation: conversation,
            Farm: farm,
            User: user,
        }.get(model)

    session.get.side_effect = get_entity
    session.scalar.side_effect = [profile, None, None]
    memory = RecordingMemoryRepository()
    repository = SqlConversationContextRepository(session)
    repository._memory = memory  # noqa: SLF001 - verifies the persistence policy boundary.

    await repository._persist_profile_and_messages(  # noqa: SLF001
        _completed_state(
            conversation_id=conversation_id,
            user_id=user_id,
            farm_id=farm_id,
        ),
        completed=True,
    )
    return memory


def test_long_term_memory_gate_requires_account_subject() -> None:
    assert not long_term_memory_enabled(None)
    assert not long_term_memory_enabled("anonymous:farmer-session")
    assert not long_term_memory_enabled("ANONYMOUS:farmer-session")
    assert long_term_memory_enabled("account:farmer-123")


def test_planting_window_year_is_not_invented() -> None:
    assert _anchored_planting_window("11-15", "12-15", None) == (None, None)


def test_planting_window_uses_confirmed_planting_year() -> None:
    assert _anchored_planting_window(
        "11-15",
        "02-15",
        date(2026, 12, 1),
    ) == (date(2026, 11, 15), date(2027, 2, 15))


@pytest.mark.asyncio
async def test_anonymous_conversation_skips_long_term_memory() -> None:
    memory = await _persist_profile_for_subject(f"anonymous:{uuid4()}")

    assert memory.facts == []
    assert memory.summaries == []


@pytest.mark.asyncio
async def test_authenticated_conversation_persists_long_term_memory() -> None:
    memory = await _persist_profile_for_subject("account:farmer-123")

    assert {fact["key"] for fact in memory.facts} == {
        "location",
        "farm_size",
        "soil_type",
        "water_availability",
        "budget",
        "target_season",
        "selected_crop_id",
    }
    assert len(memory.summaries) == 1
