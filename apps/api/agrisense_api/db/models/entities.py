"""Phase 1 relational and pgvector models.

The schema deliberately keeps exact farmer facts relational and reserves the
single vector column for agricultural RAG chunks.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from agrisense_api.db.base import Base

UUID_TYPE = PG_UUID(as_uuid=True)
TIMESTAMP_TZ = sa.DateTime(timezone=True)
NOW = sa.text("now()")
NEW_UUID = sa.text("gen_random_uuid()")
EMPTY_OBJECT = sa.text("'{}'::jsonb")
EMPTY_ARRAY = sa.text("'[]'::jsonb")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        sa.UniqueConstraint("external_subject", name="uq_users_external_subject"),
        sa.UniqueConstraint("phone_e164", name="uq_users_phone_e164"),
        sa.CheckConstraint(
            "mobile_operator IS NULL OR mobile_operator IN ('robi', 'airtel')",
            name="mobile_operator",
        ),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    external_subject: Mapped[str | None] = mapped_column(sa.String(255))
    phone_e164: Mapped[str | None] = mapped_column(sa.String(16))
    mobile_operator: Mapped[str | None] = mapped_column(sa.String(16))
    password_hash: Mapped[str | None] = mapped_column(sa.String(128))
    password_salt: Mapped[str | None] = mapped_column(sa.String(64))
    display_name: Mapped[str | None] = mapped_column(sa.String(160))
    preferred_language: Mapped[str] = mapped_column(
        sa.String(16), nullable=False, server_default=sa.text("'en'")
    )
    is_active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, server_default=sa.true())
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class UserSession(Base):
    __tablename__ = "user_sessions"
    __table_args__ = (
        sa.UniqueConstraint("token_hash", name="uq_user_sessions_token_hash"),
        sa.Index("ix_user_sessions_user_expires", "user_id", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    user_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    last_used_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)


class Farm(Base):
    __tablename__ = "farms"
    __table_args__ = (
        sa.CheckConstraint(
            "latitude IS NULL OR latitude BETWEEN -90 AND 90",
            name="latitude_range",
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR longitude BETWEEN -180 AND 180",
            name="longitude_range",
        ),
        sa.Index("ix_farms_user_created", "user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    user_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str | None] = mapped_column(sa.String(160))
    location_text: Mapped[str | None] = mapped_column(sa.Text)
    normalized_location: Mapped[str | None] = mapped_column(sa.Text)
    latitude: Mapped[Decimal | None] = mapped_column(sa.Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(sa.Numeric(9, 6))
    timezone: Mapped[str | None] = mapped_column(sa.String(64))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class FarmProfile(Base):
    __tablename__ = "farm_profiles"
    __table_args__ = (
        sa.UniqueConstraint("farm_id", name="uq_farm_profiles_farm_id"),
        sa.CheckConstraint(
            "farm_size_value IS NULL OR farm_size_value > 0",
            name="farm_size_positive",
        ),
        sa.CheckConstraint(
            "normalized_acres IS NULL OR normalized_acres > 0",
            name="acres_positive",
        ),
        sa.CheckConstraint(
            "normalized_hectares IS NULL OR normalized_hectares > 0",
            name="hectares_positive",
        ),
        sa.CheckConstraint(
            "budget_bdt IS NULL OR budget_bdt >= 0",
            name="budget_nonnegative",
        ),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    farm_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    farm_size_value: Mapped[Decimal | None] = mapped_column(sa.Numeric(14, 4))
    farm_size_unit: Mapped[str | None] = mapped_column(sa.String(32))
    normalized_acres: Mapped[Decimal | None] = mapped_column(sa.Numeric(14, 4))
    normalized_hectares: Mapped[Decimal | None] = mapped_column(sa.Numeric(14, 4))
    soil_type: Mapped[str | None] = mapped_column(sa.String(100))
    water_availability: Mapped[str | None] = mapped_column(sa.String(100))
    budget_bdt: Mapped[Decimal | None] = mapped_column(sa.Numeric(16, 2))
    target_season: Mapped[str | None] = mapped_column(sa.String(100))
    previous_experience: Mapped[str | None] = mapped_column(sa.Text)
    preferred_crops: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_ARRAY
    )
    irrigation_method: Mapped[str | None] = mapped_column(sa.String(100))
    preferred_language: Mapped[str | None] = mapped_column(sa.String(16))
    risk_tolerance: Mapped[str | None] = mapped_column(sa.String(32))
    additional_data: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('active', 'waiting_for_input', 'completed', 'failed', 'archived')",
            name="status",
        ),
        sa.Index("ix_conversations_user_created", "user_id", "created_at"),
        sa.Index("ix_conversations_farm_created", "farm_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    user_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    farm_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        sa.String(32), nullable=False, server_default=sa.text("'active'")
    )
    language: Mapped[str] = mapped_column(
        sa.String(16), nullable=False, server_default=sa.text("'en'")
    )
    current_stage: Mapped[str] = mapped_column(
        sa.String(64), nullable=False, server_default=sa.text("'intake'")
    )
    title: Mapped[str | None] = mapped_column(sa.String(200))
    last_activity_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW
    )
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        sa.CheckConstraint(
            "role IN ('user', 'assistant', 'system', 'tool')",
            name="role",
        ),
        sa.Index("ix_messages_conversation_created", "conversation_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    conversation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    language: Mapped[str | None] = mapped_column(sa.String(16))
    structured_content: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    provider_message_id: Mapped[str | None] = mapped_column(sa.String(255))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)


class ConversationSummary(Base):
    __tablename__ = "conversation_summaries"
    __table_args__ = (
        sa.UniqueConstraint("conversation_id", "version", name="uq_conversation_summaries_version"),
        sa.CheckConstraint("version > 0", name="version_positive"),
        sa.CheckConstraint(
            "token_count IS NULL OR token_count >= 0",
            name="token_count_nonnegative",
        ),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    conversation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    through_message_id: Mapped[UUID | None] = mapped_column(
        UUID_TYPE, sa.ForeignKey("messages.id", ondelete="SET NULL")
    )
    summary: Mapped[str] = mapped_column(sa.Text, nullable=False)
    token_count: Mapped[int | None] = mapped_column(sa.Integer)
    version: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=sa.text("1"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)


class MemoryFact(Base):
    __tablename__ = "memory_facts"
    __table_args__ = (
        sa.UniqueConstraint("user_id", "farm_id", "key", name="uq_memory_facts_user_farm_key"),
        sa.CheckConstraint(
            "confirmation_status IN ('pending', 'confirmed', 'rejected', 'superseded')",
            name="confirmation_status",
        ),
        sa.Index("ix_memory_facts_farm_confirmed", "farm_id", "confirmation_status"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    user_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    farm_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    key: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    value: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    value_text: Mapped[str | None] = mapped_column(sa.Text)
    confirmation_status: Mapped[str] = mapped_column(
        sa.String(24), nullable=False, server_default=sa.text("'confirmed'")
    )
    source_message_id: Mapped[UUID | None] = mapped_column(
        UUID_TYPE, sa.ForeignKey("messages.id", ondelete="SET NULL")
    )
    last_confirmed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class RagDocument(Base):
    __tablename__ = "rag_documents"
    __table_args__ = (
        sa.UniqueConstraint("source_id", name="uq_rag_documents_source_id"),
        sa.UniqueConstraint("content_sha256", name="uq_rag_documents_content_sha256"),
        sa.CheckConstraint(
            "publication_year IS NULL OR publication_year BETWEEN 1800 AND 2100",
            name="publication_year",
        ),
        sa.CheckConstraint(
            "ingestion_status IN ('pending', 'processing', 'ready', 'failed')",
            name="ingestion_status",
        ),
        sa.Index("ix_rag_documents_organization", "organization"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    source_id: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    organization: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    source_url: Mapped[str | None] = mapped_column(sa.Text)
    publication_year: Mapped[int | None] = mapped_column(sa.SmallInteger)
    language: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    license_note: Mapped[str | None] = mapped_column(sa.Text)
    content_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    source_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    ingestion_status: Mapped[str] = mapped_column(
        sa.String(24), nullable=False, server_default=sa.text("'pending'")
    )
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class RagChunk(Base):
    __tablename__ = "rag_chunks"
    __table_args__ = (
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_rag_chunks_document_index"),
        sa.UniqueConstraint("external_chunk_id", name="uq_rag_chunks_external_chunk_id"),
        sa.UniqueConstraint("content_sha256", name="uq_rag_chunks_content_sha256"),
        sa.CheckConstraint(
            "embedding_dimensions IS NULL OR embedding_dimensions = 1536",
            name="embedding_dimensions_1536",
        ),
        sa.CheckConstraint("chunk_index >= 0", name="index_nonnegative"),
        sa.CheckConstraint(
            "token_count IS NULL OR token_count > 0",
            name="token_count_positive",
        ),
        sa.CheckConstraint(
            "page_number IS NULL OR page_number > 0",
            name="page_number_positive",
        ),
        sa.Index("ix_rag_chunks_document_id", "document_id"),
        sa.Index("ix_rag_chunks_crop", "crop"),
        sa.Index("ix_rag_chunks_crop_id", "crop_id"),
        sa.Index("ix_rag_chunks_topic", "topic"),
        sa.Index("ix_rag_chunks_season", "season"),
        sa.Index("ix_rag_chunks_soil_type", "soil_type"),
        sa.Index("ix_rag_chunks_language", "language"),
        sa.Index("ix_rag_chunks_data_status", "data_status"),
        sa.Index("ix_rag_chunks_validation_status", "validation_status"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    external_chunk_id: Mapped[str | None] = mapped_column(sa.String(160))
    document_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("rag_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    token_count: Mapped[int | None] = mapped_column(sa.Integer)
    page_number: Mapped[int | None] = mapped_column(sa.Integer)
    section_title: Mapped[str | None] = mapped_column(sa.Text)
    crop: Mapped[str | None] = mapped_column(sa.String(100))
    crop_id: Mapped[str | None] = mapped_column(sa.String(100))
    topic: Mapped[str | None] = mapped_column(sa.String(100))
    season: Mapped[str | None] = mapped_column(sa.String(100))
    soil_type: Mapped[str | None] = mapped_column(sa.String(100))
    language: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    data_status: Mapped[str | None] = mapped_column(sa.String(64))
    validation_status: Mapped[str | None] = mapped_column(sa.String(64))
    unit_system: Mapped[str | None] = mapped_column(sa.String(64))
    chunk_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    content_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1536))
    embedding_model: Mapped[str | None] = mapped_column(sa.String(128))
    embedding_dimensions: Mapped[int | None] = mapped_column(sa.SmallInteger)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (
        sa.UniqueConstraint("idempotency_key", name="uq_agent_runs_idempotency_key"),
        sa.CheckConstraint(
            "status IN "
            "('queued', 'running', 'waiting_for_input', 'completed', 'failed', 'cancelled')",
            name="status",
        ),
        sa.CheckConstraint(
            "input_tokens IS NULL OR input_tokens >= 0",
            name="input_tokens_nonnegative",
        ),
        sa.CheckConstraint(
            "output_tokens IS NULL OR output_tokens >= 0",
            name="output_tokens_nonnegative",
        ),
        sa.CheckConstraint(
            "estimated_cost_usd IS NULL OR estimated_cost_usd >= 0",
            name="cost_nonnegative",
        ),
        sa.CheckConstraint(
            "latency_ms IS NULL OR latency_ms >= 0",
            name="latency_nonnegative",
        ),
        sa.Index("ix_agent_runs_conversation_created", "conversation_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    conversation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        sa.String(32), nullable=False, server_default=sa.text("'queued'")
    )
    provider: Mapped[str | None] = mapped_column(sa.String(64))
    model: Mapped[str | None] = mapped_column(sa.String(128))
    fallback_reason: Mapped[str | None] = mapped_column(sa.Text)
    input_tokens: Mapped[int | None] = mapped_column(sa.Integer)
    output_tokens: Mapped[int | None] = mapped_column(sa.Integer)
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(sa.Numeric(12, 6))
    latency_ms: Mapped[int | None] = mapped_column(sa.Integer)
    request_id: Mapped[str | None] = mapped_column(sa.String(128))
    idempotency_key: Mapped[str | None] = mapped_column(sa.String(255))
    safe_input: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    safe_output: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    error_code: Mapped[str | None] = mapped_column(sa.String(100))
    error_message: Mapped[str | None] = mapped_column(sa.Text)
    started_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)


class AgentStep(Base):
    __tablename__ = "agent_steps"
    __table_args__ = (
        sa.UniqueConstraint("agent_run_id", "sequence", name="uq_agent_steps_run_sequence"),
        sa.CheckConstraint("sequence >= 0", name="sequence_nonnegative"),
        sa.CheckConstraint(
            "step_type IN ('node', 'tool', 'retrieval', 'calculation', 'persistence')",
            name="type",
        ),
        sa.CheckConstraint(
            "status IN ('started', 'completed', 'failed', 'skipped', 'retrying')",
            name="status",
        ),
        sa.CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0",
            name="duration_nonnegative",
        ),
        sa.CheckConstraint("retry_count >= 0", name="retry_count_nonnegative"),
        sa.Index("ix_agent_steps_run_created", "agent_run_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    agent_run_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    step_type: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    name: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(24), nullable=False)
    safe_input: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    safe_output: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    source_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    duration_ms: Mapped[int | None] = mapped_column(sa.Integer)
    retry_count: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, server_default=sa.text("0")
    )
    error_class: Mapped[str | None] = mapped_column(sa.String(100))
    error_message: Mapped[str | None] = mapped_column(sa.Text)
    started_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)


class PendingConfirmation(Base):
    __tablename__ = "pending_confirmations"
    __table_args__ = (
        sa.UniqueConstraint("idempotency_key", name="uq_pending_confirmations_idempotency_key"),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'expired', 'cancelled')",
            name="status",
        ),
        sa.Index(
            "ix_pending_confirmations_conversation_status",
            "conversation_id",
            "status",
        ),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    conversation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    agent_run_id: Mapped[UUID | None] = mapped_column(
        UUID_TYPE, sa.ForeignKey("agent_runs.id", ondelete="SET NULL")
    )
    confirmation_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        sa.String(24), nullable=False, server_default=sa.text("'pending'")
    )
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    idempotency_key: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    resolved_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class WeatherSnapshot(Base):
    __tablename__ = "weather_snapshots"
    __table_args__ = (
        sa.CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_range"),
        sa.CheckConstraint(
            "longitude BETWEEN -180 AND 180",
            name="longitude_range",
        ),
        sa.CheckConstraint("date_to >= date_from", name="date_range"),
        sa.Index("ix_weather_snapshots_farm_created", "farm_id", "created_at"),
        sa.Index(
            "ix_weather_snapshots_conversation_created",
            "conversation_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    farm_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    conversation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    latitude: Mapped[Decimal] = mapped_column(sa.Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(sa.Numeric(9, 6), nullable=False)
    timezone: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    date_from: Mapped[date] = mapped_column(sa.Date, nullable=False)
    date_to: Mapped[date] = mapped_column(sa.Date, nullable=False)
    requested_variables: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    units: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    raw_response: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    issued_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    retrieved_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    attribution: Mapped[str] = mapped_column(sa.Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)


class CropRecommendation(Base):
    __tablename__ = "crop_recommendations"
    __table_args__ = (
        sa.UniqueConstraint("agent_run_id", "rank", name="uq_crop_recommendations_run_rank"),
        sa.UniqueConstraint("agent_run_id", "crop_code", name="uq_crop_recommendations_run_crop"),
        sa.CheckConstraint("rank >= 1", name="rank_positive"),
        sa.CheckConstraint(
            "total_score BETWEEN 0 AND 100",
            name="score_range",
        ),
        sa.CheckConstraint(
            "expected_yield_low_kg_per_acre >= 0 AND "
            "expected_yield_high_kg_per_acre >= expected_yield_low_kg_per_acre",
            name="yield_range",
        ),
        sa.CheckConstraint(
            "rough_cost_bdt >= 0 AND rough_revenue_bdt >= 0",
            name="money_nonnegative",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(source_chunk_ids) = 'array'",
            name="sources_array",
        ),
        sa.Index(
            "ix_crop_recommendations_conversation_created",
            "conversation_id",
            "created_at",
        ),
        sa.Index("ix_crop_recommendations_farm_created", "farm_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    conversation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    farm_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    agent_run_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False
    )
    weather_snapshot_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("weather_snapshots.id", ondelete="RESTRICT"),
        nullable=False,
    )
    rank: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    crop_code: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    crop_name: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    total_score: Mapped[Decimal] = mapped_column(sa.Numeric(8, 3), nullable=False)
    suitability: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    water_need: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    risk_level: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    expected_yield_low_kg_per_acre: Mapped[Decimal] = mapped_column(
        sa.Numeric(14, 3), nullable=False
    )
    expected_yield_high_kg_per_acre: Mapped[Decimal] = mapped_column(
        sa.Numeric(14, 3), nullable=False
    )
    rough_cost_bdt: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    rough_revenue_bdt: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    rough_profit_bdt: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    score_components: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    reasons: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    source_chunk_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)


class SeasonPlan(Base):
    __tablename__ = "season_plans"
    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'completed', 'cancelled')",
            name="status",
        ),
        sa.CheckConstraint(
            "sowing_window_end >= sowing_window_start",
            name="sowing_window",
        ),
        sa.CheckConstraint(
            "chosen_sowing_date IS NULL OR "
            "chosen_sowing_date BETWEEN sowing_window_start AND sowing_window_end",
            name="chosen_sowing_date",
        ),
        sa.CheckConstraint(
            "estimated_harvest_date IS NULL OR "
            "estimated_harvest_date >= COALESCE(chosen_sowing_date, sowing_window_start)",
            name="harvest_date",
        ),
        sa.CheckConstraint("plan_version > 0", name="version_positive"),
        sa.CheckConstraint(
            "jsonb_typeof(source_chunk_ids) = 'array'",
            name="sources_array",
        ),
        sa.Index("ix_season_plans_farm_created", "farm_id", "created_at"),
        sa.Index("ix_season_plans_conversation_created", "conversation_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    conversation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    farm_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    recommendation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("crop_recommendations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    weather_snapshot_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("weather_snapshots.id", ondelete="RESTRICT"),
        nullable=False,
    )
    crop_code: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    crop_name: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    status: Mapped[str] = mapped_column(
        sa.String(24), nullable=False, server_default=sa.text("'draft'")
    )
    sowing_window_start: Mapped[date | None] = mapped_column(sa.Date)
    sowing_window_end: Mapped[date | None] = mapped_column(sa.Date)
    chosen_sowing_date: Mapped[date | None] = mapped_column(sa.Date)
    estimated_harvest_date: Mapped[date | None] = mapped_column(sa.Date)
    plan_version: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, server_default=sa.text("1")
    )
    source_chunk_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class SeasonActivity(Base):
    __tablename__ = "season_activities"
    __table_args__ = (
        sa.UniqueConstraint(
            "season_plan_id", "sequence", name="uq_season_activities_plan_sequence"
        ),
        sa.CheckConstraint("sequence >= 0", name="sequence_nonnegative"),
        sa.CheckConstraint(
            "scheduled_end >= scheduled_start",
            name="date_range",
        ),
        sa.CheckConstraint(
            "quantity IS NULL OR quantity >= 0",
            name="quantity_nonnegative",
        ),
        sa.CheckConstraint(
            "status IN ('planned', 'due', 'completed', 'skipped', 'cancelled')",
            name="status",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(source_chunk_ids) = 'array'",
            name="sources_array",
        ),
        sa.Index("ix_season_activities_plan_start", "season_plan_id", "scheduled_start"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    season_plan_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("season_plans.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    activity_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    title: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    description: Mapped[str] = mapped_column(sa.Text, nullable=False)
    scheduled_start: Mapped[date | None] = mapped_column(sa.Date)
    scheduled_end: Mapped[date | None] = mapped_column(sa.Date)
    quantity: Mapped[Decimal | None] = mapped_column(sa.Numeric(14, 4))
    unit: Mapped[str | None] = mapped_column(sa.String(64))
    dependencies: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_ARRAY
    )
    weather_constraints: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    source_chunk_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(
        sa.String(24), nullable=False, server_default=sa.text("'planned'")
    )
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class FinancialProjection(Base):
    __tablename__ = "financial_projections"
    __table_args__ = (
        sa.UniqueConstraint(
            "season_plan_id",
            "projection_version",
            name="uq_financial_projections_plan_version",
        ),
        sa.CheckConstraint(
            "projection_version > 0",
            name="version_positive",
        ),
        sa.CheckConstraint("currency = 'BDT'", name="currency_bdt"),
        sa.CheckConstraint(
            "area_acres > 0 AND subtotal_bdt >= 0 AND contingency_bdt >= 0 "
            "AND total_cost_bdt >= 0 AND expected_selling_price_bdt_per_kg >= 0",
            name="core_nonnegative",
        ),
        sa.CheckConstraint(
            "production_kg_low >= 0 "
            "AND production_kg_base >= production_kg_low "
            "AND production_kg_high >= production_kg_base",
            name="production_range",
        ),
        sa.CheckConstraint(
            "revenue_bdt_low >= 0 "
            "AND revenue_bdt_base >= revenue_bdt_low "
            "AND revenue_bdt_high >= revenue_bdt_base",
            name="revenue_range",
        ),
        sa.CheckConstraint(
            "break_even_price_bdt_per_kg IS NULL OR break_even_price_bdt_per_kg >= 0",
            name="break_even_price",
        ),
        sa.CheckConstraint(
            "break_even_yield_kg IS NULL OR break_even_yield_kg >= 0",
            name="break_even_yield",
        ),
        sa.Index("ix_financial_projections_farm_created", "farm_id", "created_at"),
        sa.Index(
            "ix_financial_projections_conversation_created",
            "conversation_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    season_plan_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("season_plans.id", ondelete="CASCADE"), nullable=False
    )
    conversation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    farm_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    projection_version: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, server_default=sa.text("1")
    )
    currency: Mapped[str] = mapped_column(
        sa.String(3), nullable=False, server_default=sa.text("'BDT'")
    )
    area_acres: Mapped[Decimal] = mapped_column(sa.Numeric(14, 4), nullable=False)
    inputs: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    line_items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    subtotals_by_category: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    input_price_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    subtotal_bdt: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    contingency_bdt: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    total_cost_bdt: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    production_kg_low: Mapped[Decimal] = mapped_column(sa.Numeric(16, 3), nullable=False)
    production_kg_base: Mapped[Decimal] = mapped_column(sa.Numeric(16, 3), nullable=False)
    production_kg_high: Mapped[Decimal] = mapped_column(sa.Numeric(16, 3), nullable=False)
    expected_selling_price_bdt_per_kg: Mapped[Decimal] = mapped_column(
        sa.Numeric(14, 4), nullable=False
    )
    revenue_bdt_low: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    revenue_bdt_base: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    revenue_bdt_high: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    net_profit_bdt_low: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    net_profit_bdt_base: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    net_profit_bdt_high: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    roi_percent_low: Mapped[Decimal | None] = mapped_column(sa.Numeric(12, 4))
    roi_percent_base: Mapped[Decimal | None] = mapped_column(sa.Numeric(12, 4))
    roi_percent_high: Mapped[Decimal | None] = mapped_column(sa.Numeric(12, 4))
    break_even_price_bdt_per_kg: Mapped[Decimal | None] = mapped_column(sa.Numeric(14, 4))
    break_even_yield_kg: Mapped[Decimal | None] = mapped_column(sa.Numeric(16, 3))
    formulas: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    formula_version: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSONB, nullable=False, server_default=EMPTY_ARRAY)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class PaymentTransaction(Base):
    __tablename__ = "payment_transactions"
    __table_args__ = (
        sa.UniqueConstraint("idempotency_key", name="uq_payment_transactions_idempotency_key"),
        sa.UniqueConstraint(
            "provider_transaction_ref",
            name="uq_payment_transactions_provider_reference",
        ),
        sa.CheckConstraint(
            "status IN ('created', 'pending', 'confirmed', 'succeeded', 'failed', 'cancelled')",
            name="status",
        ),
        sa.CheckConstraint("amount_bdt > 0", name="amount_positive"),
        sa.CheckConstraint("currency = 'BDT'", name="currency_bdt"),
        sa.Index(
            "ix_payment_transactions_conversation_created",
            "conversation_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    pending_confirmation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("pending_confirmations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    conversation_id: Mapped[UUID] = mapped_column(
        UUID_TYPE,
        sa.ForeignKey("conversations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    farm_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("farms.id", ondelete="RESTRICT"), nullable=False
    )
    provider: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        sa.String(24), nullable=False, server_default=sa.text("'created'")
    )
    amount_bdt: Mapped[Decimal] = mapped_column(sa.Numeric(16, 2), nullable=False)
    currency: Mapped[str] = mapped_column(
        sa.String(3), nullable=False, server_default=sa.text("'BDT'")
    )
    idempotency_key: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    provider_transaction_ref: Mapped[str | None] = mapped_column(sa.String(255))
    safe_request: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    safe_response: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    receipt: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    initiated_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class AdvancedPaymentIntent(Base):
    __tablename__ = "advanced_payment_intents"
    __table_args__ = (
        sa.UniqueConstraint("idempotency_key", name="uq_advanced_payment_intents_idempotency"),
        sa.UniqueConstraint("external_transaction_id", name="uq_advanced_payment_intents_external"),
        sa.CheckConstraint(
            "action IN ('finance_scenario', 'pest_risk')", name="advanced_payment_action"
        ),
        sa.CheckConstraint(
            "status IN ('otp_pending', 'verifying', 'succeeded', 'failed', "
            "'debit_unknown', 'expired')",
            name="advanced_payment_status",
        ),
        sa.CheckConstraint("amount_bdt = 2.00", name="advanced_payment_amount"),
        sa.Index("ix_advanced_payment_user_created", "user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=NEW_UUID)
    user_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    farm_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, sa.ForeignKey("farms.id", ondelete="RESTRICT"), nullable=False
    )
    action: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        sa.String(24), nullable=False, server_default=sa.text("'otp_pending'")
    )
    amount_bdt: Mapped[Decimal] = mapped_column(
        sa.Numeric(16, 2), nullable=False, server_default=sa.text("2.00")
    )
    currency: Mapped[str] = mapped_column(
        sa.String(3), nullable=False, server_default=sa.text("'BDT'")
    )
    idempotency_key: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    external_transaction_id: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    otp_reference: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    request_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    result_payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    receipt: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=EMPTY_OBJECT
    )
    expires_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP_TZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )
