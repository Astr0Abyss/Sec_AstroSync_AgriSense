# AgriSense AI Project Mind Map

This map describes the repository as it exists on 24 July 2026. It separates
verified Phase 1 code from later design intent so planned features are never
reported as implemented.

## Status legend

- **COMPLETE** — implemented and verified for the current Phase 1 scope.
- **FOUNDATION** — schema, contract, placeholder, or integration boundary
  exists, but the end-to-end feature is not implemented.
- **PLANNED** — required for Tier 0 or a later numbered phase, with design
  documentation but no implementation yet.
- **DEFERRED** — explicitly outside Tier 0 or blocked until Tier 0 is stable.

## System architecture

```mermaid
flowchart LR
    U["Farmer / judge"] --> WEB["Next.js web foundation<br/>COMPLETE"]
    WEB -->|"GET /health and /ready"| API["FastAPI foundation<br/>COMPLETE"]
    API -->|"progress SSE"| SSE["Safe workflow progress<br/>FOUNDATION"]
    SSE -.-> WEB
    API --> DB["Async SQLAlchemy + Neon boundary<br/>FOUNDATION"]
    DB --> MIG["Alembic 18-table proposal<br/>COMPLETE / unapplied"]

    API --> ROUTER["Deterministic-first intent router<br/>FOUNDATION"]
    ROUTER --> GRAPH["Controlled LangGraph workflow<br/>FOUNDATION"]
    GRAPH --> NODES["Intake + mock tool nodes<br/>FOUNDATION"]
    NODES --> REGISTRY["Typed mock tool registry<br/>FOUNDATION"]
    GRAPH -.-> MEMORY["Checkpoint + farmer memory<br/>FOUNDATION"]
    REGISTRY -.-> RAG["Agricultural RAG<br/>FOUNDATION"]
    REGISTRY -.-> GEO["Nominatim location tool<br/>PLANNED"]
    REGISTRY -.-> WEATHER["Open-Meteo weather tool<br/>PLANNED"]
    REGISTRY -.-> CROP["Deterministic crop ranking<br/>PLANNED"]
    REGISTRY -.-> PLAN["Deterministic calendar tool<br/>PLANNED"]
    REGISTRY -.-> FIN["Deterministic finance engine<br/>PLANNED"]
    GRAPH --> TRACE["Safe agent trace<br/>FOUNDATION"]
    GRAPH -.-> LS["Optional LangSmith debugging<br/>PLANNED"]

    API -.-> BD["bdapps CaaS<br/>DEFERRED"]
    API -.-> DISEASE["Disease detection<br/>DEFERRED"]
```

Solid arrows are implemented calls or bounded foundations. Dotted arrows show
planned or deferred integrations. The backend intake/trace skeleton does not
call model providers, real weather/location services, RAG, bdapps, or
production infrastructure.

## Main folders and purposes

| Path | Status | Purpose |
|---|---|---|
| `apps/api/` | **COMPLETE** | FastAPI application, settings, middleware, health/readiness routes, async database boundary, models, Alembic, and backend tests. |
| `apps/web/` | **COMPLETE** | Next.js TypeScript App Router foundation with responsive status and placeholder views. |
| `packages/shared/` | **COMPLETE** | Small stable TypeScript health, readiness, error, agent-status, and trace-status contracts. |
| `data/rag/` | **FOUNDATION** | RAG source manifest and ignored raw/curated data boundaries; no ingestion pipeline or corpus is implemented. |
| `docs/` | **COMPLETE** | Architecture, Tier 0 acceptance, API, RAG, tools, finance, UX, testing, deployment, security, and backlog specifications. |
| `.github/workflows/` | **COMPLETE** | Phase 1 backend and frontend CI checks. |
| `scripts/` | **COMPLETE** | Local combined verification entry point. |
| `deployment/` | **FOUNDATION** | Reserved Nginx, systemd, and deployment-script boundaries; nothing is deployed. |
| `references/` | **COMPLETE** | Sanitized problem, infrastructure, and external-service references. |
| `tests/` | **FOUNDATION** | Reserved cross-application test boundary. |

## Feature-to-file map

