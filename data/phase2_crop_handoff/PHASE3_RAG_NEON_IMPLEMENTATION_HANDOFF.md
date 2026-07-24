# AgriSense Phase 3 — RAG and Neon Implementation Handoff

## Purpose

This document tells the Phase 3 engineer or Codex agent where every crop-data artifact is located and how it should be used when implementing Neon ingestion, RAG retrieval, and deterministic financial calculations.

The Phase 2 crop-data handoff is validated and ready for all seven supported crops:

1. Aman rice
2. Aus rice
3. Boro rice
4. Maize
5. Mustard
6. Potato
7. Wheat

Tomato is not supported.

## Package location

Final archive:

```text
outputs/AgriSense_Phase2_Profit_ROI_Ready_7_Crops.zip
```

Extracted handoff:

```text
outputs/phase2_profit_roi_ready/AgriSense_Crop_Data_Handoff/
```

All paths below are relative to the extracted handoff root or repository root.

## Critical architecture rule

There are two separate data paths:

```text
Structured CSV/JSON records → Neon → scoring, calendar and financial tools

RAG JSONL chunks → embeddings/vector store → explanatory retrieval and citations
```

Never calculate yield, cost, revenue, profit, ROI, fertilizer quantity, irrigation quantity, or break-even by extracting a number from RAG text.

The normalized structured records are the numeric source of truth. RAG is for explanation, supporting context and citations only.

## File map

### Main structured dataset

| File | Records | Purpose | Suggested Neon destination |
|---|---:|---|---|
| `data/crops/crop_master.csv` | 7 | Canonical crop names, IDs, seasons, duration and risk | `crop_master` |
| `data/crops/crop_requirements.csv` | 22 | Soil, temperature, rainfall and other suitability requirements | `crop_requirements` |
| `data/crops/crop_calendar.csv` | 17 | Season activities and timing | `crop_calendar` |
| `data/crops/fertilizer_schedule.csv` | 36 | Fertilizer rates, stages and application methods | `fertilizer_schedule` |
| `data/crops/irrigation_schedule.csv` | 15 | Irrigation stages, events and water requirements | `irrigation_schedule` |
| `data/crops/crop_costs.csv` | 31 | Cost components and complete production-cost records | `crop_costs` |
| `data/crops/expected_yields.csv` | 7 | Structured expected yield per crop | `expected_yields` |
| `data/crops/market_price_assumptions.csv` | 7 | Dated market/procurement/fallback prices | `market_price_assumptions` |
| `data/crops/financial_projections.csv` | 7 | Inspectable baseline calculations | Optional audit/reference table |
| `data/crops/source_manifest.csv` | 27 | Source registry used to resolve every source ID | `source_manifest` |
| `data/crops/validation_issues.csv` | 12 | Resolved issues and documented limitations | Optional audit table |

Use the ID column in each file as the natural upsert key:

```text
crop_id
requirement_id
calendar_id
fertilizer_id
irrigation_id
cost_id
yield_id
price_id
projection_id
source_id
issue_id
```

### Canonical application payload

```text
data/crops/normalized_crop_data.json
```

This is the Pydantic-compatible hierarchical representation. Its top-level fields are:

```text
schema_version
generated_at
standard_units
provenance_policy
calculator_policy
crops
source_manifest
validation_issues
```

Each `crops[]` object contains:

```text
crop_id
crop
crop_name_bn
scientific_name
category
primary_season
growth_duration
requirements
calendar
fertilizer_schedule
irrigation_schedule
costs
expected_yields
market_price_assumptions
financial_projection
financial_readiness
```

The CSV and normalized JSON values are automatically checked for consistency. For database ingestion, use the normalized JSON if the backend expects nested Pydantic objects; use the CSV files if Neon uses normalized relational tables.

Do not independently edit one representation. Regenerate or update both, then run validation.

### RAG ingestion files

Preferred embedding input:

```text
data/crops/rag_ready_chunks.jsonl
```

Reviewable CSV copy:

```text
data/crops/rag_ready_chunks.csv
```

There are 42 chunks: six explanatory chunks for each of the seven crops.

Every JSONL line contains:

```text
chunk_id
crop
crop_id
topic
season
language
content
keywords
source
source_title
organization
source_url
source_location
source_year
data_status
validation_status
calculator_source
notes
```

Required RAG metadata to store beside each embedding:

```text
chunk_id
crop_id
crop
topic
season
language
source
source_title
source_url
source_location
source_year
data_status
validation_status
calculator_source
```

