# File Inventory

This inventory lists the intentional, non-ignored repository files through the
Phase 3 RAG/memory foundation, location/weather APIs, deterministic engines,
the Tier 0 LangGraph pipeline, the integrated Next.js workflow, and the
production deployment artifacts. It also includes the final-main
intake/season/recovery and anonymous-memory resilience corrections and their
focused regression tests, plus the post-consolidation bounded RAG/prompt
hardening and its workflow regressions.
The bounded Tier 1/Tier 2 slice is owned by
`apps/api/agrisense_api/advanced/`, migration `20260725_0006`,
`apps/web/app/advanced/`, `apps/web/components/chat/voice-input-button.tsx`,
`apps/web/lib/advanced-api.ts`, and the nine-crop handoff additions.
Credential-bearing local text files, generated dependencies/builds, the
official problem PDF, and the unsanitized VPS reference remain local-only
through `.gitignore`.

## Root and automation

- `.env.example`
- `.github/workflows/ci.yml`
- `.gitignore`
- `.vercelignore`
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
- `vercel.json`

## FastAPI application

- `apps/api/README.md`
- `apps/api/pyproject.toml`
- `apps/api/agrisense_api/__init__.py`
- `apps/api/agrisense_api/main.py`
- `apps/api/agrisense_api/api/__init__.py`
- `apps/api/agrisense_api/api/router.py`
- `apps/api/agrisense_api/api/routes/__init__.py`
- `apps/api/agrisense_api/api/routes/agent.py`
- `apps/api/agrisense_api/api/routes/plans.py`
- `apps/api/agrisense_api/disease/__init__.py`
- `apps/api/agrisense_api/disease/routes.py`
- `apps/api/agrisense_api/disease/schemas.py`
- `apps/api/agrisense_api/disease/service.py`
- `apps/api/agrisense_api/disease/models/crop-disease-mobilenetv3.onnx`
- `apps/api/agrisense_api/schemas/plan.py`
- `apps/api/agrisense_api/api/routes/auth.py`
- `apps/api/agrisense_api/api/routes/conversations.py`
- `apps/api/agrisense_api/api/routes/health.py`
- `apps/api/agrisense_api/api/routes/location.py`
- `apps/api/agrisense_api/api/routes/weather.py`
- `apps/api/agrisense_api/api/routes/finance.py`
- `apps/api/agrisense_api/agent/__init__.py`
- `apps/api/agrisense_api/agent/checkpoint.py`
- `apps/api/agrisense_api/agent/context.py`
- `apps/api/agrisense_api/agent/intake.py`
- `apps/api/agrisense_api/agent/model_routing.py`
- `apps/api/agrisense_api/agent/routing.py`
- `apps/api/agrisense_api/agent/services.py`
- `apps/api/agrisense_api/agent/state.py`
- `apps/api/agrisense_api/agent/workflow.py`
- `apps/api/agrisense_api/auth/__init__.py`
- `apps/api/agrisense_api/auth/dependencies.py`
- `apps/api/agrisense_api/auth/security.py`
- `apps/api/agrisense_api/core/__init__.py`
- `apps/api/agrisense_api/core/config.py`
- `apps/api/agrisense_api/core/errors.py`
- `apps/api/agrisense_api/core/logging.py`
- `apps/api/agrisense_api/core/middleware.py`
- `apps/api/agrisense_api/db/__init__.py`
- `apps/api/agrisense_api/db/base.py`
- `apps/api/agrisense_api/db/session.py`
- `apps/api/agrisense_api/db/models/__init__.py`
- `apps/api/agrisense_api/db/models/crop_data.py`
- `apps/api/agrisense_api/db/models/entities.py`
- `apps/api/agrisense_api/engines/__init__.py`
- `apps/api/agrisense_api/engines/calendar.py`
- `apps/api/agrisense_api/engines/errors.py`
- `apps/api/agrisense_api/engines/finance.py`
- `apps/api/agrisense_api/engines/interfaces.py`
- `apps/api/agrisense_api/engines/ranking.py`
- `apps/api/agrisense_api/engines/records.py`
- `apps/api/agrisense_api/engines/repository.py`
- `apps/api/agrisense_api/engines/schemas.py`
- `apps/api/agrisense_api/engines/units.py`
- `apps/api/agrisense_api/engines/weather_risk.py`
- `apps/api/agrisense_api/memory/__init__.py`
- `apps/api/agrisense_api/memory/repository.py`
- `apps/api/agrisense_api/providers/__init__.py`
- `apps/api/agrisense_api/providers/nominatim.py`
- `apps/api/agrisense_api/providers/open_meteo.py`
- `apps/api/agrisense_api/rag/__init__.py`
- `apps/api/agrisense_api/rag/cli.py`
- `apps/api/agrisense_api/rag/embeddings.py`
- `apps/api/agrisense_api/rag/handoff.py`
- `apps/api/agrisense_api/rag/ingestion.py`
- `apps/api/agrisense_api/rag/retrieval.py`
- `apps/api/agrisense_api/rag/schemas.py`
- `apps/api/agrisense_api/schemas/__init__.py`
- `apps/api/agrisense_api/schemas/agent.py`
- `apps/api/agrisense_api/schemas/account.py`
- `apps/api/agrisense_api/schemas/common.py`
- `apps/api/agrisense_api/schemas/conversation.py`
- `apps/api/agrisense_api/schemas/intake.py`
- `apps/api/agrisense_api/schemas/location.py`
- `apps/api/agrisense_api/schemas/weather.py`
- `apps/api/agrisense_api/services/__init__.py`
- `apps/api/agrisense_api/services/location.py`
- `apps/api/agrisense_api/services/weather.py`
- `apps/api/agrisense_api/tools/__init__.py`
- `apps/api/agrisense_api/tools/interfaces.py`
- `apps/api/agrisense_api/tools/mocks.py`
- `apps/api/agrisense_api/tracing/__init__.py`
- `apps/api/agrisense_api/tracing/repository.py`

