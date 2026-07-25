# TASKS.md — Tier 0 Execution Board

Status legend: `[ ]` not started, `[-]` in progress, `[x]` complete, `[!]` blocked.

Phase 1 is complete. On 24 July 2026 the approved Neon development database
was migrated through `20260724_0002` for the Phase 3 RAG/memory foundation.
The Tier 0 backend and frontend are integrated, accepted, and deployed from
`deploy/tier0-production`. The public Vercel-to-VPS-to-Neon farmer journey was
completed and refresh persistence verified on 24 July 2026.
The deterministic-first intake, season-compatibility, anonymous-memory, and
clean-restart corrections are included in the verified final `main` branch;
deployment is not part of this change. Final verification: Ruff and mypy pass,
backend pytest reports
`129 passed, 8 skipped`, frontend lint/typecheck pass, frontend Vitest reports
`23 passed`, and the Next.js production build passes.

## Phase 0 — Confirm foundations

- [ ] Confirm repo opens on all three laptops
- [ ] Confirm branch ownership
- [x] Confirm `.env.local` is ignored
- [x] Confirm Neon development pooled/direct URLs work
- [x] Confirm DuckDNS resolves to VPS
- [x] Configure HTTPS for `sec-agrisense.duckdns.org`
- [x] Test OpenAI key with minimal Responses and strict structured-output calls
- [x] Verify vague-input extraction with OpenAI `gpt-5-mini`; it preserves
  explicitly stated fields and leaves an unstated farm size null
- [x] Route final explanations to `gpt-5.6-luna` and use `gpt-5.6-terra`
  only after timeout, rate limit, or invalid structured output
- [ ] Create OpenAI project spend alert/cap

## Phase 1 — Scaffold and shared contracts

- [x] Create `apps/web` Next.js TypeScript app
- [x] Create `apps/api` FastAPI app
- [x] Add root development commands/documentation
- [x] Add Pydantic settings with environment validation
- [x] Add `/health` and `/ready`
- [x] Add async Neon connectivity check
- [x] Add Alembic
- [x] Add versioned initial migration
- [x] Add shared JSON schemas or generated TypeScript client strategy
- [x] Add CI for backend tests and frontend build
- [x] Protect environment, credential, token, password, and private-key files
  through `.gitignore`
- [x] Verify the proposed migration matches the original 18-table Phase 1 list
- [x] Add repository-derived `PROJECT_MINDMAP.md` with feature status, ownership,
  architecture, database/API maps, and change-specific verification
- [x] Require reading and maintaining the project mind map before changes

### Phase 1 verification

- [x] Backend Ruff passes
- [x] Backend mypy passes
- [x] Backend tests pass (`26 passed`, `1` live-database test skipped)
- [x] FastAPI starts and serves safe local health/readiness responses
- [x] Frontend lint passes
- [x] Frontend type check passes
- [x] Frontend production build passes
- [x] Next.js production server starts and serves the foundation page
- [x] Phase 1 audit recorded `20260724_0001` as the then-single Alembic head
- [x] Confirm the Neon development branch was at base before its first approved migration
- [x] Run the optional readiness test against the configured Neon development branch

## Phase 2 — Database, checkpointing, and memory

- [x] Add LangGraph Postgres checkpointer setup
- [x] Use `conversation_id` as graph `thread_id`
- [x] Implement repositories for users/farms/farm_profiles, including the
  anonymous Tier 0 conversation-shell creation route
- [x] Implement Tier 0 repositories for conversations/messages/summaries
- [x] Implement long-term confirmed farmer-memory repository foundations
- [x] Gate reusable memory facts/summaries to authenticated non-anonymous
  subjects; anonymous users retain only active-conversation state
- [x] Connect Robi/Airtel account sign-up, sign-in, profile editing, and
  authenticated conversation hydration. The shell reacts to signup/signout
  session changes, new chats prefill all six saved farm fields, and focused
  frontend regressions cover both behaviors. Revision `20260725_0003` is
  applied to the approved Neon development target.
- [x] Restrict categorical farmer inputs to supported soil, water, season, and
  farm-size-unit choices; deterministically accept close spelling mistakes and
  loop on invalid values without inventing facts.
- [x] Add typed conversation-summary and confirmed-fact repository foundations
- [x] Verify PostgreSQL memory isolation by user and farm on Neon development
- [x] Implement agent run/step trace repository and skeleton workflow capture
- [x] Implement weather snapshot persistence
- [x] Implement crop recommendation persistence
- [x] Implement season plan/activity persistence
- [x] Implement financial projection persistence
- [ ] Add demo farmer seed
- [x] Add in-memory and Neon PostgreSQL short-term resume tests
- [x] Add long-term memory retrieval/isolation tests

