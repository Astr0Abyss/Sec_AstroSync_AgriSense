# AGENTS.md — SEC_AstroSync AgriSense AI

## Mission

Build a stable Tier 0 implementation of **AgriSense AI — Autonomous Agricultural Advisor** for the IUT bdapps Agentic AI Hackathon.

The required end-to-end path is:

1. Accept a vague farmer request.
2. Collect only the missing farm fields through targeted follow-ups.
3. Save the farmer profile and conversation state.
4. Geocode the farm location.
5. Call a real weather service and preserve the returned values.
6. Retrieve authoritative agricultural evidence through RAG.
7. Rank at least three crops using deterministic, inspectable scoring.
8. Let the farmer choose a crop.
9. Generate a dated season plan from land preparation through harvest.
10. Calculate itemized costs, yield, revenue, net profit, ROI, and break-even in deterministic code.
11. Explain every recommendation using farm inputs, weather values, calculations, and retrieved sources.
12. Show a safe visible trace of graph nodes, tool calls, inputs, outputs, timings, and citations.
13. Persist short-term graph state and long-term farmer memory.
14. Keep a safe placeholder boundary for the bdapps CaaS sandbox flow, then implement it only after Tier 0 is stable.

## Source-of-truth order

When instructions conflict, follow this order:

1. Official final problem statement
2. `docs/02_TIER0_SCOPE_AND_ACCEPTANCE.md`
3. `docs/01_FINAL_ARCHITECTURE.md`
4. `docs/03_LANGGRAPH_AGENT_DESIGN.md`
5. `docs/09_API_CONTRACT.md`
6. `TASKS.md`
7. `PROJECT_MINDMAP.md`
8. This file

Do not silently invent requirements.

## Required repository orientation

Before making any change:

1. Read `PROJECT_MINDMAP.md`.
2. Confirm the target feature's current status and owner files.
3. Read the governing specification and relevant implementation/tests.
4. Do not treat **FOUNDATION**, **PLANNED**, or **DEFERRED** entries as
   completed features.

Update `PROJECT_MINDMAP.md` whenever a feature boundary, status, route, table,
owner file, or required verification changes.

## Finalized stack

### Frontend

- Next.js with TypeScript
- Farmer-friendly responsive dashboard
- Server-Sent Events or streaming fetch for progress
- Visible agent trace panel
- Vercel deployment

### Backend

- Python 3.12+
- FastAPI
- Async endpoints and async HTTP/database clients
- Pydantic v2
- LangGraph for orchestration and checkpointed graph state
- LangChain only where it reduces RAG/tool integration work
- SQLAlchemy 2 async or psycopg 3 async
- Alembic migrations

### Data

- Neon PostgreSQL
- `pgvector` for agricultural RAG
- PostgreSQL checkpointer for LangGraph short-term/thread memory
- Relational tables for exact signed-in farmer facts and account-scoped
  long-term memory; anonymous farmers retain only their active conversation
- No Redis, FAISS, Chroma, or SQLite in Tier 0

### Models

- Language provider: `gpt-5.6-sol` through the OpenAI Responses API
- No NVIDIA or Gemini language-provider fallback in the active Tier 0 runtime
- Embeddings: `text-embedding-3-large`, 1536 dimensions

### External tools

- Open-Meteo forecast
- Nominatim geocoding with caching, identifying User-Agent, and strict rate limiting
- SoilGrids optional enrichment only; farmer-provided soil type remains authoritative for Tier 0
- Agricultural RAG corpus from official/public BARC, BARI, DAE, and FAO materials

## Architecture constraints

- Implement one top-level LangGraph `StateGraph`.
- Specialized capabilities are graph nodes or small subgraphs, not unrestricted autonomous agents.
- The LLM may plan, route, extract, and explain.
- Deterministic backend code owns arithmetic, crop scoring, date calculations, validation, permissions, payment confirmation, and idempotency.
- Do not use the LLM to calculate financial totals.
- Do not expose private chain-of-thought. Expose safe summaries and factual traces only.
- Do not call all model providers for every request.
- Do not introduce Tier 1 or Tier 2 work before every Tier 0 acceptance test passes.

## Tier 0 scope lock

Required:

