# SEC_AstroSync AgriSense AI

AgriSense AI is a controlled Tier 0 agricultural advisor for Bangladesh. It
takes an incomplete farmer request, asks only for missing facts, grounds the
decision in live weather and cited agricultural evidence, ranks at least three
crops deterministically, resumes after crop selection, and returns a dated
season plan and deterministic financial projection with a safe trace.

The current production release includes the consolidated farmer journey,
account-scoped saved plans, deterministic scenario simulation, fertilizer and
irrigation follow-up guidance, and CropCare leaf-disease screening. CropCare
uses a bundled 16-class MobileNetV3 model as a screening aid; it does not
replace local expert diagnosis or authorize chemical treatment. The
application does not implement bdapps payments.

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
- Nine-crop structured relational source data
- Deterministic crop ranking, season calendar, weather risk, and finance
- Ordered SSE progress and persisted `agent_runs` / `agent_steps` trace
- Account-owned saved plans with calendar and financial detail views
- In-memory leaf-image screening through the CropCare MobileNetV3 model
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
data/phase2_crop_handoff/    Validated nine-crop structured/RAG handoff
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
- `GET /api/v1/plans`
- `GET /api/v1/plans/{plan_id}`
- `POST /api/v1/finance/recalculate`
- `GET /api/v1/advanced/crops`
- `POST /api/v1/advanced/scenarios/simulate`
- `POST /api/v1/advanced/pest-risk`
- `POST /api/v1/disease/screen`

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
cover readiness, nine-crop repositories, pgvector retrieval with citation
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

## Presentation walkthrough

1. Open the [live farmer advisor](https://agrisense-ai-tier0.vercel.app/conversation)
   and begin with an incomplete request such as “What should I grow this
   season?”
2. Show that AgriSense asks only for missing farm facts, confirms location,
   calls real weather, and ranks three crops with inspectable score components
   and citations.
3. Select a crop and present the dated season plan, itemized deterministic
   finance, ROI, break-even values, and safe execution trace.
4. Sign in to demonstrate saved farmer facts and saved plans across sessions.
5. Open the [planning laboratory](https://agrisense-ai-tier0.vercel.app/advanced)
   for direct finance scenarios and weather-based pest-risk screening. These
   tools require a farmer account but do not request OTP or payment.
6. Optionally demonstrate CropCare as a non-diagnostic image screening aid,
   emphasizing that images are processed in memory and results require local
   expert confirmation.

Recommended presentation emphasis: deterministic calculations, real external
observations, source-backed recommendations, persisted state, and the visible
safe trace. Do not present CropCare as a laboratory diagnosis or claim bdapps
payment integration.

## Safety

The authorized production migration and deployment were completed on 24 July
2026. Routine verification must not reapply migrations, alter VPS/DNS, incur
billing, or push to `main`. See `RUNBOOK.md` before any infrastructure action.
