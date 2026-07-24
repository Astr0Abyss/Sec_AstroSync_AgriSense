# SEC_AstroSync AgriSense AI

AgriSense AI is a controlled Tier 0 agricultural advisor for Bangladesh. It
takes an incomplete farmer request, asks only for missing facts, grounds the
decision in live weather and cited agricultural evidence, ranks at least three
crops deterministically, resumes after crop selection, and returns a dated
season plan and deterministic financial projection with a safe trace.

The verified Tier 0 baseline is deployed from `deploy/tier0-production`. The
final `main` branch also contains OpenAI-only intake, season-recovery,
failure-reset, and memory-boundary corrections that are not deployed yet, so
the URLs below must not be used to validate those corrections. The application
does not implement bdapps payments, disease detection, or any Tier 1/Tier 2
feature.

- Frontend: https://agrisense-ai-tier0.vercel.app
- Backend: https://sec-agrisense.duckdns.org
- Health: https://sec-agrisense.duckdns.org/health
- API docs: https://sec-agrisense.duckdns.org/docs

## Implemented architecture

- Responsive Next.js TypeScript App Router frontend in `apps/web`
- Async FastAPI/Pydantic API in `apps/api`
- One bounded LangGraph `StateGraph` with `conversation_id` as `thread_id`
- Neon PostgreSQL, pgvector RAG, active-conversation state, account-gated
  relational farmer-memory foundations, and PostgreSQL checkpoints
- Real Nominatim location confirmation and Open-Meteo weather adapters
- Seven-crop structured relational source data
- Deterministic crop ranking, season calendar, weather risk, and finance
- Ordered SSE progress and persisted `agent_runs` / `agent_steps` trace
- 1536-dimensional `text-embedding-3-large` RAG data in the authorized Neon
  target

Numeric calculations read only structured relational records. RAG text is used
only for agricultural explanations and citations. Missing or incompatible
values block calculations instead of becoming zero.

## Repository layout

```text
apps/api/                    FastAPI, LangGraph, data services, engines, tests
apps/web/                    Next.js live Tier 0 UI and labeled fixture previews
packages/shared/             Small stable frontend contracts
data/phase2_crop_handoff/    Validated seven-crop structured/RAG handoff
docs/                        Architecture, contracts, testing, and operations
deployment/                  Versioned systemd, Nginx, preflight, health, rollback
```

Read `AGENTS.md` and `PROJECT_MINDMAP.md` before changing any feature.

## Local setup

Prerequisites are Python 3.12+, Node.js 20.9+, and pnpm 11.9.

```powershell
python -m venv apps/api/.venv
apps/api/.venv/Scripts/python -m pip install -e "apps/api[dev]"
pnpm install --reporter=append-only
```

Copy variable names from `.env.example` into an ignored local environment file.
Never commit or print values. Runtime database traffic uses `DATABASE_URL`;
Alembic and approved checkpointer administration use `DATABASE_URL_DIRECT`.
The browser receives only `NEXT_PUBLIC_API_URL`.

Run the API and web app separately:

```powershell
apps/api/.venv/Scripts/python -m uvicorn agrisense_api.main:app --app-dir apps/api --host 127.0.0.1 --port 3001
pnpm web:dev
```

Open `http://127.0.0.1:3000/conversation` for the complete Tier 0 flow.

## Live API path

- `GET /health`
- `GET /ready`
- `POST /api/v1/conversations`
- `POST /api/v1/agent/runs`
- `GET /api/v1/agent/runs/{run_id}`
- `GET /api/v1/agent/runs/{run_id}/events`
- `GET /api/v1/agent/runs/{run_id}/trace`
- `POST /api/v1/conversations/{conversation_id}/confirm-location`
- `POST /api/v1/conversations/{conversation_id}/select-crop`
- `GET /api/v1/location/search`
- `GET /api/v1/weather`

The UI creates an anonymous conversation, accepts a vague request, sends
cumulative explicit intake plus the requested follow-up field, consumes the
SSE stream, and uses the same conversation/thread for
location and crop interrupts. It renders weather, ranked crops, citations,
calendar, finance, and trace from safe backend responses. Anonymous users get
same-thread/same-tab recovery but no reusable cross-session memory.

## Verification

Backend:

```powershell
apps/api/.venv/Scripts/python -m ruff check apps/api
apps/api/.venv/Scripts/python -m mypy apps/api/agrisense_api
apps/api/.venv/Scripts/python -m pytest apps/api/tests
apps/api/.venv/Scripts/python -m alembic -c apps/api/alembic.ini heads
apps/api/.venv/Scripts/python -m alembic -c apps/api/alembic.ini history
```

Frontend:

```powershell
pnpm --filter web lint
pnpm --filter web typecheck
pnpm --filter web test
pnpm --filter web build
```

Neon development integration tests are opt-in and reject non-Neon hosts. They
cover readiness, seven-crop repositories, pgvector retrieval with citation
metadata, checkpoint resume, memory isolation, and Tier 0 result persistence.
No test runs `alembic upgrade`.

## Real versus isolated fixtures

| Boundary | Status |
|---|---|
| Conversation route and complete Tier 0 UI | Real API/SSE path |
| Location and weather services | Real adapters; mocked HTTP in automated tests |
| Crop ranking, calendar, finance, weather risk | Real deterministic code |
| Neon data, RAG, memory, checkpoints | Real authorized production runtime |
| Model calls | OpenAI Responses API GPT-5.6 Sol; fake structured responses in automated tests |
| Standalone recommendation/plan/trace preview routes | Labeled UI fixtures |
| VPS, HTTPS, CORS, SSE proxy, Vercel | Deployed and live-journey verified |
| bdapps | Deferred / not performed |

## Safety

The authorized production migration and deployment were completed on 24 July
2026. Routine verification must not reapply migrations, alter VPS/DNS, incur
billing, or push to `main`. See `RUNBOOK.md` before any infrastructure action.
