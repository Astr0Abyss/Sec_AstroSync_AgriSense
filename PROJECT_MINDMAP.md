# AgriSense AI Project Mind Map

This map describes the repository as it exists on 25 July 2026. It separates
verified foundations from later design intent so planned features are never
reported as implemented. Phase 3 RAG and relational memory foundations are
verified against the approved Neon development database. The controlled Tier 0
LangGraph backend is implemented with PostgreSQL checkpoints, real service
adapters, crop-selection resume, persistence, safe SSE progress, and trace
capture. The responsive Next.js conversation and trace routes complete that
flow through the real API; production runtime paths contain no mock results.
The Vercel frontend, HTTPS FastAPI VPS service, authorized Neon target, CORS,
SSE proxy, and complete public farmer journey are production verified.
The intake/season/recovery corrections, account-owned saved-plan views, and
CropCare leaf screening described below are deployed. CropCare still requires
validation with representative field images before its screening quality can
be considered verified.

## Status legend

- **COMPLETE** — implemented and verified for its current bounded scope.
- **FOUNDATION** — schema, contract, placeholder, or integration boundary
  exists, but the end-to-end feature is not implemented.
- **PLANNED** — required for Tier 0 or a later numbered phase, with design
  documentation but no implementation yet.
- **DEFERRED** — explicitly outside Tier 0 or blocked until Tier 0 is stable.

## System architecture

```mermaid
flowchart LR
    U["Farmer / judge"] --> WEB["Next.js on Vercel<br/>COMPLETE"]
    WEB -->|"HTTPS + ordered SSE"| API["FastAPI on VPS<br/>COMPLETE"]
    API -->|"progress SSE"| SSE["Safe workflow progress<br/>COMPLETE backend"]
    SSE -.-> WEB
    API --> DB["Async SQLAlchemy + authorized Neon<br/>COMPLETE"]
    DB --> MIG["Alembic 0001 through 0005<br/>reviewed"]

    API --> GRAPH["Controlled LangGraph Tier 0 workflow<br/>COMPLETE backend"]
    GRAPH --> NODES["Intake, location, evidence, planning nodes<br/>COMPLETE"]
    NODES --> REGISTRY["Typed real service adapters<br/>COMPLETE"]
    GRAPH --> MEMORY["Postgres checkpoints + active thread<br/>COMPLETE"]
    GRAPH --> ACCOUNT["Robi/Airtel account + saved profile<br/>FOUNDATION (local UI verification pending)"]
    REGISTRY --> RAG["Nine-crop structured catalog + pgvector RAG<br/>CODE COMPLETE / DATA APPLY PENDING"]
    API --> GEO["Nominatim location API<br/>COMPLETE"]
    API --> WEATHER["Open-Meteo weather API<br/>COMPLETE"]
    REGISTRY --> CROP["Crop ranking engine<br/>COMPLETE"]
    REGISTRY --> PLAN["Season calendar engine<br/>COMPLETE"]
    REGISTRY --> FIN["Financial engine<br/>COMPLETE"]
    WEATHER --> RISK["Weather-risk engine<br/>COMPLETE"]
    GRAPH --> TRACE["Safe agent trace<br/>COMPLETE DB/API/UI"]
    GRAPH -.-> LS["Optional LangSmith debugging<br/>PLANNED"]

    API -. deferred .-> BD["bdapps CaaS<br/>NOT ACTIVE"]
    API --> DISEASE["CropCare leaf screening<br/>DEPLOYED"]
```

Solid arrows are implemented calls or bounded foundations. Dotted arrows show
planned or deferred integrations. The graph uses the real location, weather,
Neon pgvector, crop-ranking, finance, calendar, memory, persistence, and trace
boundaries. Automated tests replace model/provider HTTP only and retain the
real deterministic engines. Production infrastructure is deployed and
verified; bdapps remains untouched.

## Main folders and purposes