## Phase 3 — RAG foundation

- [x] Finalize seven supported crops
- [x] Import the validated 27-entry source manifest
- [x] Accept the validated redistribution-safe Phase 2 handoff
- [ ] Implement PDF/text extraction
- [ ] Implement cleanup and section-aware chunking
- [x] Add metadata, source-resolution, duplicate, and null validation
- [x] Generate OpenAI `text-embedding-3-large` embeddings at 1536 dimensions
- [x] Insert 149 core structured rows, 16 documents, and 42 chunks into Neon development
- [x] Prove idempotency: second ingestion creates/updates zero records and embeddings
- [x] Implement typed vector retrieval with crop, topic, status, and top-k filters
- [x] Preserve source, year, unit, validation, location, and citation metadata
- [x] Verify filtered pgvector retrieval with a real development smoke test
- [x] Add and pass the 20-query real semantic retrieval evaluation set against
  approved Neon development with 1536-dimensional OpenAI query embeddings
- [x] Add threshold-based low-confidence warning behavior
- [x] Incrementally add seven source-backed soil-evidence chunks for the
  supported crop catalog without changing structured tables. Neon development
  created five documents, seven chunks, and seven real 1536-dimensional
  embeddings; the second ingestion created zero duplicates, and filtered
  citation retrieval passed.

## Phase 4 — External tools and deterministic engines

- [x] Implement cached Bangladesh-only Nominatim geocoding API with one-request-per-second enforcement
- [x] Implement Open-Meteo current, hourly, and daily forecast API with deterministic rain advice
- [x] Verify mocked provider failures use sanitized 503 envelopes and invalid inputs use safe 422 envelopes
- [x] Run a live Mymensingh location-to-weather smoke test against both public providers
- [ ] Implement optional SoilGrids enrichment with strict rate limit
- [x] Implement source-backed relational crop repository
- [x] Implement deterministic crop ranking
- [x] Implement deterministic financial calculator
- [x] Implement dated season-plan builder
- [x] Persist sourced sowing-window boundaries without inventing a chosen
  planting date; relative activities may keep null scheduled dates through
  reviewed Alembic revision `20260725_0005`.
- [x] Implement deterministic weather-risk flags
- [x] Add unit normalization for acre/hectare, kg, BDT, mm, Celsius
- [x] Add transparent formulas, assumptions, score components, and source IDs
- [x] Wire real location, weather, RAG, ranking, finance, and calendar services
  into the controlled graph
- [x] Add crop-specific structured soil compatibility records and deterministic
  soil scoring with source IDs; migration 0006 and the updated handoff still
  require an explicitly approved Neon apply

## Phase 5 — LangGraph Tier 0 flow

- [x] Define the bounded intake/trace `AgriSenseState` skeleton
- [x] Implement relational context loader
- [x] Implement deterministic-first structured intake extraction with OpenAI
  only for vague or otherwise unstructured answers
- [x] Implement required-field detector
- [x] Implement one-field targeted follow-up node
- [x] Implement location confirmation and live weather nodes
- [x] Implement Neon RAG retrieval nodes
- [x] Implement deterministic crop ranking node
- [x] Implement crop selection interrupt/resume on the same conversation thread
- [x] Implement deterministic season planning node
- [x] Implement deterministic financial projection node
- [x] Implement strongest-configured-model explainability/final response node
- [x] Implement relational result and memory persistence node
- [x] Add graph-step, tool-call, total timeout, provider timeout, and retry limits
- [x] Stream all required safe Tier 0 milestone events plus node/tool trace events
- [x] Emit `final_response_created` before the completed terminal event
- [x] Atomically claim stream execution and same-thread interrupt resume
- [x] Keep live event sequences strictly increasing across interrupt/resume and
  reconstruct canonical persisted replay/terminal events
- [x] Make identical duplicate crop selection idempotent and reject stale or
  conflicting interrupt input
- [x] Add bounded OpenAI Responses routing with fast 400-token intake,
  600-token final/fallback output, `store=false`, and reusable HTTP connections
- [x] Return deterministic targeted intake/final responses when OpenAI is
  unavailable instead of failing an otherwise recoverable flow
- [x] Persist provider, model, latency, and token counts when available
- [x] Batch completed agent-step trace writes and use exit-durable LangGraph
  checkpointing to reduce cross-region Neon transactions. The same vague
  intake benchmark improved from 21.81 seconds to 11.67 seconds while
  preserving checkpoint resume, SSE order, and persisted judge trace.
- [x] Canonicalize Rabi/Kharif aliases and block season-incompatible crops
  before selection
- [x] Recover from fewer than three compatible structured records by asking
  for a supported season instead of failing the calendar
