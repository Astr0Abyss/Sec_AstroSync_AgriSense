# AgriSense final consolidation report

Date: 25 July 2026

Branch: `final/agrisense-consolidated`

## Outcome

Every fetched local and `origin/*` branch was inspected before integration.
The detailed comparison and decisions are recorded in
`docs/BRANCH_CONSOLIDATION_MATRIX.md`.

No whole branch was merged and no commit was cherry-picked:

- every branch except `origin/feat/crop-data` was already an ancestor or exact
  duplicate of the consolidation head;
- the validated crop payload from the one unique crop-data commit is already
  byte-identical in the consolidation branch;
- that mixed commit's legacy JavaScript validation path depends on restricted
  raw source originals and is superseded by the active Python handoff
  validator and deterministic engine tests, so the whole commit was skipped.

The pre-existing local patch was split by compatibility. The final tree keeps
bounded lifespan-managed embedding HTTP-client reuse, keeps weather and RAG as
separate traceable graph nodes, removes Gemini from active configuration and
routing, and retains the current fast OpenAI intake plus bounded same-provider
fallback policy.

The season-negation correction was already the consolidation head and remains
covered:

- `I do not want winter crops` leaves `target_season` unset;
- rejected seasons cannot be replaced by a model-invented season;
- `Not winter, I want Aman` resolves to `Kharif 2`;
- other explicitly stated farmer fields remain intact.

## Branch integration record

- Branches merged: none.
- Commits cherry-picked: none.
- Conflicts resolved: none; no merge/cherry-pick conflict state was created.
- Unique branch skipped: `origin/feat/crop-data` at `dd467b9d7699`, for the
  mixed/obsolete/raw-source reasons above.
- Deployment, production data, production migrations, `main`, and branch
  deletion were not touched.

## Migrations retained

The final tree retains one linear Alembic chain and no duplicate models or
revisions:

1. `20260724_0001_initial_foundation.py`
2. `20260724_0002_phase3_rag_crop_memory.py`
3. `20260725_0003_user_accounts.py`
4. `20260725_0004_nullable_activity_dates.py`
5. `20260725_0005_nullable_sowing_window_year.py`

## Verification

| Gate | Result |
|---|---|
| `git diff --check` | PASS |
| Ruff format | PASS — 119 files |
| Ruff lint | PASS |
| mypy | PASS — 73 source files |
| Focused intake/model/RAG tests | PASS — 77 |
| Focused database/API/tool/engine tests | PASS — 113, 1 intentional live-weather skip |
| Complete backend pytest | PASS — 184, 8 intentional opt-in integration/live-provider skips |
| Dedicated Tier 0 workflow regression | PASS — 26 |
| Frontend lint | PASS |
| Frontend typecheck | PASS |
| Frontend tests | PASS — 28 |
| Frontend production build | PASS — 9 routes generated |
| Tracked/non-ignored-untracked secret scan | PASS — 240 candidates, 239 text files scanned, one binary skipped |

The secret scan found one bearer-shaped value in an unchanged frontend test.
It is a synthetic test fixture, is identical to the reviewed branch head, and
was not introduced or modified by consolidation.

The eight backend skips are the existing opt-in Neon development and live
weather checks. No environment secret was read and no external database,
provider smoke, deployment, or migration action was authorized for this
consolidation.

## Known documentation input gap

`docs/IUTFINALSTRETCH_ANALYSIS_AND_ADAPTATION.md` was requested as an input but
does not exist in the working tree or in any fetched local branch, remote
branch, or tag. The consolidation used the available higher-priority scope,
architecture, LangGraph, API, task, mind-map, inventory, and Tier 0 acceptance
sources instead.