| Path | Status | Purpose |
|---|---|---|
| `apps/api/` | **COMPLETE** | FastAPI application, settings, middleware, health/readiness, location/weather routes, async database boundary, models, Alembic, and backend tests. |
| `apps/web/` | **COMPLETE** | Responsive Next.js App Router farmer workflow with real conversation/run/SSE/interrupt/result/trace APIs, authenticated profile hydration, and post-plan scheduling/scenario chat. Contract-shaped mocks exist only under frontend tests. |
| `packages/shared/` | **COMPLETE** | Small stable TypeScript health, readiness, error, agent-status, and trace-status contracts. |
| `data/rag/` | **COMPLETE** | Ignored raw/curated source boundary plus the seven-crop soil-evidence vector delta ingested into Neon development with real 1536-dimensional embeddings and duplicate-safe re-ingestion. |
| `data/phase2_crop_handoff/` | **COMPLETE IN REPOSITORY** | Nine-crop relational handoff with 192 core structured records, 42 legacy citation-ready chunks, crop-specific soil requirements, validation artifacts, and redistribution-safe metadata. Jute/Sesame are offered only after validated vector evidence is present in Neon. |
| `docs/` | **COMPLETE** | Architecture, Tier 0 acceptance, API, RAG, tools, finance, UX, testing, deployment, security, and backlog specifications. |
| `.github/workflows/` | **COMPLETE** | Phase 1 backend and frontend CI checks. |
| `scripts/` | **COMPLETE** | Local combined verification entry point. |
| `deployment/` | **COMPLETE** | Deployed Nginx, systemd, production preflight, health-check, and rollback artifacts. |
| `references/` | **COMPLETE** | Sanitized problem, infrastructure, and external-service references. |
| `tests/` | **FOUNDATION** | Reserved cross-application test boundary. |

## Feature-to-file map