## Alembic

- `apps/api/alembic.ini`
- `apps/api/alembic/env.py`
- `apps/api/alembic/script.py.mako`
- `apps/api/alembic/versions/20260724_0001_initial_foundation.py`
- `apps/api/alembic/versions/20260724_0002_phase3_rag_crop_memory.py`
- `apps/api/alembic/versions/20260725_0003_user_accounts.py`
- `apps/api/alembic/versions/20260725_0004_nullable_activity_dates.py`
- `apps/api/alembic/versions/20260725_0005_nullable_sowing_window_year.py`

## Backend tests

- `apps/api/tests/__init__.py`
- `apps/api/tests/conftest.py`
- `apps/api/tests/support/__init__.py`
- `apps/api/tests/support/tracing.py`
- `apps/api/tests/support/crop_engines.py`
- `apps/api/tests/support/local_demo_app.py`
- `apps/api/tests/support/tier0.py`
- `apps/api/tests/fixtures/rag_evaluation_cases.json`
- `apps/api/tests/test_agent_workflow.py`
- `apps/api/tests/test_account_security.py`
- `apps/api/tests/test_frontend_api_contract.py`
- `apps/api/tests/test_config.py`
- `apps/api/tests/test_conversations.py`
- `apps/api/tests/test_conversation_context.py`
- `apps/api/tests/test_crop_ranking_engine.py`
- `apps/api/tests/test_cors.py`
- `apps/api/tests/test_database_url.py`
- `apps/api/tests/test_embedding_provider.py`
- `apps/api/tests/test_errors_and_middleware.py`
- `apps/api/tests/test_financial_engine.py`
- `apps/api/tests/test_health.py`
- `apps/api/tests/test_intake.py`
- `apps/api/tests/test_intake_schema.py`
- `apps/api/tests/test_intent_routing.py`
- `apps/api/tests/test_location.py`
- `apps/api/tests/test_local_tier0_e2e.py`
- `apps/api/tests/test_memory_repository.py`
- `apps/api/tests/test_model_routing.py`
- `apps/api/tests/test_calendar_engine.py`
- `apps/api/tests/test_phase3_handoff.py`
- `apps/api/tests/test_rag_ingestion.py`
- `apps/api/tests/test_rag_retrieval.py`
- `apps/api/tests/test_real_database_readiness.py`
- `apps/api/tests/test_real_deterministic_engines.py`
- `apps/api/tests/test_real_langgraph_checkpoint.py`
- `apps/api/tests/test_real_memory_repository.py`
- `apps/api/tests/test_real_rag_retrieval.py`
- `apps/api/tests/test_real_tier0_persistence.py`
- `apps/api/tests/test_weather.py`
- `apps/api/tests/test_weather_risk_engine.py`

## Next.js application

