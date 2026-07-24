# File Inventory

This inventory lists the intentional, non-ignored Phase 1 repository files.
Credential-bearing local text files, generated dependencies/builds, the
official problem PDF, and the unsanitized VPS reference remain local-only
through `.gitignore`.

## Root and automation

- `.env.example`
- `.github/workflows/ci.yml`
- `.gitignore`
- `AGENTS.md`
- `FILE_INVENTORY.md`
- `PROJECT_MINDMAP.md`
- `README.md`
- `README_FIRST.md`
- `RUNBOOK.md`
- `TASKS.md`
- `package.json`
- `pnpm-lock.yaml`
- `pnpm-workspace.yaml`

## FastAPI application

- `apps/api/README.md`
- `apps/api/pyproject.toml`
- `apps/api/agrisense_api/__init__.py`
- `apps/api/agrisense_api/main.py`
- `apps/api/agrisense_api/api/__init__.py`
- `apps/api/agrisense_api/api/router.py`
- `apps/api/agrisense_api/api/routes/__init__.py`
- `apps/api/agrisense_api/api/routes/health.py`
- `apps/api/agrisense_api/core/__init__.py`
- `apps/api/agrisense_api/core/config.py`
- `apps/api/agrisense_api/core/errors.py`
- `apps/api/agrisense_api/core/logging.py`
- `apps/api/agrisense_api/core/middleware.py`
- `apps/api/agrisense_api/db/__init__.py`
- `apps/api/agrisense_api/db/base.py`
- `apps/api/agrisense_api/db/session.py`
- `apps/api/agrisense_api/db/models/__init__.py`
- `apps/api/agrisense_api/db/models/entities.py`
- `apps/api/agrisense_api/schemas/__init__.py`
- `apps/api/agrisense_api/schemas/common.py`

## Alembic

- `apps/api/alembic.ini`
- `apps/api/alembic/env.py`
- `apps/api/alembic/script.py.mako`
- `apps/api/alembic/versions/20260724_0001_initial_foundation.py`

## Backend tests

- `apps/api/tests/__init__.py`
- `apps/api/tests/conftest.py`
- `apps/api/tests/test_config.py`
- `apps/api/tests/test_cors.py`
- `apps/api/tests/test_database_url.py`
- `apps/api/tests/test_errors_and_middleware.py`
- `apps/api/tests/test_health.py`
- `apps/api/tests/test_real_database_readiness.py`

## Next.js application

- `apps/web/README.md`
- `apps/web/package.json`
- `apps/web/tsconfig.json`
- `apps/web/next-env.d.ts`
- `apps/web/next.config.ts`
- `apps/web/eslint.config.mjs`
- `apps/web/app/globals.css`
- `apps/web/app/layout.tsx`
- `apps/web/app/page.tsx`
- `apps/web/app/error.tsx`
- `apps/web/app/loading.tsx`
- `apps/web/app/not-found.tsx`
- `apps/web/app/conversation/page.tsx`
- `apps/web/app/recommendations/page.tsx`
- `apps/web/app/plans/[planId]/page.tsx`
- `apps/web/app/traces/[runId]/page.tsx`
- `apps/web/app/system/page.tsx`
- `apps/web/components/app-shell.tsx`
- `apps/web/components/fixture-notice.tsx`
- `apps/web/components/page-header.tsx`
- `apps/web/components/chat/intake-chat.tsx`
- `apps/web/components/crops/crop-comparison.tsx`
- `apps/web/components/calendar/season-calendar.tsx`
- `apps/web/components/finance/financial-projection.tsx`
- `apps/web/components/trace/agent-trace.tsx`
- `apps/web/components/system/system-status.tsx`
- `apps/web/components/states/state-gallery.tsx`
- `apps/web/components/states/state-panel.tsx`
- `apps/web/lib/mock-fixtures.ts`
- `apps/web/lib/use-sse-progress.ts`

## Shared contracts

- `packages/shared/README.md`
- `packages/shared/package.json`
- `packages/shared/src/index.ts`

## Data and repository scaffolding

- `data/rag/README.md`
- `data/rag/curated/.gitkeep`
- `data/rag/raw/.gitkeep`
- `data/rag/source-manifest.example.json`
- `deployment/README.md`
- `deployment/nginx/README.md`
- `deployment/scripts/README.md`
- `deployment/systemd/README.md`
- `scripts/README.md`
- `scripts/verify.ps1`
- `tests/README.md`

## Architecture and delivery documents

- `docs/00_PROJECT_STATUS_AND_DECISIONS.md`
- `docs/01_FINAL_ARCHITECTURE.md`
- `docs/02_TIER0_SCOPE_AND_ACCEPTANCE.md`
- `docs/03_LANGGRAPH_AGENT_DESIGN.md`
- `docs/04_DATABASE_RAG_MEMORY.md`
- `docs/05_RAG_PIPELINE_AND_DATA.md`
- `docs/06_MODEL_ROUTING_AND_COST.md`
- `docs/07_TOOL_SPECIFICATIONS.md`
- `docs/08_FINANCIAL_ENGINE_SPEC.md`
- `docs/09_API_CONTRACT.md`
- `docs/10_FRONTEND_UX_TRACE.md`
- `docs/11_TEST_EVALUATION_PLAN.md`
- `docs/12_DEPLOYMENT_PLAN.md`
- `docs/13_TEAM_24H_EXECUTION.md`
- `docs/14_CODEX_EXECUTION_PROMPTS.md`
- `docs/15_DEMO_SUBMISSION_PLAN.md`
- `docs/16_SECURITY_PRIVACY.md`
- `docs/17_TIER1_TIER2_BACKLOG.md`

## Sanitized references

- `references/PROBLEM_REQUIREMENTS_SUMMARY.md`
- `references/VPS_SERVER_CONFIGURATION_CURRENT.md`
- `references/WEATHER_SOIL_API_REFERENCE.md`