| Feature | Status | Current files | Actual current boundary |
|---|---|---|---|
| FastAPI | **COMPLETE** | `apps/api/agrisense_api/main.py`, `api/router.py`, `api/routes/health.py`, `core/` | App factory, lifespan, `/health`, safe `/ready`, CORS, request IDs, structured logging, and standard errors. |
| Next.js | **COMPLETE** | `apps/web/app/layout.tsx`, `page.tsx`, `globals.css` | Responsive App Router page with loading, available, unavailable, health, readiness, and placeholder navigation states. |
| Database / Alembic | **COMPLETE** | `db/base.py`, `db/session.py`, `db/models/entities.py`, `alembic/env.py`, `alembic/versions/20260724_0001_initial_foundation.py` | Async runtime connection and reviewed 18-table migration proposal. The Neon development database is still at base; no migration is applied. |
| Shared API contracts | **COMPLETE** | `schemas/common.py`, `packages/shared/src/index.ts`, `docs/09_API_CONTRACT.md` | Stable Phase 1 health/readiness/error contracts; later application routes remain specifications. |
| Memory | **FOUNDATION** | `db/models/entities.py`, initial migration, `docs/03_LANGGRAPH_AGENT_DESIGN.md`, `docs/04_DATABASE_RAG_MEMORY.md` | Conversation, summary, profile, and memory-fact tables exist in the proposal. Repositories and LangGraph checkpointing are not implemented. |
| RAG | **FOUNDATION** | `data/rag/`, `rag_documents` and `rag_chunks` models/migration, `docs/05_RAG_PIPELINE_AND_DATA.md` | `vector(1536)` storage and source-data boundaries exist. Extraction, embeddings, ingestion, retrieval, citations, and evaluation are planned. |
| Weather / location | **FOUNDATION** | `weather_snapshots` model/migration, `docs/07_TOOL_SPECIFICATIONS.md`, `references/WEATHER_SOIL_API_REFERENCE.md` | Weather persistence is proposed. Nominatim geocoding, caching/rate limiting, and Open-Meteo calls are planned. |
| Crop ranking | **FOUNDATION** | `crop_recommendations` model/migration, `docs/07_TOOL_SPECIFICATIONS.md` | Output persistence exists in the proposed schema; the deterministic scorer and source-backed crop profiles are planned. |
| Finance | **FOUNDATION** | `financial_projections` model/migration, `docs/08_FINANCIAL_ENGINE_SPEC.md` | Projection persistence and formula specification exist; deterministic Decimal calculations are planned. |
| Season planning | **FOUNDATION** | `season_plans` and `season_activities` models/migration, `docs/03_LANGGRAPH_AGENT_DESIGN.md` | Plan/activity persistence exists; the deterministic date engine and sourced activity templates are planned. |
| SSE progress stream | **FOUNDATION** | `api/routes/agent.py`, `agent/workflow.py`, `schemas/agent.py`, `docs/09_API_CONTRACT.md` | `GET /api/v1/agent/runs/{run_id}/events` executes a queued skeleton run and streams ordered safe node/tool/terminal events. Reconnect replay is supported; frontend integration and production disconnect/recovery testing remain planned. |
| Intent router | **FOUNDATION** | `agent/routing.py`, `agent/intake.py`, `tests/test_intent_routing.py` | Deterministic routing covers intake, recommendations, crop selection, season plan, and follow-up. Missing required fields always take priority. No LLM fallback is implemented. |
| Internal Python tool registry | **FOUNDATION** | `tools/interfaces.py`, `tools/mocks.py` | Typed, replaceable interfaces and deterministic mock fixtures exist for weather, crop ranking, finance, and calendar. Every output is marked mock; geocoding, RAG, and all real/deterministic domain implementations remain planned. |
| LangGraph | **FOUNDATION** | `agent/state.py`, `agent/workflow.py`, `agent/intake.py` | One controlled `StateGraph` routes intake to a single-field follow-up or explicit mock tool paths. PostgreSQL checkpointing, extraction, interrupts/resume, RAG, real tools, and full Tier 0 nodes remain planned. |
| Agent trace | **FOUNDATION** | `tracing/repository.py`, `api/routes/agent.py`, `agent/workflow.py`, `agent_runs` and `agent_steps` models/migration | SQL repository writes run/step status, safe inputs/outputs, source metadata, timings, and classified failures. Status/trace/SSE APIs exist and contact values are redacted. Development-database integration and frontend rendering remain planned. |
| LangSmith | **PLANNED** | `docs/01_FINAL_ARCHITECTURE.md` | Optional developer debugging only. It does not replace the application-owned judge trace and must not receive secrets or unnecessary farmer data. |
| bdapps | **DEFERRED** | `pending_confirmations` and `payment_transactions` models/migration, `docs/09_API_CONTRACT.md` | Persistence is only a safe future boundary. No quote, confirmation, debit, provider call, or payment endpoint exists. |
| Disease detection | **DEFERRED** | `docs/17_TIER1_TIER2_BACKLOG.md` | Pest/disease risk is Tier 1; image disease detection is Tier 2. No model, upload route, image store, or UI exists. |

