# TASKS.md — Tier 0 Execution Board

Status legend: `[ ]` not started, `[-]` in progress, `[x]` complete, `[!]` blocked.

Phase 1 foundation was locally verified on 24 July 2026. The proposed
migration contains the original 18-table Phase 1 schema. A read-only
`alembic current` check against the approved Neon development direct endpoint
confirmed the database remains at the base revision, so the migration has not
been applied.

## Phase 0 — Confirm foundations

- [ ] Confirm repo opens on all three laptops
- [ ] Confirm branch ownership
- [x] Confirm `.env.local` is ignored
- [ ] Confirm Neon development pooled/direct URLs work
- [ ] Confirm DuckDNS resolves to VPS
- [ ] Configure HTTPS for `sec-agrisense.duckdns.org`
- [ ] Test OpenAI key with a minimal Responses API call
- [ ] Test NVIDIA GLM-5.2 key
- [ ] Test Gemini API key separately; do not assume Gemini consumer subscription includes API quota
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
- [x] Alembic history reports `20260724_0001` as the single head
- [x] Confirm the Neon development branch is at base with read-only `alembic current`
- [ ] Run the optional readiness test against the configured Neon development branch

## Phase 2 — Database, checkpointing, and memory

- [ ] Add LangGraph Postgres checkpointer setup
- [ ] Use `conversation_id` as graph `thread_id`
- [ ] Implement repositories for users/farms/farm_profiles
- [ ] Implement repositories for conversations/messages/summaries
- [ ] Implement long-term memory fact/history persistence
- [ ] Implement agent run/step trace persistence
- [ ] Implement weather snapshot persistence
- [ ] Implement crop recommendation persistence
- [ ] Implement season plan/activity persistence
- [ ] Implement financial projection persistence
- [ ] Add demo farmer seed
- [ ] Add short-term resume test
- [ ] Add long-term memory retrieval test

## Phase 3 — RAG foundation

- [ ] Finalize six supported crops
- [ ] Build source manifest
- [ ] Collect focused official/public documents
- [ ] Implement PDF/text extraction
- [ ] Implement cleanup and section-aware chunking
- [ ] Add metadata validation
- [ ] Generate OpenAI embeddings at 1536 dimensions
- [ ] Insert documents and chunks through direct DB connection
- [ ] Implement vector + metadata retrieval
- [ ] Preserve citations and page/section
- [ ] Add 20-query retrieval evaluation set
- [ ] Add unsupported-answer/low-confidence behavior

## Phase 4 — External tools and deterministic engines

- [ ] Implement cached geocoding tool
- [ ] Implement Open-Meteo forecast tool
- [ ] Implement optional SoilGrids enrichment with strict rate limit
- [ ] Implement source-backed crop reference loader
- [ ] Implement deterministic crop ranking
- [ ] Implement deterministic financial calculator
- [ ] Implement dated season-plan builder
- [ ] Add unit normalization for acre/hectare, kg, BDT, mm, Celsius
- [ ] Add transparent formulas and source IDs to outputs

## Phase 5 — LangGraph Tier 0 flow

- [ ] Define `AgriSenseState`
- [ ] Implement context loader
- [ ] Implement structured intake extraction
- [ ] Implement missing-field detector
- [ ] Implement targeted follow-up node
- [ ] Implement weather node
- [ ] Implement RAG retrieval node
- [ ] Implement crop ranking node
- [ ] Implement crop selection interrupt/resume
- [ ] Implement season planning node
- [ ] Implement financial projection node
- [ ] Implement explainability/final response node
- [ ] Implement persistence node
- [ ] Add loop, step, timeout, and retry limits
- [ ] Stream safe trace events

## Phase 6 — Frontend Tier 0

- [x] Farmer conversation page shell with isolated mock messages
- [x] Intake progress/missing-field view with correction boundary
- [x] Three-crop comparison cards with visible score components
- [x] Local crop selection preview; live graph resume remains pending
- [x] Dated season calendar/timeline fixture
- [x] Itemized financial table with editable fixture inputs; browser
  calculations are intentionally disabled
- [ ] Source/citation drawer
- [x] Weather evidence card with explicit fixture and provider attribution
- [x] Agent trace panel with reusable contract-shaped mock SSE replay
- [x] Loading, empty, error, retry, and unavailable states
- [ ] Bengali/English text toggle if time remains
- [x] Mobile responsive layout
- [ ] Replace product fixtures with generated OpenAPI types and live Tier 0
  endpoints after backend contracts are implemented
- [ ] Connect the progress hook to the live SSE endpoint and verify ordering,
  failure, resume, and sanitization behavior

## Phase 7 — Integration and production

- [ ] End-to-end local flow
- [ ] End-to-end development database flow
- [ ] Deploy FastAPI to VPS beside test service
- [ ] Configure production systemd unit
- [ ] Update Nginx upstream
- [ ] Configure HTTPS and CORS
- [ ] Deploy frontend to Vercel
- [ ] Apply reviewed production migrations
- [ ] Ingest production RAG corpus
- [ ] Run smoke tests
- [ ] Verify reboot recovery
- [ ] Verify no secrets in repository/build

## Phase 8 — Judging readiness

- [ ] Complete all Tier 0 acceptance tests
- [ ] Add bdapps CaaS sandbox only after Tier 0 is stable
- [ ] Finish README real-vs-mock table
- [ ] Prepare four-minute demo
- [ ] Prepare two-to-three-minute Q&A
- [ ] Record backup demo after final build
- [ ] Freeze major features at T-4 hours
- [ ] Push final commit before cutoff
