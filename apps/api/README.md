# AgriSense API

The API contains the async FastAPI/Neon foundation, the Phase 3 seven-crop
RAG/memory foundation, standalone Bangladesh location/weather APIs, the
deterministic engines, and the controlled Tier 0 LangGraph backend pipeline.
The graph uses the real location, weather, pgvector retrieval, crop-ranking,
finance, calendar, memory, persistence, and trace services.

Production: https://sec-agrisense.duckdns.org

## Requirements

- Python 3.12 or newer
- A pooled Neon PostgreSQL URL in `DATABASE_URL` for runtime traffic
- `vector` and `pgcrypto` installed in the selected Neon database
- An OpenAI key for GPT-5.6 Sol language tasks and real
  `text-embedding-3-large` ingestion/retrieval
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
- `GET /ready`: bounded `SELECT 1`, `vector`, `pgcrypto`, and OpenAI
  configuration-presence checks
- `GET /api/v1/location/search`: Bangladesh-only candidates from separate
  `district` and `upazila` query fields
- `GET /api/v1/weather`: Asia/Dhaka current, hourly, and daily forecasts for
  confirmed coordinates (`forecast_days` defaults to 7; range 1–16)
- `POST /api/v1/conversations`: create the anonymous user/farm/profile/
  conversation shell; `conversation_id` is also the graph `thread_id`
- `POST /api/v1/agent/runs`: create a queued intake workflow run
- `GET /api/v1/agent/runs/{run_id}`: read safe run status and output
- `GET /api/v1/agent/runs/{run_id}/events`: execute/replay ordered SSE progress
- `GET /api/v1/agent/runs/{run_id}/trace`: read safe ordered run/step trace
- `POST /api/v1/conversations/{conversation_id}/confirm-location`: resume an
  ambiguous-location checkpoint with one offered candidate
- `POST /api/v1/conversations/{conversation_id}/select-crop`: resume the same
  conversation/thread with one offered ranked crop

The agent routes require the application migrations and official LangGraph
PostgreSQL checkpoint tables. The conversation route creates the required
relational shell without a schema change. Opening the SSE route executes a
queued run. Incomplete intake asks one question for the
highest-priority missing field. A typed structured answer skips model work;
otherwise GPT-5.6 Sol extracts only explicitly stated missing values. Common
lakh/bigha and Rabi/Kharif aliases are normalized. Complete intake confirms location, fetches
weather and evidence, ranks three crops, then interrupts for the farmer's crop
selection. The selection route queues `Command(resume=...)`; reopening the same
run stream continues the same `conversation_id` thread through calendar,
finance, explanation, and persistence.

Season-incompatible crops are never exposed for selection. The current
validated data has at least three compatible records for Rabi. If another
season has fewer than three, the graph asks for a supported season correction
instead of failing later in the calendar.

Queued stream execution and waiting-run resume are claimed atomically. A
second concurrent stream connection replays state instead of executing the
same invocation, and an identical repeated crop selection safely returns the
existing queued, running, or completed run. A different or stale selection is
rejected. Live event sequence numbers remain strictly increasing across the
interrupt/resume boundary. If a stream client disconnects, the bounded
producer reaches and persists its next stable boundary so a reconnect can poll
the run and replay canonical milestones and terminal state. Stable replays
start after the persisted live-event cursor and honor the standard
`Last-Event-ID` header, which is explicitly allowed by CORS. Queued or running
runs emit no guessed replay state; reconnecting clients poll until the run
reaches a persisted boundary.

The required milestone event names are `intake_started`,
`missing_fields_detected`, `location_confirmed`, `weather_fetched`,
`rag_retrieved`, `crops_ranked`, `crop_selection_required`,
`season_plan_created`, `finance_calculated`, `final_response_created`,
`completed`, and `failed`.
Safe node/tool events are also emitted and persisted for judge-visible trace.

`DATABASE_URL_DIRECT` is used only by the idempotent
`setup_postgres_checkpointer` administration function. Runtime checkpoint
reads/writes use pooled `DATABASE_URL`. The setup creates only the official
LangGraph-managed checkpoint tables and is verified against Neon development;
it does not run Alembic or alter application tables.

The active language runtime uses OpenAI Responses API. Fast vague-input
extraction uses `gpt-5-mini` with minimal reasoning, strict structured output,
a 400-token limit, and an eight-second bound. Final explanations use
`gpt-5.6-luna` with none reasoning, low verbosity, streamed output, and a
600-token limit. `gpt-5.6-terra` is tried only after timeout, rate limit, or
invalid structured output. Requests use `store=false` and lifespan-managed
reusable HTTP clients. Intake skips OpenAI when validated structured input is sufficient.
An OpenAI intake outage returns the next deterministic targeted question; a
final-explanation outage returns the complete verified plan with deterministic
summary text. The model receives immutable outputs and cannot call or replace
the scoring, finance, or date engines.

OpenAI-compatible strict schemas are normalized before transport: every object
property is required while optional values remain nullable, defaults and
unsupported regex lookarounds are removed, and the returned payload is still
validated by the original Pydantic model. Responses payload parsing skips
reasoning items and selects the actual text block. Farmer-supplied BDT strings
are normalized deterministically before Decimal validation.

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

The real-database, memory, checkpointer, deterministic-engine, and Tier 0
persistence tests skip automatically when approved Neon development URLs are
absent. Development integration fixtures and checkpoints are deleted after
verification.
`tests/fixtures/rag_evaluation_cases.json` provides the 20-query acceptance
set. Its opt-in test uses real OpenAI query embeddings and approved Neon
development retrieval, requires every expected filtered chunk to meet
`RAG_MIN_SIMILARITY`, and verifies complete citation metadata.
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
When the farmer omits the optional planting date, the engine uses the weather
observation date to select the current or next sourced planting window and
returns a complete dated plan.
All four engines are wired into the LangGraph backend. Recommendation,
weather-snapshot, season-plan/activity, finance, active-conversation, and trace
records are persisted after a successful resumed run. Reusable memory facts
and summaries are written only for authenticated non-anonymous subjects; the
anonymous Tier 0 route does not create cross-session memory. The Next.js conversation page uses
the live run/SSE/location/crop/trace contracts and renders every Tier 0 result.

## Database conventions

Runtime code uses only `DATABASE_URL`, normalizing `postgres://` or
`postgresql://` to SQLAlchemy's async psycopg 3 dialect while preserving Neon
options such as `sslmode` and `channel_binding`. `DATABASE_URL_DIRECT` is
reserved for reviewed Alembic migrations and checkpointer/index administration.
Phase 3 runtime ingestion and retrieval use `DATABASE_URL`.

Domain models inherit from `agrisense_api.db.base.Base`. Alembic uses that
shared `Base.metadata`. The authorized production target is verified at
`20260724_0002`. Revision `20260725_0003` adds Robi/Airtel farmer accounts and
revocable sessions. Revision `20260725_0004` allows null activity dates when
the source supports a planting window but not an exact date. Revision
`20260725_0005` keeps the window year null until a farmer-confirmed planting
date can anchor the sourced month/day range. Production
migrations require explicit review and authorization.

The session dependency is `agrisense_api.db.session.get_db_session`. It owns
session cleanup but deliberately does not auto-commit; deterministic service or
repository code must define transaction boundaries explicitly.

On Windows, start the local API with `python scripts/run_local_api.py` from the
repository root. The runner selects the asyncio loop required by psycopg and
loads the ignored `.env.local` without printing its values.