`calculator_source` must remain `false`.

### Validation and documentation

| File | Purpose |
|---|---|
| `data/crops/README.md` | Short operating rules |
| `data/crops/validation_report.md` | Full data-quality and readiness result |
| `scripts/validate_crop_data.mjs` | Dataset validator |
| `tests/crop_data_validation.test.mjs` | Automated tests |
| `AgriSense_Crop_Data_Handoff.xlsx` | Human-review workbook with formula-backed projections |
| `sources/` | Included original source files |

## Recommended Neon ingestion order

Perform ingestion in a transaction or into staging tables first.

1. Validate the package.
2. Ingest `source_manifest.csv`.
3. Ingest `crop_master.csv`.
4. Ingest requirements, calendar, fertilizer and irrigation records.
5. Ingest cost, yield and price records.
6. Optionally ingest baseline financial projections for audit comparison.
7. Ingest validation issues if the application exposes provenance/quality status.
8. Commit only after row counts, foreign keys and source references pass.
9. Embed and ingest RAG chunks separately.

Expected minimum row counts:

```text
crop_master                  7
crop_requirements           22
crop_calendar               17
fertilizer_schedule         36
irrigation_schedule         15
crop_costs                  31
expected_yields              7
market_price_assumptions     7
financial_projections        7
source_manifest             27
rag chunks                  42
```

Use parameterized queries or the project's ORM. Do not construct SQL by concatenating CSV values.

Use database numeric/decimal types for monetary, yield and quantity fields. Do not store calculator values only as formatted strings.

## Null and provenance rules

- Empty numeric CSV cells become database `NULL`, never `0`.
- Never replace missing agricultural data with an LLM-generated number.
- Preserve `source`, `source_location`, `source_year`, `data_status`, `validation_status` and `notes`.
- Preserve `price_date`, `market_or_location` and `price_basis`.
- A source expression can contain multiple IDs separated by ` + `.
- Split composite source expressions and verify every component exists in `source_manifest`.
- Keep national averages, proxies and historical fallbacks clearly labelled.
- Do not remove negative profit records merely because they are negative.

## Financial-calculator source selection

For a selected crop, retrieve:

1. The `current_total_production_cost` row from `crop_costs`.
2. The selected positive, non-missing row from `expected_yields`.
3. The selected positive, non-missing row from `market_price_assumptions`.

Required compatible units:

```text
cost  = BDT_per_acre
yield = kg_per_acre
price = BDT_per_kg
```

The calculation gate is:

```python
allowed = (
    cost_exists
    and yield_exists
    and price_exists
    and cost_value > 0
    and yield_value > 0
    and price_value > 0
    and cost_unit == "BDT_per_acre"
    and yield_unit == "kg_per_acre"
    and price_unit == "BDT_per_kg"
)
```

If `allowed` is false:

```text
revenue = null
net_profit = null
roi = null
break_even_price = null
break_even_yield = null
calculation_status = BLOCKED
```

Do not return zero for a blocked calculation.

If `allowed` is true:

```python
revenue = expected_yield_kg_per_acre * market_price_bdt_per_kg
net_profit = revenue - total_cost_bdt_per_acre
roi_percent = net_profit / total_cost_bdt_per_acre * 100
break_even_price_bdt_per_kg = total_cost_bdt_per_acre / expected_yield_kg_per_acre
break_even_yield_kg_per_acre = total_cost_bdt_per_acre / market_price_bdt_per_kg
```

Runtime inputs must override the baseline input they replace. For example:

- a live DAM price replaces the stored planning price;
- revised weather may change yield/risk through an explicit model or rule;
- a new farm quote replaces the relevant cost input;
- changing farm size scales total farm values but must not silently change per-acre assumptions.

Always return the input record IDs and source IDs used in the calculation trace.

## RAG ingestion and retrieval rules

### Ingestion

1. Read `rag_ready_chunks.jsonl` one line at a time.
2. Validate required metadata.
3. Generate an embedding from `content`.
4. Store the content, embedding and metadata.
5. Use `chunk_id` as the idempotent upsert key.
6. Keep the embedding model name/version in ingestion metadata.

### Retrieval

Filter by `crop_id` when the chosen crop is known. Additional useful filters are:

```text
topic
season
language
validation_status
data_status
```

Recommended retrieval response:

```json
{
  "chunk_id": "chunk-0001",
  "crop_id": "aman-rice",
  "topic": "fertilizer",
  "content": "...",
  "score": 0.0,
  "source_ids": ["src-calendar-aman-rice"],
  "source_title": "...",
  "source_url": null,
  "source_location": "full poster",
  "validation_status": "accepted_by_project_owner"
}
```

The agent may cite retrieved chunks when explaining a recommendation. Tool calculations must query structured Neon records directly.

## Source resolution

For each structured record or RAG chunk:

1. Read its `source` field.
2. Split on ` + `.
3. Look up each resulting `source_id` in `source_manifest`.
4. Return the source title, organization, URL/local reference and page/worksheet.

Do not expose local operating-system paths in API responses. Manifest local paths are portable package-relative paths under `sources/`.

## Validation commands

Run from the handoff/repository root:

```bash
node scripts/validate_crop_data.mjs
node --test tests/crop_data_validation.test.mjs
```

Expected result:

```text
validator:
  ok = true
  handoff_ready = true
  errors = 0
  warnings = 0
  blockers = 0
  financial_input_complete_crops = 7
  roi_eligible_crops = 7

tests:
  pass = 14
  fail = 0
```

The tests specifically verify that:

- complete compatible inputs allow calculation;
- missing yield blocks calculation;
- missing price blocks calculation; and
- incompatible units block calculation.

## Phase 3 acceptance checklist

- [ ] All seven `crop_id` values exist in Neon.
- [ ] Child records reference a valid crop.
- [ ] Every source component resolves to `source_manifest`.
- [ ] Empty numeric cells remain `NULL`.
- [ ] Cost, yield and price units are preserved exactly.
- [ ] Calculator inputs come from structured tables.
- [ ] Projection math is recalculated in code, not copied blindly.
- [ ] Missing/incompatible inputs return a blocked result with null outputs.
- [ ] All 42 RAG chunks are embedded once and upserted by `chunk_id`.
- [ ] RAG metadata includes crop, topic, source and validation fields.
- [ ] RAG chunks retain `calculator_source=false`.
- [ ] API responses expose the record IDs and sources used.
- [ ] The agent trace shows structured queries, weather calls and returned values.
- [ ] No production migration is run automatically.
- [ ] No Neon credentials or secrets are committed.
- [ ] Validator and 14 tests pass after integration.

## Prompt to give Codex for Phase 3

Copy the following prompt into the teammate's Codex task:

```text
Implement Phase 3 Neon ingestion and RAG retrieval using the completed
AgriSense crop-data handoff.

First read:
- AGENTS.md if present
- project database/RAG specifications
- data/crops/PHASE3_RAG_NEON_IMPLEMENTATION_HANDOFF.md, or the supplied
  AgriSense_Phase3_RAG_Neon_Implementation_Handoff.md
- data/crops/README.md
- data/crops/validation_report.md
- data/crops/normalized_crop_data.json
- data/crops/source_manifest.csv
- data/crops/rag_ready_chunks.jsonl
- scripts/validate_crop_data.mjs
- tests/crop_data_validation.test.mjs

Use the existing project architecture and migration workflow. Do not redesign
the database unless the current schema cannot represent the supplied records.
Do not run production migrations, push or merge automatically.

Ingest all seven supported crops idempotently. Preserve nulls, units,
provenance and validation metadata. Use record IDs as upsert keys and resolve
all composite source IDs through source_manifest.

Use rag_ready_chunks.jsonl for embeddings and retrieval. Store crop_id, topic,
season, source, source_location, source_year, data_status, validation_status
and calculator_source as metadata. RAG chunks are explanatory only and must
never be parsed as calculator inputs.

Financial tools must query structured cost, yield and price records. Allow
revenue, profit, ROI and break-even only when:
- current total cost exists and is positive in BDT_per_acre
- expected yield exists and is positive in kg_per_acre
- market price exists and is positive in BDT_per_kg

Otherwise return null financial outputs with calculation_status=BLOCKED.
Never convert missing values to zero.

Use deterministic formulas:
- revenue = yield * price
- net profit = revenue - cost
- ROI = net profit / cost * 100
- break-even price = cost / yield
- break-even yield = cost / price

Return the structured record IDs and source IDs used in every calculation
trace. Add integration tests for idempotent ingestion, source resolution,
metadata filtering, complete calculations, missing inputs and incompatible
units.

Run:
node scripts/validate_crop_data.mjs
node --test tests/crop_data_validation.test.mjs

Report files changed, migrations created but not applied to production,
records ingested in the test/development database, tests run, blockers and
final Phase 3 readiness.
```