- [x] Recover from a zero-result Bangladesh geocode by clearing only the
  unmatched location and asking a targeted upazila/district correction while
  preserving the other five intake facts

### Independent intake/trace backend phase

- [x] Add validated farmer intake schema for all six official required fields
- [x] Add deterministic-first intent routing
- [x] Add one controlled LangGraph skeleton
- [x] Add PostgreSQL `agent_runs` / `agent_steps` repository integration
- [x] Add agent run, status, SSE, and trace routes
- [x] Add typed deterministic mocks for weather, crop ranking, calendar, and finance
- [x] Verify missing/complete intake, routing, SSE order, trace creation, and tool failure
- [x] Replace graph mocks with real typed service adapters; automated tests mock
  only model/provider boundaries and retain the real deterministic engines

## Phase 6 — Frontend Tier 0

- [x] Live farmer conversation with persistent conversation/thread creation
- [x] Real intake progress and one-field targeted follow-ups
- [x] Real three-crop comparison with deterministic score components
- [x] Live location confirmation and crop-selection interrupt/resume
- [x] Real dated season calendar/timeline rendering
- [x] Real itemized financial projection rendering; browser calculations remain
  intentionally disabled
- [x] RAG source/citation display with low-confidence warning
- [x] Real weather evidence display
- [x] Live SSE milestones and persisted judge-visible trace
- [x] Recover safely from an aborted workflow database transaction, bound
  reconnect polling, and keep Start over available during reconnect
- [x] Restore saved-plan activity timing windows for plans created without a
  farmer-confirmed planting date
- [x] Loading, empty, error, retry, and unavailable states
- [ ] Bengali/English text toggle if time remains
- [x] Mobile responsive layout
- [x] Remove mock results from every production runtime route; keep
  contract-shaped fixtures under frontend tests only
- [x] Connect strict frontend types to the typed Pydantic/OpenAPI Tier 0
  safe-output variants and existing live endpoints
- [x] Verify three crop cards, ranking breakdowns, finance assumptions, dated
  calendar activities, citations, and trace IDs with frontend tests
- [x] Connect progress streaming and verify ordering, failure, same-thread
  resume, sanitization, desktop rendering, and mobile responsiveness
- [x] Add abortable CRLF-safe stream parsing, cleanup, bounded poll/replay
  reconnect, and duplicate-milestone prevention
- [x] Honor `Last-Event-ID`, allow it through CORS, and semantically deduplicate
  replayed milestone, node, tool, input, and terminal events
- [x] Abort pending mutations and the active stream on navigation, guard late
  mutation resolution, recover from truncation, and keep first-run submission
  retryable after failure
- [x] Restore same-tab conversation/run IDs and explicit intake after refresh
  through versioned, secret-free `sessionStorage`
- [x] Accept colloquial follow-up text without premature browser validation;
  send `reply_to_field` so the backend can interpret only the requested fact
- [x] Never guess a missing farm-size unit, and replace the browser profile
  with the backend's authoritative sanitized intake snapshot after each run
- [x] Replace terminal “retry” replay with a clean Start over / Start a new
  plan path that clears the anonymous same-tab session
- [x] Add canonical season choices, examples, and plain-language input guidance
- [x] Keep trace loading outside the farmer-visible result critical path

## Phase 7 — Integration and production

- [x] End-to-end local backend flow with crop interrupt/resume and ordered SSE
- [x] End-to-end development database persistence/checkpoint flow
- [x] End-to-end local browser flow from incomplete intake through citations,
  season plan, finance, and safe trace
- [x] Verify disconnect cleanup, checkpoint resume, refresh restoration,
  duplicate crop selection safety, and failed-event presentation
- [x] Verify Neon development readiness, seven-crop repository, filtered RAG
  retrieval, checkpoint resume, memory isolation, and result persistence
- [x] Deploy FastAPI to VPS after isolated loopback verification
- [x] Configure and enable the hardened production systemd unit
- [x] Update Nginx upstream and disable SSE buffering
- [x] Configure HTTPS and exact-origin CORS
- [x] Deploy frontend to Vercel
- [x] Apply reviewed production migrations through `20260724_0002`
- [x] Confirm the authorized production target contains the verified structured
  crop data and pgvector RAG corpus
- [x] Run public health, CORS, SSE, provider, and complete farmer-journey smoke tests
- [ ] Verify reboot recovery
- [x] Verify no secrets in repository, responses, logs, or frontend build

## Phase 8 — Judging readiness

- [x] Complete all local and Neon development Tier 0 acceptance tests
- [x] Record the final farmer-journey, RAG, finance, refresh, trace, security,
  and real-versus-mocked evidence in `docs/TIER0_ACCEPTANCE_REPORT.md`