- `apps/web/app/signin/page.tsx`
- `apps/web/app/signup/page.tsx`
- `apps/web/app/profile/page.tsx`
- `apps/web/app/advanced/page.tsx`
- `apps/api/agrisense_api/advanced/payments.py`
- `apps/api/alembic/versions/20260725_0007_advanced_payment_intents.py`
- `apps/web/app/disease-detection/page.tsx`
- `apps/web/components/account/profile-fields.tsx`
- `apps/web/components/account/saved-plans.tsx`
- `apps/web/components/chat/post-plan-assistant.tsx`
- `apps/web/components/chat/voice-input-button.tsx`
- `apps/web/components/disease/disease-checker.tsx`
- `apps/web/lib/account-api.ts`
- `apps/web/lib/advanced-api.ts`
- `apps/web/lib/auth-session.ts`
- `apps/web/lib/disease-api.ts`
- `apps/web/lib/plan-api.ts`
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
- `apps/web/components/page-header.tsx`
- `apps/web/components/chat/intake-chat.tsx`
- `apps/web/components/trace/live-agent-trace.tsx`
- `apps/web/components/system/system-status.tsx`
- `apps/web/lib/agent-api.ts`
- `apps/web/lib/conversation-session.ts`
- `apps/web/vitest.config.ts`
- `apps/web/tests/setup.ts`
- `apps/web/tests/agent-api.test.ts`
- `apps/web/tests/account-api.test.ts`
- `apps/web/tests/authenticated-planning.test.tsx`
- `apps/web/tests/stream-resume.test.tsx`
- `apps/web/tests/tier0-results.test.tsx`
- `apps/web/tests/fixtures/tier0-results.ts`

## Shared contracts

- `packages/shared/README.md`
- `packages/shared/package.json`
- `packages/shared/src/index.ts`

## Data and repository scaffolding

- `data/rag/README.md`
- `data/rag/curated/.gitkeep`
- `data/rag/raw/.gitkeep`
- `data/rag/soil-evidence-supported-crops.jsonl`
- `data/rag/soil-evidence-source-manifest.csv`
- `data/rag/source-manifest.example.json`
- `data/phase2_crop_handoff/README.md`
- `data/phase2_crop_handoff/PHASE3_RAG_NEON_IMPLEMENTATION_HANDOFF.md`
- `data/phase2_crop_handoff/data/crops/README.md`
- `data/phase2_crop_handoff/data/crops/AgriSense_Crop_Data_Handoff.xlsx`
- `data/phase2_crop_handoff/data/crops/crop_calendar.csv`
- `data/phase2_crop_handoff/data/crops/crop_costs.csv`
- `data/phase2_crop_handoff/data/crops/crop_master.csv`
- `data/phase2_crop_handoff/data/crops/crop_requirements.csv`
- `data/phase2_crop_handoff/data/crops/expected_yields.csv`
- `data/phase2_crop_handoff/data/crops/fertilizer_schedule.csv`
- `data/phase2_crop_handoff/data/crops/financial_projections.csv`
- `data/phase2_crop_handoff/data/crops/irrigation_schedule.csv`
- `data/phase2_crop_handoff/data/crops/market_price_assumptions.csv`
- `data/phase2_crop_handoff/data/crops/normalized_crop_data.json`
- `data/phase2_crop_handoff/data/crops/rag_ready_chunks.csv`
- `data/phase2_crop_handoff/data/crops/rag_ready_chunks.jsonl`
- `data/phase2_crop_handoff/data/crops/source_manifest.csv`
- `data/phase2_crop_handoff/data/crops/validation_issues.csv`
- `data/phase2_crop_handoff/data/crops/validation_report.md`
- `deployment/README.md`
- `deployment/nginx/README.md`
- `deployment/nginx/sec-agrisense.conf`
- `deployment/scripts/README.md`
- `deployment/scripts/health-check.sh`
- `deployment/scripts/production_preflight.py`
- `deployment/scripts/rollback.sh`
- `deployment/systemd/README.md`
- `deployment/systemd/iut-agent-api.service`
- `scripts/README.md`
- `scripts/run_local_api.py`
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
- `docs/BRANCH_CONSOLIDATION_MATRIX.md`
- `docs/FINAL_CONSOLIDATION_REPORT.md`
- `docs/TIER0_ACCEPTANCE_REPORT.md`

## Sanitized references

- `references/PROBLEM_REQUIREMENTS_SUMMARY.md`
- `references/VPS_SERVER_CONFIGURATION_CURRENT.md`
- `references/WEATHER_SOIL_API_REFERENCE.md`
