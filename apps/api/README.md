# AgriSense API

Phase 1 provides the async FastAPI and Neon PostgreSQL foundation only. It does
not initialize LangGraph, call a model, run RAG, or apply a database migration.
The proposed initial migration contains the original 18-table Phase 1 schema;
the additional tables in the full Tier 0 data design remain later-phase work.

## Requirements

- Python 3.12 or newer
- A pooled Neon PostgreSQL URL in `DATABASE_URL` for runtime traffic
- `vector` and `pgcrypto` installed in the selected Neon database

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
- `/api/v1`: reserved prefix for later Tier 0 routes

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
absent. It is read-only and does not modify schemas or data.

## Database conventions

Runtime code uses only `DATABASE_URL`, normalizing `postgres://` or
`postgresql://` to SQLAlchemy's async psycopg 3 dialect while preserving Neon
options such as `sslmode` and `channel_binding`. `DATABASE_URL_DIRECT` is
reserved for reviewed Alembic migrations and ingestion jobs.

Domain models should inherit from `agrisense_api.db.base.Base`. Alembic must use
that shared `Base.metadata`. No migration is applied by this foundation.

The session dependency is `agrisense_api.db.session.get_db_session`. It owns
session cleanup but deliberately does not auto-commit; deterministic service or
repository code must define transaction boundaries explicitly.
