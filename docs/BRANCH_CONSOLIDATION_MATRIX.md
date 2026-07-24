# AgriSense branch consolidation matrix

Date: 25 July 2026

Baseline: `final/agrisense-consolidated` at `c62fd360a36f`

All local branches and all fetched `origin/*` branches were inspected. Unique
commit counts are calculated with:

```text
git rev-list --left-right --count final/agrisense-consolidated...<branch>
```

The `base-only` value records commits already present in the consolidation
branch but absent from the inspected branch. A branch with zero unique commits
is already contained in the consolidation history and must not be merged
again.

| Branch ref(s) | Head | Unique vs final (`base-only / branch`) | Important branch files | Migrations at head | Feature represented | Classification | Decision |
|---|---:|---:|---|---|---|---|---|
| `final/agrisense-consolidated`, `hotfix/tier0-season-negation`, `origin/hotfix/tier0-season-negation` | `c62fd360a36f` | `0 / 0` | `agent/workflow.py`, intake/workflow tests | `0001`–`0005` | Negated-season correction on top of the accepted Tier 0 system | Current / exact duplicate refs | Keep the consolidation ref; skip duplicate hotfix refs |
| `main`, `origin/main` | `bb110515bc63` | `1 / 0` | `agent/workflow.py`, account-security tests | `0001`–`0005` | Explicit season-alias preservation | Current ancestor | Skip; already integrated |
| `codex/tier0-intake-resilience` | `833093919889` | `6 / 0` | intake, context, model routing, services, state, workflow, docs | `0001`–`0002` | Resilient deterministic-first Tier 0 intake and recovery | Useful ancestor | Skip; already integrated and superseded by later fixes/migrations |
| `deploy/tier0-production`, `origin/deploy/tier0-production` | `0661d339b016` | `7 / 0` | deployment docs/config, intake and workflow fixes | `0001`–`0002` | Previously verified production deployment snapshot | Old deployment ancestor | Skip; do not redeploy or restore an old deployment copy |
| `test/tier0-acceptance`, `origin/test/tier0-acceptance` | `283faab39d6a` | `8 / 0` | Tier 0 workflow/finance/RAG tests, acceptance report | `0001`–`0002` | Complete Tier 0 acceptance evidence | Useful ancestor | Skip; tests/report already integrated |
| `fix/tier0-stream-resume`, `origin/fix/tier0-stream-resume` | `67863d4c5af7` | `9 / 0` | workflow, agent route, trace repository, SSE/frontend tests | `0001`–`0002` | Atomic stream claim, resume, replay, and trace stability | Useful ancestor | Skip; already integrated |
| `fix/tier0-api-integration`, `origin/fix/tier0-api-integration` | `74741d9c4602` | `10 / 0` | API schemas/routes, frontend agent client and conversation UI | `0001`–`0002` | Real frontend/backend Tier 0 contract integration | Useful ancestor | Skip; already integrated |
| `integration/tier0-complete`, `origin/integration/tier0-complete` | `89b6d788ff86` | `11 / 0` | workflow, conversations, local/real integration tests, docs | `0001`–`0002` | First complete backend Tier 0 integration | Integration ancestor | Skip; already integrated and superseded |
| `feat/langgraph-tier0-pipeline`, `origin/feat/langgraph-tier0-pipeline` | `e05bc2df9dc8` | `13 / 0` | checkpoint, context, routing, services, workflow, agent routes | `0001`–`0002` | Controlled single LangGraph Tier 0 workflow | Useful ancestor | Skip; already integrated |
| `feat/deterministic-engines`, `origin/feat/deterministic-engines` | `c494c8ad335c` | `14 / 0` | ranking, finance, calendar, units, weather-risk engines | `0001`–`0002` | Deterministic crop scoring, finance, and season planning | Useful ancestor | Skip; already integrated |
| `feat/weather-api-tools`, `origin/feat/weather-api-tools`, `origin/integration/phase1-3-checkpoint` | `8a2aeb0a1d95` | `15 / 0` | location/weather routes, Nominatim/Open-Meteo providers, tests | `0001`–`0002` | Bangladesh geocoding and real weather tooling | Useful ancestor / duplicate checkpoint ref | Skip; already integrated |
| `feat/rag-memory`, `origin/feat/rag-memory` | `3fea7190e233` | `16 / 0` | RAG, pgvector models/migration, memory repositories, tests | `0001`–`0002` | Neon pgvector RAG and account-gated memory foundation | Useful ancestor | Skip; already integrated |
| `feat/agent-intake-trace`, `origin/feat/agent-intake-trace` | `191b4b337039` | `17 / 0` | intake/routing/state/workflow skeleton, agent route/schema, trace tests | `0001` | Initial intake and judge-visible trace skeleton | Obsolete foundation ancestor | Skip; current workflow supersedes the skeleton |
| `feat/frontend-tier0-shell`, `origin/feat/frontend-tier0-shell` | `7200a1f39ec5` | `17 / 0` | Next.js pages, chat/trace/system components, frontend tests | `0001` | Initial responsive Tier 0 frontend shell | Useful ancestor | Skip; already integrated and superseded by live API/SSE work |
| `feat/foundation`, `origin/feat/foundation` | `649c74e5f694` | `18 / 0` | `PROJECT_MINDMAP.md`, final architecture | `0001` | Architecture documentation foundation | Obsolete documentation ancestor | Skip; current documentation supersedes it |
| `origin/feat/crop-data` | `dd467b9d7699` | `18 / 1` (`dd467b9`) | validated crop tables/chunks, legacy validator/test, raw source originals | `0001` | Verified seven-crop Phase 2 handoff | Mixed unique commit: current payload duplicate; legacy validator requires excluded raw originals and is superseded by the Python handoff validator | Skip the whole commit; retain the byte-identical current payload and active Python validation/tests, and continue excluding restricted/raw source originals |

## Migration decision

Retain exactly the single linear Alembic chain already present on the
consolidation branch:

1. `20260724_0001_initial_foundation.py`
2. `20260724_0002_phase3_rag_crop_memory.py`
3. `20260725_0003_user_accounts.py`
4. `20260725_0004_nullable_activity_dates.py`
5. `20260725_0005_nullable_sowing_window_year.py`

No inspected branch contains a migration newer than `0005`, and no unique
branch migration needs to be merged or recreated.

## Additional inspection notes

- The validated crop payload under `data/phase2_crop_handoff/data/crops/` is
  byte-identical between `origin/feat/crop-data` and the consolidation branch.
- The unique crop-data commit also contains a JavaScript validator/test that
  requires source spreadsheets, calendar images, and a large fertilizer source
  export to be committed. The active Python handoff validator and deterministic
  engine suites supersede that path without requiring restricted originals.
  The originals remain excluded because the current repository policy does not
  establish redistribution permission for them.
- `docs/IUTFINALSTRETCH_ANALYSIS_AND_ADAPTATION.md` does not exist in the
  working tree or in any fetched local branch, remote branch, or tag, so it
  could not be read or used as an integration source.
- The pre-existing uncommitted working-tree patch is not a branch. It contained
  shared HTTP-client and parallel weather/RAG experiments plus an outdated
  Gemini intake fallback. Review retained only bounded shared embedding-client
  reuse. Weather and RAG remain separate traceable graph nodes, and Gemini is
  not registered in the active Tier 0 model router.
