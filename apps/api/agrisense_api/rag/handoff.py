from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from agrisense_api.db.base import Base
from agrisense_api.db.models.crop_data import (
    CropCalendarEntry,
    CropCost,
    CropFinancialBaseline,
    CropMaster,
    CropRequirement,
    CropSoilRequirement,
    CropSource,
    CropValidationIssue,
    ExpectedYield,
    FertilizerScheduleEntry,
    IrrigationScheduleEntry,
    MarketPriceAssumption,
    model_column_names,
)
from agrisense_api.rag.schemas import RagChunkInput

CORE_STRUCTURED_TABLES = {
    "crop_master",
    "crop_requirements",
    "crop_soil_requirements",
    "crop_calendar",
    "fertilizer_schedule",
    "irrigation_schedule",
    "crop_costs",
    "expected_yields",
    "market_price_assumptions",
    "crop_financial_baselines",
}


@dataclass(frozen=True)
class TableLoadSpec:
    file_name: str
    table_name: str
    model: type[Base]
    id_field: str
    decimal_fields: frozenset[str] = frozenset()
    integer_fields: frozenset[str] = frozenset()
    boolean_fields: frozenset[str] = frozenset()
    date_fields: frozenset[str] = frozenset()
    renames: tuple[tuple[str, str], ...] = ()
    has_provenance: bool = True


TABLE_SPECS: tuple[TableLoadSpec, ...] = (
    TableLoadSpec(
        "source_manifest.csv",
        "crop_sources",
        CropSource,
        "source_id",
        integer_fields=frozenset({"publication_year"}),
        date_fields=frozenset({"accessed_date"}),
        has_provenance=False,
    ),
    TableLoadSpec(
        "crop_master.csv",
        "crop_master",
        CropMaster,
        "crop_id",
        decimal_fields=frozenset({"value", "value_max"}),
        integer_fields=frozenset({"source_year"}),
        boolean_fields=frozenset({"is_active"}),
    ),
    TableLoadSpec(
        "crop_requirements.csv",
        "crop_requirements",
        CropRequirement,
        "requirement_id",
        decimal_fields=frozenset({"value", "value_min", "value_max"}),
        integer_fields=frozenset({"source_year"}),
    ),
    TableLoadSpec(
        "crop_soil_requirements.csv",
        "crop_soil_requirements",
        CropSoilRequirement,
        "soil_requirement_id",
        decimal_fields=frozenset({"ph_min", "ph_max"}),
        integer_fields=frozenset({"source_year"}),
    ),
    TableLoadSpec(
        "crop_calendar.csv",
        "crop_calendar",
        CropCalendarEntry,
        "calendar_id",
        decimal_fields=frozenset({"value", "value_max"}),
        integer_fields=frozenset({"source_year"}),
    ),
    TableLoadSpec(
        "fertilizer_schedule.csv",
        "fertilizer_schedule",
        FertilizerScheduleEntry,
        "fertilizer_id",
        decimal_fields=frozenset(
            {"value", "value_min", "value_max", "original_value_min", "original_value_max"}
        ),
        integer_fields=frozenset({"source_year"}),
    ),
    TableLoadSpec(
        "irrigation_schedule.csv",
        "irrigation_schedule",
        IrrigationScheduleEntry,
        "irrigation_id",
        decimal_fields=frozenset({"value", "value_max", "water_depth_mm"}),
        integer_fields=frozenset({"source_year", "irrigation_event_no"}),
    ),
    TableLoadSpec(
        "crop_costs.csv",
        "crop_costs",
        CropCost,
        "cost_id",
        decimal_fields=frozenset({"quantity_per_acre", "unit_cost_bdt", "value"}),
        integer_fields=frozenset({"source_year"}),
        date_fields=frozenset({"price_date"}),
    ),
    TableLoadSpec(
        "expected_yields.csv",
        "expected_yields",
        ExpectedYield,
        "yield_id",
        decimal_fields=frozenset({"value", "value_min", "value_max"}),
        integer_fields=frozenset({"source_year"}),
    ),
    TableLoadSpec(
        "market_price_assumptions.csv",
        "market_price_assumptions",
        MarketPriceAssumption,
        "price_id",
        decimal_fields=frozenset({"value", "value_min", "value_max"}),
        integer_fields=frozenset({"source_year"}),
        date_fields=frozenset({"price_date"}),
    ),
    TableLoadSpec(
        "financial_projections.csv",
        "crop_financial_baselines",
        CropFinancialBaseline,
        "projection_id",
        decimal_fields=frozenset(
            {
                "expected_yield_kg_per_acre",
                "market_price_bdt_per_kg",
                "total_cost_bdt_per_acre",
                "revenue_bdt_per_acre",
                "net_profit_bdt_per_acre",
                "roi_percent",
                "break_even_price_bdt_per_kg",
                "break_even_yield_kg_per_acre",
            }
        ),
        integer_fields=frozenset({"source_year"}),
    ),
    TableLoadSpec(
        "validation_issues.csv",
        "crop_validation_issues",
        CropValidationIssue,
        "issue_id",
        integer_fields=frozenset({"source_year"}),
        renames=(("file", "file_name"), ("status", "resolution_status")),
    ),
)


