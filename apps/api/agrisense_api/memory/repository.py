from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.db.models.entities import ConversationSummary, MemoryFact


@dataclass(frozen=True)
class ConversationSummaryRecord:
    id: UUID
    conversation_id: UUID
    through_message_id: UUID | None
    summary: str
    token_count: int | None
    version: int
    created_at: datetime


@dataclass(frozen=True)
class MemoryFactRecord:
    id: UUID
    user_id: UUID
    farm_id: UUID
    key: str
    value: dict[str, Any]
    value_text: str | None
    confirmation_status: str
    source_message_id: UUID | None
    last_confirmed_at: datetime | None


class MemoryRepository(Protocol):
    async def get_latest_summary(
        self, conversation_id: UUID
    ) -> ConversationSummaryRecord | None: ...

    async def save_summary(
        self,
        *,
        conversation_id: UUID,
        summary: str,
        through_message_id: UUID | None = None,
        token_count: int | None = None,
    ) -> ConversationSummaryRecord: ...

    async def list_confirmed_facts(
        self, *, user_id: UUID, farm_id: UUID
    ) -> Sequence[MemoryFactRecord]: ...

    async def upsert_confirmed_fact(
        self,
        *,
        user_id: UUID,
        farm_id: UUID,
        key: str,
        value: dict[str, Any],
        value_text: str | None = None,
        source_message_id: UUID | None = None,
    ) -> MemoryFactRecord: ...


def _summary_record(model: ConversationSummary) -> ConversationSummaryRecord:
    return ConversationSummaryRecord(
        id=model.id,
        conversation_id=model.conversation_id,
        through_message_id=model.through_message_id,
        summary=model.summary,
        token_count=model.token_count,
        version=model.version,
        created_at=model.created_at,
    )


def _fact_record(model: MemoryFact) -> MemoryFactRecord:
    return MemoryFactRecord(
        id=model.id,
        user_id=model.user_id,
        farm_id=model.farm_id,
        key=model.key,
        value=dict(model.value),
        value_text=model.value_text,
        confirmation_status=model.confirmation_status,
        source_message_id=model.source_message_id,
        last_confirmed_at=model.last_confirmed_at,
    )


class SqlMemoryRepository:
    """PostgreSQL-backed summaries and confirmed farmer facts."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_latest_summary(self, conversation_id: UUID) -> ConversationSummaryRecord | None:
        model = await self._session.scalar(
            select(ConversationSummary)
            .where(ConversationSummary.conversation_id == conversation_id)
            .order_by(ConversationSummary.version.desc())
            .limit(1)
        )
        return _summary_record(model) if model is not None else None

    async def save_summary(
        self,
        *,
        conversation_id: UUID,
        summary: str,
        through_message_id: UUID | None = None,
        token_count: int | None = None,
    ) -> ConversationSummaryRecord:
        current_version = await self._session.scalar(
            select(func.max(ConversationSummary.version)).where(
                ConversationSummary.conversation_id == conversation_id
            )
        )
        model = ConversationSummary(
            id=uuid4(),
            conversation_id=conversation_id,
            through_message_id=through_message_id,
            summary=summary,
            token_count=token_count,
            version=int(current_version or 0) + 1,
            created_at=datetime.now(UTC),
        )
        self._session.add(model)
        await self._session.commit()
        return _summary_record(model)

    async def list_confirmed_facts(self, *, user_id: UUID, farm_id: UUID) -> list[MemoryFactRecord]:
        result = await self._session.scalars(
            select(MemoryFact)
            .where(
                MemoryFact.user_id == user_id,
                MemoryFact.farm_id == farm_id,
                MemoryFact.confirmation_status == "confirmed",
            )
            .order_by(MemoryFact.key)
        )
        return [_fact_record(model) for model in result.all()]

    async def upsert_confirmed_fact(
        self,
        *,
        user_id: UUID,
        farm_id: UUID,
        key: str,
        value: dict[str, Any],
        value_text: str | None = None,
        source_message_id: UUID | None = None,
    ) -> MemoryFactRecord:
        now = datetime.now(UTC)
        statement = (
            pg_insert(MemoryFact)
            .values(
                id=uuid4(),
                user_id=user_id,
                farm_id=farm_id,
                key=key,
                value=value,
                value_text=value_text,
                confirmation_status="confirmed",
                source_message_id=source_message_id,
                last_confirmed_at=now,
                created_at=now,
                updated_at=now,
            )
            .on_conflict_do_update(
                index_elements=["user_id", "farm_id", "key"],
                set_={
                    "value": value,
                    "value_text": value_text,
                    "confirmation_status": "confirmed",
                    "source_message_id": source_message_id,
                    "last_confirmed_at": now,
                    "updated_at": now,
                },
            )
            .returning(MemoryFact)
        )
        model = (await self._session.scalars(statement)).one()
        await self._session.commit()
        return _fact_record(model)


class InMemoryMemoryRepository:
    """Deterministic repository fixture used to verify scope isolation."""

    def __init__(self) -> None:
        self._summaries: dict[UUID, list[ConversationSummaryRecord]] = {}
        self._facts: dict[tuple[UUID, UUID, str], MemoryFactRecord] = {}

    async def get_latest_summary(self, conversation_id: UUID) -> ConversationSummaryRecord | None:
        summaries = self._summaries.get(conversation_id, [])
        return summaries[-1] if summaries else None

    async def save_summary(
        self,
        *,
        conversation_id: UUID,
        summary: str,
        through_message_id: UUID | None = None,
        token_count: int | None = None,
    ) -> ConversationSummaryRecord:
        summaries = self._summaries.setdefault(conversation_id, [])
        record = ConversationSummaryRecord(
            id=uuid4(),
            conversation_id=conversation_id,
            through_message_id=through_message_id,
            summary=summary,
            token_count=token_count,
            version=len(summaries) + 1,
            created_at=datetime.now(UTC),
        )
        summaries.append(record)
        return record

    async def list_confirmed_facts(self, *, user_id: UUID, farm_id: UUID) -> list[MemoryFactRecord]:
        return sorted(
            (
                record
                for (record_user_id, record_farm_id, _), record in self._facts.items()
                if record_user_id == user_id
                and record_farm_id == farm_id
                and record.confirmation_status == "confirmed"
            ),
            key=lambda record: record.key,
        )

    async def upsert_confirmed_fact(
        self,
        *,
        user_id: UUID,
        farm_id: UUID,
        key: str,
        value: dict[str, Any],
        value_text: str | None = None,
        source_message_id: UUID | None = None,
    ) -> MemoryFactRecord:
        scope_key = (user_id, farm_id, key)
        existing = self._facts.get(scope_key)
        record = MemoryFactRecord(
            id=existing.id if existing is not None else uuid4(),
            user_id=user_id,
            farm_id=farm_id,
            key=key,
            value=dict(value),
            value_text=value_text,
            confirmation_status="confirmed",
            source_message_id=source_message_id,
            last_confirmed_at=datetime.now(UTC),
        )
        self._facts[scope_key] = record
        return record
