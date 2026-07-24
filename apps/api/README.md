# AgriSense API

The API contains the async FastAPI/Neon foundation, a bounded LangGraph intake
and trace skeleton, and the Phase 3 seven-crop RAG/memory foundation. The
standalone RAG commands use OpenAI embeddings and Neon development; they are
not yet wired into the agent graph. Live weather, crop scoring, finance, and
calendar tools remain outside this phase.

## Requirements

- Python 3.12 or newer
- A pooled Neon PostgreSQL URL in `DATABASE_URL` for runtime traffic
- `vector` and `pgcrypto` installed in the selected Neon database
- An OpenAI key for real `text-embedding-3-large` ingestion and retrieval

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
- `POST /api/v1/agent/runs`: create a queued intake workflow run
- `GET /api/v1/agent/runs/{run_id}`: read safe run status and output
- `GET /api/v1/agent/runs/{run_id}/events`: execute/replay ordered SSE progress
- `GET /api/v1/agent/runs/{run_id}/trace`: read safe ordered run/step trace

The agent routes require the proposed initial migration and an existing
conversation row. Opening the SSE route executes a queued run. Incomplete
intake asks one question for the highest-priority missing field; complete
intake only reaches explicitly mocked downstream tools.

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
