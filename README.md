# SEC_AstroSync AgriSense AI

**AgriSense AI - Autonomous Agricultural Advisor** helps a smallholder farmer
move from an incomplete request to a weather-grounded, source-grounded, costed
season plan.

This branch contains the Phase 1 foundation only. It intentionally does not
implement LangGraph orchestration, model calls, weather tools, RAG ingestion,
crop ranking, season planning, financial calculations, bdapps, or deployment.

## Foundation architecture

- Next.js and TypeScript frontend in `apps/web`
- Async FastAPI and Pydantic v2 backend in `apps/api`
- SQLAlchemy 2 async runtime foundation
- Alembic migration framework with a proposed, unapplied initial migration
- Original Phase 1 schema boundary containing the 18 tables listed in
  `TASKS.md`; additional full Tier 0 support tables remain later-phase work
- Neon PostgreSQL runtime boundary using `DATABASE_URL`
- Direct migration boundary using `DATABASE_URL_DIRECT`
- Stable small contracts in `packages/shared`; FastAPI OpenAPI remains the
  source for future generated application types
- Ruff, mypy, pytest, ESLint, TypeScript, production-build, and CI checks

The full Tier 0 definition of done remains in
`docs/02_TIER0_SCOPE_AND_ACCEPTANCE.md`.

## Repository layout

```text
apps/
  api/                 FastAPI service, tests, and Alembic
  web/                 Next.js App Router application
packages/
  shared/              Small stable frontend contracts
data/rag/
  raw/                 Ignored local source material
  curated/             Safe curated artifacts
deployment/
  nginx/               Reserved deployment boundary
  systemd/             Reserved deployment boundary
  scripts/             Reserved deployment boundary
scripts/               Local repository utilities
tests/                 Future cross-application tests
```

## Prerequisites

- Python 3.12 or newer
- Node.js 24
- pnpm
- A local ignored environment file based on `.env.example`

Never commit or print credentials. Runtime traffic uses the pooled Neon URL in
`DATABASE_URL`; Alembic uses only `DATABASE_URL_DIRECT`.

## Environment setup

From the repository root:

```powershell
Copy-Item .env.example .env
```

Fill the local `.env` outside Codex output. The API can start without database
credentials so `/health` remains a true liveness endpoint. `/ready` returns a
bounded not-ready response until the development database is configured and
its required extensions can be verified.

## Backend development

Create a local virtual environment and install the service:

```powershell
& 'C:\path\to\python3.12.exe' -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e "apps/api[dev]"
```

Run the API on the future VPS-compatible loopback address:

```powershell
python -m uvicorn agrisense_api.main:app --app-dir apps/api --host 127.0.0.1 --port 3001 --reload
```

Backend checks:

```powershell
python -m ruff check apps/api
python -m mypy apps/api/agrisense_api
python -m pytest apps/api/tests
```

Operational endpoints:

- `GET http://127.0.0.1:3001/health`
- `GET http://127.0.0.1:3001/ready`
- OpenAPI: `http://127.0.0.1:3001/openapi.json`

## Alembic

Inspect the proposed migration without applying it:

```powershell
python -m alembic -c apps/api/alembic.ini history
python -m alembic -c apps/api/alembic.ini heads
```

Create a future reviewed revision:

```powershell
python -m alembic -c apps/api/alembic.ini revision --autogenerate -m "describe change"
```

`alembic upgrade head` is intentionally not part of Phase 1 verification.
Applying any migration requires human review and approval first.

## Frontend development

Install the workspace and start Next.js:

```powershell
pnpm install
pnpm web:dev
```

Frontend checks:

```powershell
pnpm web:lint
pnpm web:typecheck
pnpm web:build
```

The browser reads only `NEXT_PUBLIC_API_URL`. Never place server credentials in
a `NEXT_PUBLIC_*` value.

## Complete local verification

After installing both dependency sets:

```powershell
.\scripts\verify.ps1
```

The optional live database readiness test is skipped when `DATABASE_URL` is not
present. A skipped test is not evidence that Neon connectivity works.

## Real versus mock

This table describes the intended product and must be updated as later phases
are completed.

| Component | Real / sourced / mock | Phase 1 status |
|---|---|---|
| API health/readiness | Real local code | Implemented in the foundation |
| Neon connection | Real when privately configured | Adapter and optional test only |
| Weather | Real Open-Meteo | Deferred |
| Geocoding | Real Nominatim | Deferred |
| Agricultural knowledge | Real public sources through RAG | Deferred |
| Crop scoring | Deterministic | Deferred |
| Finance | Deterministic | Deferred |
| SoilGrids | Optional real service | Deferred |
| bdapps CaaS | Sandbox/simulator | Deferred until Tier 0 is stable |
| Demo farmer | Mock | Deferred and must be labeled |

## Safety boundary

Phase 1 performs no push, deployment, VPS change, DNS change, production
database change, or Alembic upgrade. See `AGENTS.md` and `RUNBOOK.md` before
starting later work.
