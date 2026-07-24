# Three-Member, 24-Hour Execution Plan

## Ownership

### Shahriar — integration owner

- architecture
- FastAPI foundation
- LangGraph graph
- database/checkpointer integration
- model router
- final merges
- production deployment

### Member 2 — frontend owner

- Next.js app
- conversation/intake UX
- crop comparison
- calendar
- finance view
- trace/source panels
- mobile responsiveness

### Member 3 — data/integration owner

- source manifest and corpus
- ingestion/chunking/embeddings
- retrieval/evaluation
- weather/geocoding/optional soil tools
- bdapps preparation
- integration test support

## Branches

```text
main
feat/agent-backend
feat/frontend
feat/rag-integrations
```

## Timeline

### Hour 0–1

- Read docs
- Confirm Tier 0 scope
- Run Codex planning prompt
- Agree schemas and APIs

### Hour 1–3

- Scaffold FastAPI and Next.js
- Health/ready
- Database connectivity and Alembic
- LangGraph skeleton/checkpointer
- Frontend shell/API client

### Hour 3–7

Parallel:

- backend intake/memory/model routing
- frontend conversation/trace shell
- RAG ingestion and external tools

### Hour 7–10

- First integration merge
- Complete intake through weather/RAG retrieval
- Verify trace stream

### Hour 10–14

- Crop scoring
- Crop selection resume
- Season plan
- Finance engine
- Full local Tier 0 flow

### Hour 14–17

- RAG evaluation/fixes
- explainability/citations
- persistent-memory test
- frontend polish only where needed

### Hour 17–20

- VPS deploy
- Vercel deploy
- production migration/ingestion
- smoke tests

### Hour 20

Tier 0 gate. If any Tier 0 feature is unstable, no Tier 1/Tier 2 work begins.

### Hour 20–22

- bdapps CaaS sandbox if access works
- otherwise strengthen Tier 0 tests, trace, README, and demo

### Hour 22–24

- feature/code freeze
- demo rehearsal
- backup recording
- final commit/submission

## Merge rules

- Small PRs every 60–90 minutes
- One integration owner
- No two members edit migration/root config simultaneously
- Build/test after every merge
- No architecture changes after Hour 18
- No major features after Hour 20