- Conversational intake
- Missing-field detection
- Real weather grounding
- At least three ranked crop candidates
- Dated season calendar
- Deterministic financial projection
- Explainability
- Real RAG retrieval
- Visible agent trace
- Memory across turns in the active conversation

Deferred until Tier 0 passes:

- Proactive scheduled alerts
- Fertilizer/irrigation optimization beyond the core calendar
- Pest-risk prediction beyond sourced checkpoints
- Scenario simulation
- Marketplace
- Market intelligence
- Image diagnosis
- Voice
- Full bdapps payment implementation

## Required farmer fields

Minimum official fields:

- location
- farm size
- soil type
- water availability
- budget
- target season

Additional useful fields:

- farmer name
- previous farming experience
- preferred crops
- irrigation method
- preferred language
- risk tolerance

Never guess a missing required field.

## Memory boundaries

### Short-term / thread memory

Use LangGraph PostgreSQL checkpointing with `thread_id = conversation_id` for:

- messages required for the active flow
- graph state
- missing fields
- selected candidate/plan
- pending human input
- latest tool observations
- retry/failure state

### Long-term farmer memory

Cross-session long-term memory is account-scoped and requires an authenticated
non-anonymous subject. Until sign-up/authentication exists, do not write
anonymous `memory_facts` or conversation summaries. Signed-in memory may use
normal relational tables for:

- location and coordinates
- farm size and unit
- soil type
- water availability
- budget
- season
- selected crop
- preferred language
- confirmed preferences
- previous plans and outcomes

### RAG knowledge

Use `rag_documents` and `rag_chunks` with vectors and complete source metadata. Never use farmer memory as agricultural authority.

## Model routing rules

- Use GPT-5.6 Sol through the OpenAI Responses API for language understanding
  and final explanation.
- Use low reasoning effort, strict structured output, a small output limit, one
  bounded attempt, and a reusable HTTP connection.
- Skip the model when validated structured intake already supplies the answer.
- If OpenAI is unavailable during intake, ask the next deterministic
  missing-field question. If it is unavailable after calculations, return the
  verified structured result with deterministic fallback wording.
- Do not substitute another provider for missing farmer information, invalid
  tool input, failed validation, missing payment confirmation, or unavailable
  source data.
- Record provider, model, latency, and token usage when available in every
  agent run.

## Tool contract

Every tool must provide:

- a Pydantic input model
- a Pydantic output model
- timeout
- classified errors
- safe retry rules
- sanitized trace payload
- attribution/source metadata
- deterministic mock fixture for tests
- idempotency for side-effecting calls

## RAG rules

- Recommendations must cite retrieved source chunks.
- Preserve source title, organization, page/section, URL, crop, topic, season, soil type, and language.
- If retrieval confidence is insufficient, say evidence is insufficient and ask for review rather than inventing guidance.
- Do not generate agronomic quantities from model memory.
- Do not commit source PDFs unless redistribution is permitted.

## Security rules

- Never read, print, log, commit, or reveal `.env`, `.env.local`, VPS environment files, private keys, tokens, passwords, OTPs, or connection strings.
- Do not send API keys in prompts.
- Use environment-variable names only.
- Redact phone numbers, subscriber IDs, transaction IDs, database URLs, and authorization headers.
- Require explicit human approval for CaaS debit and destructive operations.
- Ask before changing VPS firewall, SSH, DNS, systemd, production data, billing, or secrets.

## Repository ownership

- Shahriar: architecture, LangGraph/backend, database integration, integration review, production deployment
- Member 2: Next.js frontend, farmer UX, plan/finance views, trace visualization
- Member 3: RAG corpus/ingestion, external tools, bdapps boundary, tests and deployment support

Use separate branches and small pull requests. Do not push directly to `main` unless explicitly approved.

## Codex workflow

For every task:

1. Read `PROJECT_MINDMAP.md` and inspect relevant files.
2. Restate the bounded objective.
3. Plan the smallest change.
4. Implement one coherent slice.
5. Run relevant lint, type checks, tests, and build.
6. Review the diff for unrelated changes and secrets.
7. Update `TASKS.md` and affected docs.
8. Report files changed, commands, test results, assumptions, and risks.

Do not claim an API or deployment works without a real or approved mocked test.
