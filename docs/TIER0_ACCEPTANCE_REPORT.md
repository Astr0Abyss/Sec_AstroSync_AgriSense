# AgriSense Tier 0 Acceptance Report

Date: 24 July 2026

Branch: `test/tier0-acceptance`

Environment: local application runtime plus approved Neon development only

## Verdict

All required Tier 0 acceptance checks passed. No Tier 1 or Tier 2 feature,
deployment, merge, production migration, or production database action was
performed.

## Acceptance results

| Area | Result | Evidence |
|---|---|---|
| RAG storage and retrieval | PASS | Real Neon `pgvector` retrieval returned the expected filtered chunks with source IDs, titles, organizations, content, and `calculator_source=false`. |
| RAG relevance evaluation | PASS | 20 of 20 crop/topic semantic queries returned their expected chunk at or above the configured similarity threshold using `text-embedding-3-large` with 1536 dimensions. |
| Empty and low-confidence RAG | PASS | Empty evidence produces no citations and a safe warning; below-threshold evidence preserves deterministic results and displays the warning. |
| RAG/finance isolation | PASS | A regression test injects false numeric claims into RAG prose and proves total cost still comes from the structured crop repository; the RAG source ID never enters finance source IDs. |
| Finance formulas | PASS | Cost, production, revenue, profit, ROI, break-even price, and break-even yield match the documented Decimal formulas. |
| Area normalization | PASS | Acre, hectare, bigha, and decimal scaling/normalization passed. |
| Finance validation | PASS | Missing values and incompatible units raise classified blocking errors rather than becoming zero. |
| Finance determinism | PASS | Repeated identical requests return byte-equivalent JSON-compatible results. |
| Intake and follow-ups | PASS | A browser journey began with only a location and received one targeted question at a time for farm size, soil, water, budget, and season. |
| Location, weather, and evidence | PASS | The ambiguous location interrupt was confirmed, then weather and RAG milestones completed before ranking. |
| Crop ranking | PASS | Three crop cards displayed score, risk, water need, estimated cost/profit, yield, score breakdown, assumptions, and structured source IDs. |
| Interrupt/resume | PASS | Crop selection resumed the same conversation/thread and retained the same trace/run boundary. Duplicate and stale selection behavior is covered by backend tests. |
| Calendar and finance UI | PASS | The completed browser flow displayed preparation, planting, fertilizer, irrigation, and harvest dates plus itemized finance, assumptions, ROI, and break-even price. |
| Citations and trace UI | PASS | Relevant citations and the trace ID displayed; the completed run exposed 21 sanitized graph/tool/retrieval/calculation/persistence steps. |
| SSE | PASS | All 11 canonical milestones appeared in order through `final_response_created` and `completed`; replay/deduplication/disconnect behavior passed automated tests. |
| Refresh persistence | PASS | Refresh restored the same thread, completed crop, dates, finance, citations, trace ID, and completed status. |
| Responsive UI | PASS | The completed view rendered at a 390-pixel viewport without horizontal overflow. |
| Secret leakage | PASS | No tracked secret path, generated build directory, private-key block, real credential, or environment file was found. Deliberate URL/password strings are limited to invalid-domain redaction tests. |
| Stale processes | PASS | The task-created API, Next.js, and browser processes were stopped; ports 3000, 3001, and 9222 had no remaining listener. |

## Verification commands

| Check | Result |
|---|---|
| Ruff | PASS — no issues |
| mypy | PASS — 68 source files |
| Full backend pytest without live configuration | PASS — 107 passed, 8 opt-in integrations skipped |
| Approved Neon development integration suite | PASS — 7 passed |
| Frontend lint | PASS |
| Frontend typecheck | PASS |
| Frontend tests | PASS — 16 passed |
| Frontend production build | PASS |
| Crop-data validator | PASS — 7 crops, 27 sources, 42 RAG chunks, 149 structured rows, zero blockers |
| 20-query real semantic RAG evaluation | PASS — 20/20 |
| Local browser farmer journey | PASS |
| No-secret-leakage scan and tests | PASS |

The eight skips in the environment-free backend run are intentional opt-in
checks: seven were rerun and passed with the approved Neon development
configuration, while the separate live public weather-provider smoke was not
rerun because it had already passed and no weather provider code changed.

## Issues found and fixed

1. Added an explicit empty-RAG regression path and safe-output assertions.
2. Added a poisoned-numeric-RAG test proving finance cannot consume RAG text.
3. Added an identical-input finance determinism regression test.
4. Added the previously missing 20-query real semantic retrieval evaluation
   set and required citation/threshold assertions.
5. Restored the generated `next-env.d.ts` development-path rewrite after
   verification so build output is not included in the acceptance change.

## Real versus mocked components

Real during the approved integration suite:

- Neon development PostgreSQL and `pgvector`
- 1536-dimensional OpenAI query embeddings
- relational seven-crop structured repositories
- farmer memory and result persistence
- PostgreSQL LangGraph checkpoint setup and resume
- typed production retrieval, deterministic ranking, calendar, and finance code

Real during the browser journey:

- Next.js UI, FastAPI routes, SSE parser/stream, controlled LangGraph workflow,
  same-thread interrupts, deterministic engines, result rendering, trace
  rendering, and refresh/session restoration

Mocked only at external boundaries in the browser and automated local flow:

- model-provider structured responses
- Nominatim coordinates
- Open-Meteo observations
- RAG evidence adapter
- in-memory local checkpoint/context/trace repositories

Those mocked boundaries are separately covered by production-adapter tests and
the approved Neon integration suite. Deterministic engines were not mocked.

## Remaining blockers

None for the bounded Tier 0 acceptance scope.

Crop-specific structured soil compatibility data remains a documented
non-blocking data improvement; the current engine exposes its neutral soil
assumption rather than inventing compatibility. Deployment, production
migrations, bdapps, and all Tier 1/Tier 2 work remain outside this report.