- [ ] Revisit bdapps CaaS only after explicit post-Tier-0 approval
  - [x] Require a valid farmer session before rendering `/advanced` or invoking
    the standalone finance-scenario and pest-risk actions
  - [ ] Add explicit per-run consent, OTP request/verification, stable
    external transaction IDs, stored receipts, and deterministic result release
  - [x] Add migration `0007` for account-owned advanced payment intents
  - [ ] Apply migration `0007` to an approved local/development database
  - [ ] Run one separately approved bdapps test-number OTP/debit smoke test
  - [ ] Replace the pest-risk page's bounded demonstration observations with
    the signed-in farm's latest real weather snapshot before production charging
- [x] Finish README real-vs-mock table
- [ ] Prepare four-minute demo
- [ ] Prepare two-to-three-minute Q&A
- [ ] Record backup demo after final build
- [ ] Freeze major features at T-4 hours
- [x] Prepare and push the clean verified final `main` branch with a backup tag

## Final branch consolidation

- [x] Fetch and inspect every local and `origin/*` branch.
- [x] Record head, unique commits, important files, migrations, feature,
  classification, and decision in `docs/BRANCH_CONSOLIDATION_MATRIX.md`.
- [x] Confirm all branch work except the mixed crop-data commit is already in
  the consolidation history.
- [x] Confirm the current crop payload is byte-identical to the unique
  crop-data branch while continuing to exclude restricted source originals.
- [x] Retain exactly one `Tier0Workflow`, one API route set, and Alembic
  revisions `0001` through `0005`.
- [x] Keep the season-negation correction and its farmer-field-preservation
  regressions.
- [x] Keep OpenAI-only active language routing and a lifespan-managed reusable
  embedding HTTP client.
- [x] Pass Ruff, mypy, 184 backend tests, 28 frontend tests, the frontend
  production build, and the dedicated Tier 0 workflow regression.
- [x] Complete tracked/non-ignored-untracked secret and generated-file review.

## Post-consolidation workflow hardening

- [x] Review all 16 proposals in `ALL_FIXES.md` against the consolidated
  contracts; retain already-correct behavior and reject incompatible
  concurrency, provider-routing, checkpoint, index, and environment changes.
- [x] Bound final explanation context to the selected crop, deduplicate
  evidence by chunk ID, cap excerpts, and preserve Bengali/Unicode prompt text.
- [x] Enrich the initial RAG query with location and cultivation topics and use
  bounded six-chunk initial and eight-chunk selected-crop retrieval windows.
- [x] Add regressions for retrieval arguments, prompt Unicode, selected-crop
  context, evidence bounds, and duplicate citations.
- [x] Pass backend format, Ruff, strict mypy, 27 focused workflow tests, and
  the complete backend suite with 186 passed and 8 environment-gated skips.

## Bounded Tier 1 / Tier 2 merge

- [x] Harden Tier 0 completion with deterministic current/next-window calendar
  dates when the farmer omits an optional planting date.
- [x] Expose eight editable itemized cost categories and recalculate all
  projections through deterministic backend code.
- [x] Carry Open-Meteo provider attribution into the completed farmer result.
- [x] Isolate optional CropCare runtime dependencies from Tier 0 application
  import and test collection.

- [x] Add deterministic scenario finance with explicit cost, yield, price,
  rainfall-advisory, and budget deltas.
- [x] Keep the conversation available after plan completion, with fertilizer
  and irrigation answers drawn only from validated calendar activities and
  farmer-configurable scenario simulation using the actual farm area/budget.
- [x] Expose finalized plans through authenticated owner-scoped list/detail
  APIs and show them on the farmer profile with calendar and finance results.
- [x] Integrate the supplied CropCare MobileNetV3 ONNX model as an authenticated
  leaf-screening endpoint and farmer-facing upload chat. Images are processed
  in memory and discarded; low-confidence/crop-mismatch results request another
  image and never prescribe chemical treatment.
- [ ] Complete labeled real-field evaluation for all 16 CropCare classes before
  treating image screening as agronomically validated diagnosis.
- [x] Add cited weather-based rice-blast and potato-late-blight screening
  without claiming image diagnosis.
- [x] Add Bangla digit/term normalization, Banglish detection, and
  browser-dependent Bangla/English voice input.
- [x] Load farmer-selectable advanced crops from active Neon structured records
  having validated pgvector evidence; do not hardcode crop options.
- [x] Add nine-crop structured records, crop-specific soil records, and
  request-scoped crop-bundle caching.
- [ ] Apply migration 0006 and import the updated handoff into Neon after
  explicit environment approval.
- [ ] Ingest validated Jute/Sesame vector evidence before those crops can appear
  in the farmer selector.
- [ ] Replace seeded marketplace offers and configure/evaluate a vision
  provider before enabling those production features.