Planned module paths shown in architecture documents are design targets and
must not be assumed to exist until added to this map and `FILE_INVENTORY.md`.

## Database map

All Phase 1 application tables are declared in
`apps/api/agrisense_api/db/models/entities.py` and created by the proposed,
unapplied `20260724_0001` migration.

| Responsibility | Tables | Status |
|---|---|---|
| Identity and farm | `users`, `farms`, `farm_profiles` | **FOUNDATION** |
| Conversation and memory | `conversations`, `messages`, `conversation_summaries`, `memory_facts` | **FOUNDATION** |
| RAG | `rag_documents`, `rag_chunks` with `vector(1536)` | **FOUNDATION** |
| Agent trace | `agent_runs`, `agent_steps` | **FOUNDATION** |
| Safety boundary | `pending_confirmations` | **FOUNDATION** |
| External observations | `weather_snapshots` | **FOUNDATION** |
| Recommendations | `crop_recommendations` | **FOUNDATION** |
| Plans | `season_plans`, `season_activities` | **FOUNDATION** |
| Finance | `financial_projections` | **FOUNDATION** |
| Future payment | `payment_transactions` | **DEFERRED** |

`DATABASE_URL` is the pooled async application connection.
`DATABASE_URL_DIRECT` is restricted to reviewed migrations, checkpointer
setup, ingestion, and indexes. The migration handles `pgcrypto` and `vector`,
contains no HNSW index, and has explicit table downgrades.

## API map

| Route | Status | Implementation |
|---|---|---|
| `GET /health` | **COMPLETE** | Process liveness only. |
| `GET /ready` | **COMPLETE** | Bounded database and extension readiness with safe statuses. |
| `/api/v1` router boundary | **FOUNDATION** | Agent routes are registered in `api/router.py`; other Tier 0 route groups remain planned. |
| Conversations and farm profile routes | **PLANNED** | Contract only in `docs/09_API_CONTRACT.md`. |
| `POST /api/v1/agent/runs` | **FOUNDATION** | Creates a queued `agent_runs` record using the existing PostgreSQL schema. Requires an existing conversation ID. |
| `GET /api/v1/agent/runs/{run_id}` | **FOUNDATION** | Returns safe run status/output/error fields. |
| `GET /api/v1/agent/runs/{run_id}/events` | **FOUNDATION** | Runs or replays the skeleton as ordered SSE; all downstream domain tools are mocks. |
| `GET /api/v1/agent/runs/{run_id}/trace` | **FOUNDATION** | Returns safe persisted run and ordered step records. |
| Recommendation and crop-selection routes | **PLANNED** | Contract only. |
| Season plan, finance, source, and trace routes | **PLANNED** | Contract only. |
| Payment quote/confirm/status routes | **DEFERRED** | Reserved until Tier 0 passes. |
| Disease/image routes | **DEFERRED** | Not part of the Tier 0 API contract. |

## Architecture decision status

### Retained direction

| Decision | Repository status |
|---|---|
| Next.js application on Vercel | Next.js **COMPLETE**; Vercel deployment **PLANNED** |
| FastAPI application on the VPS | FastAPI **COMPLETE**; VPS deployment **PLANNED** |
| Neon PostgreSQL with `pgvector` | Database and vector schema **FOUNDATION** |
| Postgres-backed LangGraph checkpoints and memory | Relational memory schema **FOUNDATION**; checkpointer **PLANNED** |
| Deterministic weather, crop ranking, finance, and calendar tools | Tool contracts/schema boundaries **FOUNDATION**; implementations **PLANNED** |
| Controlled LangGraph workflow | Intake/trace skeleton **FOUNDATION**; full Tier 0 workflow **PLANNED**; autonomous multi-agent swarm **DEFERRED** |
| Judge-visible trace through DB, API, and UI | DB capture and backend APIs **FOUNDATION**; development DB verification and UI integration **PLANNED** |

### Deferred architecture

