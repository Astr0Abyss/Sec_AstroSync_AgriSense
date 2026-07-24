# AgriSense API

The API contains the async FastAPI/Neon foundation, a bounded LangGraph intake
and trace skeleton, the Phase 3 seven-crop RAG/memory foundation, and standalone
Bangladesh location/weather APIs. The RAG and real provider services are not
yet wired into the agent graph. Typed deterministic crop ranking, finance,
season-calendar, and weather-risk services are available under
`agrisense_api.engines` but remain outside the graph and HTTP API.

## Requirements

- Python 3.12 or newer
- A pooled Neon PostgreSQL URL in `DATABASE_URL` for runtime traffic
- `vector` and `pgcrypto` installed in the selected Neon database
- An OpenAI key for real `text-embedding-3-large` ingestion and retrieval
- Internet access for optional live Nominatim and Open-Meteo requests

Settings prioritize process environment variables and also support an ignored
local `.env` file in the current directory or repository root. Secret values
are optional at startup so `/health` remains available while dependencies are
unconfigured.

## Local setup

From `apps/api`:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

Copy values from the repository's placeholder-only `.env.example` into an
ignored local `.env`, or export them through your shell/process manager. Never
print or commit real values.

Run the API on the prepared local/VPS binding:

```powershell
.\.venv\Scripts\python -m uvicorn agrisense_api.main:app --host 127.0.0.1 --port 3001
```

The routes are:

- `GET /health`: process liveness only; no dependency calls
- `GET /ready`: bounded `SELECT 1`, `vector`, and `pgcrypto` checks
- `GET /api/v1/location/search`: Bangladesh-only candidates from separate
  `district` and `upazila` query fields
- `GET /api/v1/weather`: Asia/Dhaka current, hourly, and daily forecasts for
  confirmed coordinates (`forecast_days` defaults to 7; range 1–16)
- `POST /api/v1/agent/runs`: create a queued intake workflow run
- `GET /api/v1/agent/runs/{run_id}`: read safe run status and output
- `GET /api/v1/agent/runs/{run_id}/events`: execute/replay ordered SSE progress
- `GET /api/v1/agent/runs/{run_id}/trace`: read safe ordered run/step trace

The agent routes require the proposed initial migration and an existing
conversation row. Opening the SSE route executes a queued run. Incomplete
intake asks one question for the highest-priority missing field; complete
intake only reaches explicitly mocked downstream tools.

Location search uses an identifying, configurable `NOMINATIM_USER_AGENT`,
successful-result caching, and the public-service one-request-per-second
minimum. Weather responses preserve provider values/units, retrieval time,
staleness, attribution, and provider metadata. Every daily item with rain data
includes deterministic agricultural advice at the documented thresholds.
Both routes return standard safe 422 validation and sanitized 503 provider
error envelopes with request IDs.

`/ready` returns HTTP 503 with bounded statuses such as `not_configured`,
`not_checked`, `missing`, `invalid`, or `error` until every check passes. It
never returns a database URL, host, username, password, or API key.

## Verification

```powershell
.\.venv\Scripts\python -m ruff format --check .
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m mypy agrisense_api
.\.venv\Scripts\python -m pytest
```

The real-database readiness test skips automatically when `DATABASE_URL` is
absent. The memory integration test also skips without `DATABASE_URL` and
creates then deletes isolated development-only fixtures.
The location/weather suites mock both public providers. Their combined live
smoke test is opt-in with `AGRISENSE_RUN_LIVE_TESTS=1`.

## Phase 3 RAG commands

Run from the repository root with `PYTHONPATH=apps/api`. Database commands
require `APP_ENV=development` and reject non-Neon runtime targets.

```powershell
python -m agrisense_api.rag.cli ingest --handoff-root data/phase2_crop_handoff --dry-run
python -m agrisense_api.rag.cli ingest --handoff-root data/phase2_crop_handoff
python -m agrisense_api.rag.cli verify
python -m agrisense_api.rag.cli retrieve --query "mustard fertilizer" --crop-id mustard --topic fertilizer --top-k 3
```

Real ingestion uses `DATABASE_URL` and `OPENAI_API_KEY`. The importer preserves
blank values as null, upserts by natural IDs and content hashes, prevents
duplicate chunk content, and keeps RAG text out of numeric calculations.
Automated tests use deterministic fake 1536-dimensional embeddings.

## Deterministic engines

The service-level implementations are:

- `DeterministicCropRankingEngine`
- `DeterministicFinancialEngine`
- `DeterministicSeasonCalendarEngine`
- `DeterministicWeatherRiskEngine`
- `SqlAlchemyCropDataRepository`

They read only the relational Phase 3 crop tables. RAG chunks are never parsed
for numeric values. Financial arithmetic uses `Decimal`; missing values,
unsupported units, conflicting totals, incompatible seasons, and undated
required schedule records raise classified safe errors rather than becoming
zero.

Ranking evaluates every active crop and returns at least three complete
candidates with a stable score breakdown, assumptions, source IDs, weather
risks, and farm-size-scaled finance estimates. The current dataset has no
crop-specific structured soil compatibility rows, so confirmed soil receives a
transparent neutral component until sourced relational records are added.

The season-calendar engine uses structured planting windows, maturity ranges,
fertilizer totals, and irrigation offsets. The preparation lead time and
season-total fertilizer planning anchor are explicit deterministic assumptions.
No engine is wired into LangGraph, persistence routes, or the frontend in this
branch.

## Database conventions

Runtime code uses only `DATABASE_URL`, normalizing `postgres://` or
`postgresql://` to SQLAlchemy's async psycopg 3 dialect while preserving Neon
options such as `sslmode` and `channel_binding`. `DATABASE_URL_DIRECT` is
reserved for reviewed Alembic migrations and checkpointer/index administration.
Phase 3 runtime ingestion and retrieval use `DATABASE_URL`.

Domain models inherit from `agrisense_api.db.base.Base`. Alembic uses that
shared `Base.metadata`. Neon development is verified at `20260724_0002`; this
does not authorize production migration.

The session dependency is `agrisense_api.db.session.get_db_session`. It owns
session cleanup but deliberately does not auto-commit; deterministic service or
repository code must define transaction boundaries explicitly.