| Feature | Status | Current files | Actual current boundary |
|---|---|---|---|
| FastAPI | **COMPLETE** | `apps/api/agrisense_api/main.py`, `api/router.py`, `api/routes/health.py`, `core/` | App factory, lifespan, `/health`, safe `/ready`, CORS, request IDs, structured logging, and standard errors. |
| Next.js | **COMPLETE** | `apps/web/app/`, `apps/web/components/`, `apps/web/lib/agent-api.ts`, `apps/web/lib/conversation-session.ts`, `apps/web/tests/` | The live conversation route creates a thread, accepts plain-language starts and replies, never guesses a missing farm-size unit, normalizes the backend's authoritative collected-intake snapshot, uses abortable mutations and SSE, polls/replays after disconnect with a bounded timeout, deduplicates canonical milestones, restores same-tab IDs and intake from versioned `sessionStorage`, and keeps Start over available even during reconnect recovery. Signup updates the shell immediately, fresh signed-in chats prefill the saved six-field farm profile, and completed plans retain a bounded assistant for source-backed fertilizer/irrigation schedules and deterministic scenarios. It handles location/crop interrupts and renders weather, three crops, score/finance assumptions, RAG citations, calendar, and trace ID. Trace loading is outside the farmer-visible result path. |
| Database / Alembic | **COMPLETE** | `db/base.py`, `db/session.py`, `db/models/entities.py`, `db/models/crop_data.py`, `alembic/env.py`, and revisions `20260724_0001` through `20260725_0005` | Revisions `0004` and `0005` permit legacy null activity dates. New Tier 0 runs persist either the farmer-confirmed planting date or the deterministic current/next sourced-window anchor. |
| Shared API contracts | **COMPLETE** | `schemas/common.py`, `schemas/agent.py`, `apps/web/lib/agent-api.ts`, `packages/shared/src/index.ts`, `docs/09_API_CONTRACT.md` | Health/readiness/error contracts and all Tier 0 agent safe-output variants are typed in Pydantic/OpenAPI and mirrored by strict frontend types. Unimplemented standalone plan/recommendation routes remain explicitly planned. |
| Active conversation memory | **COMPLETE** | `agent/checkpoint.py`, `agent/context.py`, `api/routes/conversations.py`, integration tests | `conversation_id` is the LangGraph `thread_id`; anonymous conversation/profile/message state, checkpoints, and final results support same-thread turns and same-tab restoration. |
| Cross-session farmer memory | **FOUNDATION** | `auth/`, `api/routes/auth.py`, `agent/context.py`, `memory/repository.py`, `apps/web/app/signup/`, `signin/`, `profile/` | Robi/Airtel signup, sign-in, profile editing, hashed/revocable sessions, reactive authenticated navigation, and automatic new-chat profile hydration are implemented; revision `0003` is applied to Neon development. Long-term outcome learning remains beyond this foundation. |
| Constrained farmer inputs | **COMPLETE** | `schemas/intake.py`, `schemas/account.py`, `agent/workflow.py`, `apps/web/components/account/`, `apps/web/components/chat/intake-chat.tsx` | Season, soil, water, and farm-size units use published choices. Close spelling mistakes are canonicalized deterministically; invalid categorical replies repeat the same targeted question with the available choices and are never guessed. |
| RAG | **COMPLETE** | `rag/`, `agent/services.py`, `agent/workflow.py`, `db/models/crop_data.py`, Phase 3 and Tier 0 tests | Neon development now contains the original 42 chunks plus seven source-backed soil-evidence chunks. The second vector-only ingestion created zero duplicates, and a filtered Aman-rice soil query returned the intended chunk at 0.834 similarity with resolved citations. Runtime retrieval reuses one lifespan-managed bounded embedding HTTP client, requests six initial and eight selected-crop candidates, and deduplicates/caps evidence before explanation. RAG remains explanation/citation-only and cannot feed finance calculations. |
| Weather / location APIs | **COMPLETE** | standalone routes plus `agent/services.py`, `agent/workflow.py` | Standalone APIs and graph adapters use Nominatim and Open-Meteo. Ambiguous locations interrupt for confirmation; a zero-result geocode clears only the unmatched location and asks for an upazila/district correction without discarding the other intake facts. Live typed values feed deterministic weather risk and are persisted as weather snapshots. |
| Crop ranking | **CODE COMPLETE / MIGRATION PENDING** | `engines/ranking.py`, `engines/repository.py`, `db/models/crop_data.py`, migration `20260725_0006`, persistence and tests | Crop-specific soil compatibility is scored from source-traceable relational records; missing records retain the explicit neutral fallback. Migration 0006 and the updated handoff must be applied before the records are active in Neon. |
| Finance | **COMPLETE** | `engines/finance.py`, `api/routes/finance.py`, `agent/workflow.py`, `agent/context.py`, Next.js workflow, tests | Decimal-only structured calculations are graph-wired, persisted, and rendered. The sourced total is exposed through eight editable, versioned default categories, and browser edits are recalculated by the backend endpoint. Missing or incompatible values block calculation; the LLM and browser cannot calculate outputs. |
| Season planning | **COMPLETE** | `engines/calendar.py`, `agent/workflow.py`, `agent/context.py`, Next.js workflow, tests | Dated structured calendars are graph-wired, weather-flagged, persisted, and rendered with source IDs. A missing farmer planting date is deterministically anchored to the current or next sourced window using the weather observation date and is labeled as an assumption. |
| Weather risk | **COMPLETE** | `engines/weather_risk.py`, `engines/schemas.py`, `tests/test_weather_risk_engine.py` | Deterministic codes cover heavy/moderate rain, irrigation reduction, fertilizer avoidance, high wind, high temperature, and stale weather data. |
| SSE progress stream | **COMPLETE** | `api/routes/agent.py`, `agent/workflow.py`, `tracing/repository.py`, `schemas/agent.py`, `apps/web/lib/agent-api.ts`, browser tests | One client atomically claims queued execution. Required milestones through `final_response_created` and the terminal event stream in order with strictly increasing live sequence numbers across same-run resume. Stable runs replay from the persisted live cursor and honor `Last-Event-ID`; queued/running reconnects poll instead of inventing replay state. Database failures roll back the request transaction before the run is marked failed, preventing a permanently running state. The frontend aborts readers on replacement/unmount, bounds reconnect polling, keeps Start over available, and semantically deduplicates milestone and trace events. |
| Intent router | **FOUNDATION** | `agent/routing.py`, `agent/intake.py`, `tests/test_intent_routing.py` | Deterministic routing covers intake, recommendations, crop selection, season plan, and follow-up. Missing required fields always take priority. No LLM fallback is implemented. |
| Internal Python tool registry | **COMPLETE** | `agent/services.py`, `engines/interfaces.py` | Typed in-process adapters connect the graph to real location, weather, RAG, crop, finance, and calendar services. Legacy mocks remain only for older isolated boundaries and are not used by the Tier 0 graph. |
| LangGraph | **COMPLETE** | `agent/state.py`, `workflow.py`, `checkpoint.py`, `context.py`, `model_routing.py` | One controlled `StateGraph` implements context, deterministic-first structured intake, missing fields, location confirmation, weather, RAG, season-safe ranking, crop interrupt/resume, calendar, finance, explanation, and persistence using PostgreSQL checkpoints. Valid structured replies skip model work; OpenAI intake/final outages use safe deterministic responses. Intake and final prompt JSON preserve farmer-language Unicode, while final context contains only the selected crop and bounded deduplicated evidence. |
| Language model | **COMPLETE** | `agent/model_routing.py`, `core/config.py`, `main.py`, routing tests | Fast structured intake uses OpenAI `gpt-5-mini` with minimal reasoning and an eight-second bound; final explanation uses streaming `gpt-5.6-luna` with none reasoning and low verbosity. `gpt-5.6-terra` is tried only after timeout, rate limit, or invalid structured output. No Gemini or NVIDIA provider is registered in the active runtime. Deterministic templates remain the safe all-provider fallback. |
| Agent trace | **COMPLETE** | `tracing/repository.py`, agent routes/workflow, `apps/web/components/chat/intake-chat.tsx`, integration tests | PostgreSQL `agent_runs`/`agent_steps` capture safe inputs/outputs, source metadata, timings, failures, provider/model/fallback metadata, and calculations; the live UI renders the sanitized persisted steps. Started states stream immediately over SSE, while settled steps are committed together at the graph boundary to avoid duplicate cross-region transactions. |
| LangSmith | **PLANNED** | `docs/01_FINAL_ARCHITECTURE.md` | Optional developer debugging only. It does not replace the application-owned judge trace and must not receive secrets or unnecessary farmer data. |
| bdapps | **DEFERRED / NOT ACTIVE** | historical `advanced_payment_intents` migration only | No OTP request, verification, or debit is performed by the application. |
| Weather-based pest screening | **CODE COMPLETE / AUTH REQUIRED** | `advanced/`, `/api/v1/advanced/pest-risk`, `/advanced` | Signed-in farmers run the deterministic screening directly without OTP or payment. This remains screening, not diagnosis. |
| Scenario simulation | **CODE COMPLETE / AUTH REQUIRED** | `advanced/service.py`, `/api/v1/advanced/scenarios/simulate`, `/advanced` | Signed-in farmers run deterministic scenarios directly without OTP or payment. |
| Image disease detection | **DEPLOYED SCREENING / FIELD VALIDATION REQUIRED** | `disease/`, `/api/v1/disease/screen`, `apps/web/app/disease-detection/`, bundled MobileNetV3 ONNX model | Signed-in farmers can screen one JPG/PNG/WEBP leaf against 16 trained classes from a saved plan or completed conversation. Uploads are size/type/ownership checked, processed in memory, and never stored. Low confidence or a crop/plan mismatch requests another photo; every result is labeled as screening and requires local expert confirmation before chemical treatment. Real field-image evaluation remains required. |

