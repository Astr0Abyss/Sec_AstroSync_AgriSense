# Codex Execution Prompts

Use these prompts sequentially. Do not send one giant request to build everything.

## Prompt 1 — Inspect, plan, and scaffold

```text
You are the senior implementation agent for SEC_AstroSync AgriSense AI.

Read in this order:
1. AGENTS.md
2. docs/00_PROJECT_STATUS_AND_DECISIONS.md
3. docs/01_FINAL_ARCHITECTURE.md
4. docs/02_TIER0_SCOPE_AND_ACCEPTANCE.md
5. docs/03_LANGGRAPH_AGENT_DESIGN.md
6. docs/04_DATABASE_RAG_MEMORY.md
7. docs/09_API_CONTRACT.md
8. TASKS.md
9. RUNBOOK.md

Inspect the repository before changing files.

Task: produce an implementation plan and scaffold only the Tier 0 foundation.

Create:
- apps/api FastAPI structure
- apps/web Next.js TypeScript structure
- Python dependency/project configuration
- backend settings validation
- GET /health and GET /ready
- async Neon connectivity layer
- Alembic foundation
- root README/development commands
- CI checks

Do not implement Tier 1, Tier 2, bdapps payment, crop scoring, or final UI yet.
Do not inspect or print secret values.
Do not apply migrations until showing the migration plan and receiving approval.

Acceptance:
- backend lint/type/test commands defined
- frontend lint/type/build commands defined
- health endpoint passes
- ready endpoint safely reports configuration/database state
- no secrets or unrelated files changed

At the end report files, commands, test results, assumptions, blockers, and the next bounded task.
```

## Prompt 2 — Database, LangGraph checkpointing, and memory

```text
Read AGENTS.md and docs/04_DATABASE_RAG_MEMORY.md.

Implement only the development database and persistence slice:
- SQLAlchemy models
- reviewed Alembic migration
- LangGraph AsyncPostgresSaver/checkpointer setup
- conversation_id as thread_id
- exact farm profile repositories
- long-term memory upsert with confirmation/source fields
- agent run/step trace repositories
- demo seed
- tests for checkpoint resume and persistent farm memory

Use DATABASE_URL for runtime and DATABASE_URL_DIRECT for migrations/setup.
Do not modify production.
Do not print URLs.
Show proposed migration and destructive statements before applying.
```

## Prompt 3 — RAG ingestion and retrieval

```text
Read docs/05_RAG_PIPELINE_AND_DATA.md and data/rag/source-manifest.example.json.

Implement only the RAG pipeline:
- source manifest validation
- PDF/text loaders
- cleanup and section-aware chunking
- metadata validation
- OpenAI embedding adapter using text-embedding-3-large with 1536 dimensions
- Neon pgvector insertion using direct connection
- vector plus metadata retrieval
- source/citation output
- deterministic fixtures
- 20-case retrieval evaluation harness

Do not answer from model memory when evidence is missing.
Do not commit raw PDFs.
Do not create HNSW yet.
```

## Prompt 4 — External tools and deterministic engines

```text
Read docs/07_TOOL_SPECIFICATIONS.md and docs/08_FINANCIAL_ENGINE_SPEC.md.

Implement:
- cached/rate-limited geocoding
- Open-Meteo weather adapter
- optional SoilGrids adapter behind feature flag
- deterministic crop scoring with transparent components
- deterministic financial calculator
- deterministic season-plan date engine
- Pydantic contracts, trace sanitization, tests, and fixtures

Do not call an LLM for arithmetic, ranking totals, or dates.
```

## Prompt 5 — Tier 0 LangGraph workflow

```text
Read docs/03_LANGGRAPH_AGENT_DESIGN.md and docs/02_TIER0_SCOPE_AND_ACCEPTANCE.md.

Implement the complete controlled Tier 0 StateGraph using the existing repositories/tools:
- load context
- structured intake extraction
- deterministic missing-field detection
- targeted follow-up
- geocoding
- weather
- RAG retrieval
- deterministic crop ranking
- human crop-selection interrupt/resume
- crop-specific RAG
- season planning
- financial projection
- cited explanation
- persistence
- safe trace streaming

Add provider router:
- OpenAI Responses API as the only active language provider, with fast
  structured intake and a bounded same-provider fallback
- deterministic intake/final wording when OpenAI is unavailable

Add step/tool/time limits and classified safe provider failure handling.
Do not expose chain-of-thought.
```

## Prompt 6 — Frontend Tier 0

```text
Read docs/09_API_CONTRACT.md and docs/10_FRONTEND_UX_TRACE.md.

Build the minimal judge-ready Next.js frontend:
- conversation/intake flow
- known/missing profile fields
- crop comparison and selection
- season calendar
- editable financial table
- weather evidence/attribution
- sources drawer
- live safe trace panel
- loading/error/resume states
- mobile responsive design

Do not add marketplace, vision, voice, or advanced dashboards.
```

## Prompt 7 — Integration, deploy, and release review

```text
Read RUNBOOK.md, docs/11_TEST_EVALUATION_PLAN.md, and docs/12_DEPLOYMENT_PLAN.md.

Perform a release integration without adding new features:
- run backend and frontend checks
- run Tier 0 end-to-end tests
- inspect for secrets
- prepare VPS release/systemd/Nginx files
- deploy without deleting the test service until health checks pass
- deploy frontend to Vercel
- run public smoke tests
- update README real-vs-mock table
- report unresolved risks honestly

Ask before production migrations, DNS, firewall, SSH, service replacement, or deletion.
```