| Decision | Status | Reason |
|---|---|---|
| Redis | **DEFERRED** | PostgreSQL owns Tier 0 checkpoints, memory, data, and RAG. |
| MCP for internal tools | **DEFERRED** | A typed in-process Python registry is the planned boundary. |
| Clerk / NextAuth | **DEFERRED** | Authentication is not required for the bounded Tier 0 demo flow. |
| Celery / Dramatiq | **DEFERRED** | No separate background-job system is justified yet. |
| Prometheus / Grafana | **DEFERRED** | Application logging and traces are the current observability boundary. |
| WebSockets | **DEFERRED** | One-way workflow progress uses planned SSE plus normal HTTP actions. |
| Separate vector database | **DEFERRED** | Neon `pgvector` remains the single retrieval store. |
| Autonomous multi-agent swarm | **DEFERRED** | One controlled LangGraph workflow with specialized nodes is required. |

## Tests required after changing each feature

Run commands independently and keep external/live checks opt-in. Never use
`alembic upgrade` as a routine verification command.

| Changed area | Required verification |
|---|---|
| Any backend Python | `python -m ruff format --check apps/api`; `python -m ruff check apps/api`; `python -m mypy apps/api/agrisense_api`; relevant pytest file; full `python -m pytest apps/api/tests` before handoff. |
| FastAPI routes, errors, CORS, logging, or middleware | Backend baseline plus route tests, error-envelope tests, request-ID tests, CORS tests, import/startup smoke, `/health`, and safe `/ready`. |
| Settings or database URL handling | Backend baseline plus `test_config.py`, `test_database_url.py`, and redaction/not-configured readiness cases. Use an approved development connection only for optional integration checks. |
| Models or Alembic | Backend baseline; review model/migration parity and downgrade order; `alembic history`; `alembic heads`; read-only `alembic current` against development when approved. Applying a migration requires separate approval. |
| Next.js UI or styles | `pnpm --filter web lint`; `pnpm --filter web typecheck`; `pnpm --filter web build`; responsive/loading/unavailable visual check when UI behavior changes. |
| Shared contracts | Backend schema tests plus frontend lint, type-check, and build; confirm FastAPI/OpenAPI remains canonical for complex contracts. |
| Memory | Repository unit tests, confirmed-fact overwrite protection, conversation summary tests, LangGraph checkpoint resume, and cross-conversation long-term memory integration test. |
| RAG | Extraction/chunk/metadata unit tests, deterministic fixtures, pgvector insertion/cosine retrieval integration test, citation preservation, low-confidence refusal, and the 20-query retrieval evaluation set. |
| Weather | Deterministic provider fixtures, timeout/retry/error classification, raw value/unit preservation, attribution, snapshot persistence, and an opt-in Open-Meteo live smoke test. |
| Location/geocoding | Cache tests, one-request-per-second enforcement, identifying User-Agent, normalization, error handling, attribution, and an opt-in Nominatim smoke test. |
| Crop ranking | Season, soil, water, budget, weather-risk, source linkage, score-component, top-three, and deterministic-ordering unit tests. |
| Finance | Area scaling, price edits, validation, Decimal precision, low/base/high consistency, ROI, break-even, missing input, and unit-conversion tests. |
| Season planning | Sowing anchor, offsets, dependencies, date shifts, invalid windows, weather constraints, source linkage, and deterministic ordering tests. |
| LangGraph | Missing-field behavior, no-tool follow-up path, tool routing, crop-selection interrupt/resume, retry/step/tool limits, failure paths, checkpoint resume, and full Tier 0 end-to-end tests. |
| Agent trace | Event-to-action correspondence, sanitized inputs/outputs, no chain-of-thought/secrets/private data, timing/status capture, API retrieval, SSE ordering, and frontend rendering tests. |
| bdapps | Only after Tier 0 approval: confirmation gate, permission denial, idempotency, retry safety, amount validation, sanitized receipt, sandbox-only provider tests, and proof that no debit occurs without explicit approval. |
| Disease detection | Only after backlog approval: file/type/size validation, privacy and retention tests, labeled evaluation data, confidence/uncertainty behavior, agronomist escalation, adversarial image tests, and no unsupported diagnosis. |

## Change workflow

1. Read `AGENTS.md`, this file, the governing specification, and the relevant
   implementation/tests before editing.
2. Confirm the feature status above; do not implement **PLANNED** or
   **DEFERRED** work under a foundation-only task.
3. Update this map when a feature boundary, owner file, route, table, status,
   or required test changes.
4. Update `TASKS.md`, `FILE_INVENTORY.md`, and affected documentation.
5. Review Git status/diffs and tracked filenames for secrets and generated
   output before every commit.