Planned module paths shown in architecture documents are design targets and
must not be assumed to exist until added to this map and `FILE_INVENTORY.md`.

## Database map

Phase 1 application tables are declared in `db/models/entities.py`. Phase 3
structured crop tables are declared in `db/models/crop_data.py`. Neon
development has both `20260724_0001` and `20260724_0002` applied.

| Responsibility | Tables | Status |
|---|---|---|
| Identity and farm | `users`, `user_sessions`, `farms`, `farm_profiles` | **FOUNDATION** for Robi/Airtel accounts and saved profiles; revision `0003` is applied to Neon development |
| Active conversation | `conversations`, `messages`, farm profile records, LangGraph-managed checkpoint tables | **COMPLETE** for anonymous Tier 0 turns |
| Account memory | `conversation_summaries`, `memory_facts` | **FOUNDATION**; writes require an authenticated non-anonymous subject |
| RAG | `rag_documents`, `rag_chunks` with `vector(1536)` | **COMPLETE** in Neon development |
| Structured crop source of truth | `crop_sources`, `crop_master`, `crop_requirements`, `crop_calendar`, `fertilizer_schedule`, `irrigation_schedule`, `crop_costs`, `expected_yields`, `market_price_assumptions`, `crop_financial_baselines`, `crop_validation_issues` | **COMPLETE** in Neon development |
| Agent trace | `agent_runs`, `agent_steps` | **COMPLETE** for Tier 0 backend |
| Safety boundary | `pending_confirmations` | **FOUNDATION** |
| External observations | `weather_snapshots` | **COMPLETE** for graph results |
| Recommendations | `crop_recommendations` | **COMPLETE** for graph results |
| Plans | `season_plans`, `season_activities` | **COMPLETE** for graph results |
| Finance | `financial_projections` | **COMPLETE** for graph results |
| Historical paid advanced actions | `advanced_payment_intents` | **INACTIVE / RETAINED FOR MIGRATION HISTORY** |