@dataclass(frozen=True)
class LoadedTable:
    spec: TableLoadSpec
    rows: list[dict[str, Any]]


@dataclass(frozen=True)
class HandoffBundle:
    tables: tuple[LoadedTable, ...]
    rag_chunks: list[RagChunkInput]
    source_ids: frozenset[str]
    source_references: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def structured_core_records(self) -> int:
        return sum(
            len(table.rows)
            for table in self.tables
            if table.spec.table_name in CORE_STRUCTURED_TABLES
        )

    @property
    def structured_total_records(self) -> int:
        return sum(len(table.rows) for table in self.tables)


class HandoffValidationError(ValueError):
    pass


def split_source_ids(expression: str | None) -> list[str]:
    if not expression:
        return []
    return [part.strip() for part in expression.split(" + ") if part.strip()]


def canonical_sha256(value: dict[str, Any]) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _nullable(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _decimal(value: str | None, *, field: str, file_name: str) -> Decimal | None:
    raw = _nullable(value)
    if raw is None:
        return None
    try:
        return Decimal(raw)
    except InvalidOperation as exc:
        raise HandoffValidationError(f"{file_name}: {field} is not a decimal") from exc


def _integer(value: str | None, *, field: str, file_name: str) -> int | None:
    raw = _nullable(value)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError as exc:
        raise HandoffValidationError(f"{file_name}: {field} is not an integer") from exc


def _boolean(value: str | None, *, field: str, file_name: str) -> bool | None:
    raw = _nullable(value)
    if raw is None:
        return None
    normalized = raw.lower()
    if normalized in {"true", "1", "yes"}:
        return True
    if normalized in {"false", "0", "no"}:
        return False
    raise HandoffValidationError(f"{file_name}: {field} is not a boolean")


def _date(value: str | None, *, field: str, file_name: str) -> date | None:
    raw = _nullable(value)
    if raw is None:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise HandoffValidationError(f"{file_name}: {field} is not an ISO date") from exc


def _load_csv(data_dir: Path, spec: TableLoadSpec) -> LoadedTable:
    path = data_dir / spec.file_name
    if not path.is_file():
        raise HandoffValidationError(f"Required handoff file is missing: {spec.file_name}")
    output: list[dict[str, Any]] = []
    mapped_columns = model_column_names(spec.model)
    rename_map = dict(spec.renames)

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if spec.id_field not in (reader.fieldnames or []):
            raise HandoffValidationError(f"{spec.file_name}: missing natural key {spec.id_field}")
        for line_number, raw_row in enumerate(reader, start=2):
            row: dict[str, Any] = {}
            for raw_name, raw_value in raw_row.items():
                name = rename_map.get(raw_name, raw_name)
                if name == "source" and spec.has_provenance:
                    row["source_expression"] = _nullable(raw_value)
                    row["source_ids"] = split_source_ids(raw_value)
                    continue
                if name not in mapped_columns:
                    continue
                if name in spec.decimal_fields:
                    row[name] = _decimal(raw_value, field=name, file_name=spec.file_name)
                elif name in spec.integer_fields:
                    row[name] = _integer(raw_value, field=name, file_name=spec.file_name)
                elif name in spec.boolean_fields:
                    row[name] = _boolean(raw_value, field=name, file_name=spec.file_name)
                elif name in spec.date_fields:
                    row[name] = _date(raw_value, field=name, file_name=spec.file_name)
                else:
                    row[name] = _nullable(raw_value)

            record_id = row.get(spec.id_field)
            if not isinstance(record_id, str) or not record_id:
                raise HandoffValidationError(
                    f"{spec.file_name}:{line_number}: natural key is missing"
                )
            if spec.has_provenance and not row.get("source_expression"):
                raise HandoffValidationError(f"{spec.file_name}:{line_number}: source is required")
            row["content_sha256"] = canonical_sha256(row)
            output.append(row)

    ids = [row[spec.id_field] for row in output]
    if len(ids) != len(set(ids)):
        raise HandoffValidationError(f"{spec.file_name}: duplicate natural keys")
    return LoadedTable(spec=spec, rows=output)


def load_rag_chunks_file(path: Path) -> list[RagChunkInput]:
    if not path.is_file():
        raise HandoffValidationError(f"RAG chunk file is missing: {path.name}")
    chunks: list[RagChunkInput] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            chunks.append(RagChunkInput.model_validate_json(line))
        except (ValidationError, ValueError) as exc:
            raise HandoffValidationError(f"{path.name}:{line_number}: invalid chunk") from exc
    chunk_ids = [chunk.chunk_id for chunk in chunks]
    if len(chunk_ids) != len(set(chunk_ids)):
        raise HandoffValidationError(f"{path.name}: duplicate chunk_id")
    hashes = [hashlib.sha256(chunk.content.encode("utf-8")).hexdigest() for chunk in chunks]
    if len(hashes) != len(set(hashes)):
        raise HandoffValidationError(f"{path.name}: duplicate chunk content")
    if any(chunk.calculator_source for chunk in chunks):
        raise HandoffValidationError("RAG chunks must not be calculator sources")
    return chunks


_SAFE_SOURCE_REFERENCE_FIELDS = (
    "source_id",
    "title",
    "organization",
    "source_type",
    "source_quality",
    "language",
    "publication_year",
    "source_url",
    "license_or_terms",
    "redistribution_status",
    "pages_or_sheets_used",
    "review_status",
    "data_status",
    "notes",
)


def _safe_source_reference(row: dict[str, Any]) -> dict[str, Any]:
    return {field_name: row.get(field_name) for field_name in _SAFE_SOURCE_REFERENCE_FIELDS}


def load_source_references_file(path: Path) -> dict[str, dict[str, Any]]:
    if not path.is_file():
        raise HandoffValidationError(f"Source manifest is missing: {path.name}")
    references: dict[str, dict[str, Any]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for line_number, raw_row in enumerate(reader, start=2):
            source_id = _nullable(raw_row.get("source_id"))
            title = _nullable(raw_row.get("title"))
            organization = _nullable(raw_row.get("organization"))
            if source_id is None or title is None or organization is None:
                raise HandoffValidationError(
                    f"{path.name}:{line_number}: source_id, title, and organization are required"
                )
            if source_id in references:
                raise HandoffValidationError(f"{path.name}: duplicate source_id")
            reference: dict[str, Any] = {
                field_name: _nullable(raw_row.get(field_name))
                for field_name in _SAFE_SOURCE_REFERENCE_FIELDS
            }
            reference["publication_year"] = _integer(
                raw_row.get("publication_year"),
                field="publication_year",
                file_name=path.name,
            )
            references[source_id] = reference
    return references


def load_handoff(root: Path) -> HandoffBundle:
    data_dir = root / "data" / "crops"
    loaded = tuple(_load_csv(data_dir, spec) for spec in TABLE_SPECS)
    source_table = next(table for table in loaded if table.spec.table_name == "crop_sources")
    source_ids = frozenset(str(row["source_id"]) for row in source_table.rows)

    for table in loaded:
        if table.spec.table_name == "crop_sources":
            continue
        for row in table.rows:
            unresolved = set(row.get("source_ids", [])) - source_ids
            if unresolved:
                raise HandoffValidationError(
                    f"{table.spec.file_name}: unresolved source IDs: {sorted(unresolved)}"
                )

    chunks = load_rag_chunks_file(data_dir / "rag_ready_chunks.jsonl")
    for chunk in chunks:
        unresolved = set(split_source_ids(chunk.source)) - source_ids
        if unresolved:
            raise HandoffValidationError(
                f"rag_ready_chunks.jsonl: unresolved source IDs: {sorted(unresolved)}"
            )
    return HandoffBundle(
        tables=loaded,
        rag_chunks=chunks,
        source_ids=source_ids,
        source_references={
            str(row["source_id"]): _safe_source_reference(row) for row in source_table.rows
        },
    )
