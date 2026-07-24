from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agrisense_api.schemas.common import DataOrigin


class RagChunkInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str = Field(min_length=1, max_length=160)
    crop: str = Field(min_length=1, max_length=120)
    crop_id: str = Field(min_length=1, max_length=100)
    topic: str = Field(min_length=1, max_length=100)
    season: str | None = None
    language: str = Field(min_length=2, max_length=16)
    content: str = Field(min_length=1)
    keywords: str | None = None
    source: str = Field(min_length=1)
    source_title: str = Field(min_length=1)
    organization: str = Field(min_length=1, max_length=200)
    source_url: str | None = None
    source_location: str | None = None
    source_year: int | None = Field(default=None, ge=1800, le=2100)
    data_status: str = Field(min_length=1, max_length=64)
    validation_status: str = Field(min_length=1, max_length=64)
    calculator_source: bool
    notes: str | None = None

    @field_validator("source_url", "source_location", "season", "keywords", "notes", mode="before")
    @classmethod
    def blank_string_is_none(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value


class RagRetrievalQuery(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    crop_id: str | None = Field(default=None, max_length=100)
    topic: str | None = Field(default=None, max_length=100)
    status: str | None = Field(default=None, max_length=64)
    top_k: int = Field(default=5, ge=1, le=20)


class RagRetrievalResult(BaseModel):
    chunk_id: str
    crop_id: str
    crop: str
    topic: str
    content: str
    similarity_score: float = Field(ge=-1.0, le=1.0)
    source_ids: list[str]
    source_title: str
    organization: str
    source_url: str | None
    source_location: str | None
    source_year: int | None
    data_status: str
    validation_status: str
    calculator_source: bool
    metadata: dict[str, Any]
    data_origin: DataOrigin = DataOrigin.CACHED


class TableIngestionStats(BaseModel):
    input_rows: int = 0
    created: int = 0
    updated: int = 0
    unchanged: int = 0


class RagIngestionStats(BaseModel):
    dry_run: bool
    structured: dict[str, TableIngestionStats]
    structured_core_records: int
    structured_total_records: int
    documents: TableIngestionStats
    chunks: TableIngestionStats
    embeddings_generated: int
    embedding_model: str
    embedding_dimensions: int


class DevelopmentVerification(BaseModel):
    structured_counts: dict[str, int]
    structured_core_records: int
    structured_total_records: int
    document_count: int
    chunk_count: int
    embedding_count: int
    embedding_dimensions: list[int]