`DATABASE_URL` is the pooled async application connection.
`DATABASE_URL_DIRECT` is restricted to reviewed migrations, checkpointer
setup, and indexes. Runtime ingestion/retrieval uses `DATABASE_URL`. The
migrations handle `pgcrypto` and `vector`, contain no HNSW index, and have
explicit downgrades.

## API map

| Route | Status | Implementation |
|---|---|---|
| `GET /health` | **COMPLETE** | Process liveness only. |
| `GET /ready` | **COMPLETE** | Bounded database/extension readiness plus safe OpenAI configuration presence; no secret value is exposed. |
| `/api/v1` router boundary | **COMPLETE** | Authentication/profile, conversation, agent, location, and weather routes are registered in `api/router.py`. |
| `POST /api/v1/auth/signup`, `POST /api/v1/auth/signin`, `POST /api/v1/auth/signout` | **FOUNDATION** | Robi/Airtel-only accounts use scrypt password hashes and opaque revocable bearer sessions; live Neon verification is pending. |
| `GET/PUT /api/v1/profile` | **FOUNDATION** | Authenticated owners can read/update the six required farm facts; new authenticated conversations hydrate those values before intake. |
| `GET /api/v1/location/search` | **COMPLETE** | Separate validated `district` and `upazila` inputs, exact Bangladesh query construction, typed confirmation candidates, cache/rate limit, attribution, and sanitized provider failures. |
| `GET /api/v1/weather` | **COMPLETE** | Validated coordinates and 1–16 day range; Asia/Dhaka current/hourly/daily Open-Meteo data, raw units, staleness, attribution/provider metadata, and deterministic daily rain advice. |
| `POST /api/v1/finance/recalculate` | **COMPLETE** | Reloads active structured crop data and recalculates edited costs, yield, price, revenue, profit, ROI, and break-even values in deterministic backend code. |
| `POST /api/v1/conversations` | **COMPLETE** | Creates an anonymous user, farm, blank profile, and active conversation with `thread_id = conversation_id`. |
| `POST /api/v1/agent/runs` | **COMPLETE** | Creates a queued Tier 0 run with explicit intake, optional `reply_to_field`, confirmed location, and planting date. Canonical season aliases are normalized and confirmed structured values cannot be overwritten by model extraction. |
| `GET /api/v1/agent/runs/{run_id}` | **COMPLETE** | Returns safe status, results, failures, and model-routing metadata. |
| `GET /api/v1/agent/runs/{run_id}/events` | **COMPLETE** | Atomically claims queued execution, executes/resumes the checkpointed graph as ordered SSE, or canonically replays stable persisted milestones and the authoritative terminal boundary with `Last-Event-ID` filtering. |
| `GET /api/v1/agent/runs/{run_id}/trace` | **COMPLETE** | Returns the persisted safe run and ordered node/tool/retrieval/calculation/persistence steps. |
| `POST /api/v1/conversations/{conversation_id}/select-crop` | **COMPLETE** | Atomically validates and queues a same-thread `Command(resume=...)`; identical duplicates return the existing run while different or stale interrupt input is rejected. |
| `POST /api/v1/conversations/{conversation_id}/confirm-location` | **COMPLETE** | Validates an offered candidate and resumes ambiguous location confirmation. |
| `GET /api/v1/plans`, `GET /api/v1/plans/{plan_id}` | **COMPLETE** | Owner-scoped saved plan history/detail for the signed-in farmer, including activities and deterministic finance. Exact dates are returned when the farmer confirmed a planting date; otherwise the API restores deterministic timing windows from the completed run without inventing a calendar year. |
| `POST /api/v1/disease/screen` | **CODE COMPLETE** | Authenticated multipart leaf screening with 10 MB/type limits, saved-plan ownership validation, uncertainty handling, crop-match checking, and no image retention. |
| Season plan, finance, source, and trace routes | **PLANNED** | Contract only. |
| Payment quote/confirm/status routes | **DEFERRED** | Reserved until Tier 0 passes. |
| Disease/image routes | **OPTIONAL SCREENING** | Implemented outside the core Tier 0 acceptance path and still requires field-image validation. |

## Architecture decision status

### Retained direction

| Decision | Repository status |
|---|---|
| Next.js application on Vercel | **COMPLETE** at `https://agrisense-ai-tier0.vercel.app` |
| FastAPI application on the VPS | **COMPLETE** at `https://sec-agrisense.duckdns.org` |
| Neon PostgreSQL with `pgvector` | Phase 3 schema, data, embeddings, and filtered retrieval **COMPLETE** in development |
| Postgres-backed LangGraph checkpoints and memory | Anonymous same-thread checkpoints/result persistence **COMPLETE**; account-scoped reusable memory repositories **FOUNDATION** pending authentication |
| Deterministic weather, crop ranking, finance, and calendar tools | Services, graph integration, source linkage, and persistence **COMPLETE** |
| Controlled LangGraph workflow | Full Tier 0 backend and frontend workflow **COMPLETE**; autonomous multi-agent swarm **DEFERRED** |
| Judge-visible trace through DB, API, and UI | DB capture, backend APIs/SSE, and live UI rendering **COMPLETE** |

### Deferred architecture

| Decision | Status | Reason |
|---|---|---|
| Redis | **DEFERRED** | PostgreSQL owns Tier 0 checkpoints, memory, data, and RAG. |
| MCP for internal tools | **DEFERRED** | A typed in-process Python registry is the planned boundary. |
| Clerk / NextAuth | **DEFERRED** | Authentication is not required for the bounded Tier 0 demo flow, but it is required before reusable cross-session farmer memory can be enabled. |
| Celery / Dramatiq | **DEFERRED** | No separate background-job system is justified yet. |
| Prometheus / Grafana | **DEFERRED** | Application logging and traces are the current observability boundary. |
| WebSockets | **DEFERRED** | One-way workflow progress uses deployed SSE plus normal HTTP actions. |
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
| Next.js UI or styles | `pnpm --filter web lint`; `pnpm --filter web typecheck`; `pnpm --filter web test`; `pnpm --filter web build`; responsive/loading/unavailable visual check when UI behavior changes; for streaming/session changes, include fragmented-frame, abort cleanup, reconnect/replay, duplicate-event, failure-state, and refresh-restoration tests. |
| Shared contracts | Backend schema tests plus frontend lint, type-check, and build; confirm FastAPI/OpenAPI remains canonical for complex contracts. |
| Memory | Anonymous/account gate tests, repository unit tests, user/farm isolation, confirmed-fact overwrite protection, summary versioning, opt-in Neon integration, and LangGraph checkpoint resume. Confirm anonymous flows write no reusable facts/summaries. |
| RAG | Handoff count/null/source validation, fake 1536-dimensional embeddings in automated tests, idempotent second ingestion, pgvector cosine retrieval integration, filter/citation preservation, empty/low-confidence safety, calculator isolation, and the opt-in 20-query real semantic evaluation. |
| Weather | Deterministic provider fixtures, timeout/retry/error classification, raw value/unit preservation, attribution, snapshot persistence, and an opt-in Open-Meteo live smoke test. |
| Location/geocoding | Cache tests, one-request-per-second enforcement, identifying User-Agent, normalization, error handling, attribution, and an opt-in Nominatim smoke test. |
| Crop ranking | Canonical season aliases, incompatible-season filtering, insufficient-candidate recovery, soil, water, budget, weather-risk, source linkage, score-component, top-three, and deterministic-ordering tests. |
| Finance | Area scaling, price edits, validation, Decimal precision, low/base/high consistency, ROI, break-even, missing input, and unit-conversion tests. |
| Season planning | Sowing anchor, offsets, dependencies, date shifts, invalid windows, weather constraints, source linkage, and deterministic ordering tests. |
| LangGraph | Vague extraction, typed-reply model bypass, explicit-field merge protection, OpenAI outage follow-up/final fallback, missing-field behavior, no-tool follow-up, season correction, tool routing, crop-selection interrupt/resume, atomic claims, duplicate/stale-input rejection, limits, failure marking, checkpoint resume, disconnect persistence, and full Tier 0 end-to-end tests. |
| Agent trace | Event-to-action correspondence, sanitized inputs/outputs, no chain-of-thought/secrets/private data, timing/status capture, API retrieval, SSE ordering and uniqueness across resume, canonical replay/terminal behavior, and frontend rendering tests. |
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
