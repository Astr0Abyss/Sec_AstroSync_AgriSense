# Final Architecture — AgriSense AI

## High-level architecture

```mermaid
flowchart LR
    U[Farmer / Judge] --> W[Next.js Web App\nVercel]
    W -->|HTTPS + SSE| API[FastAPI API\nVPS + Nginx + systemd]

    API --> IR[Intent Router\nDeterministic first]
    IR -->|Known intent| G[Controlled LangGraph Workflow]
    IR -->|Unclear language only| LLM[OpenAI Responses API\nfast intake + bounded OpenAI fallback]
    LLM -->|Resolved intent| G
    G -.->|Structured extraction + explanation| LLM

    G --> M[Postgres Checkpointer\nThread Memory]
    G --> L[Account Memory when signed in\nNeon Relational Tables]
    G --> N[Specialized Workflow Nodes]
    N --> T[Internal Python Tool Registry]

    T --> GEO[Geocoding Tool]
    T --> WX[Open-Meteo Weather]
    T --> RAG[RAG Retriever\nNeon pgvector]
    T --> CROP[Deterministic Crop Ranker]
    T --> FIN[Deterministic Finance Engine]
    T --> PLAN[Deterministic Calendar Tool]

    API --> TRACE[Judge-visible Trace\nDB + API + UI]
    G -.-> LS[Optional LangSmith\nDeveloper debugging only]
    API --> DB[(Neon PostgreSQL)]
    API --> BD[bdapps CaaS Sandbox\nAfter Tier 0]
```

## Architecture decision register

### Keep

- Next.js remains the farmer/judge web application and is planned for Vercel.
- FastAPI remains the backend API and is planned for the VPS behind Nginx and
  systemd.
- Neon PostgreSQL remains the single database for relational application data,
  `pgvector` retrieval, and Postgres-backed LangGraph checkpoints/memory.
- Weather, crop ranking, finance, and calendar calculations remain
  deterministic Python tools. The LLM does not own factual API observations,
  scoring, arithmetic, or date calculations.
- Orchestration remains one controlled LangGraph workflow with specialized
  nodes, not an autonomous agent swarm.
- Tier 0 language understanding and final explanation use only OpenAI:
  `gpt-5-mini` for bounded structured intake, `gpt-5.6-luna` for the final
  explanation, and `gpt-5.6-terra` only after a timeout, rate limit, or invalid
  structured response. Deterministic services own all calculations.
- Anonymous farmers retain the active conversation/thread only. Reusable
  cross-session memory requires a future signed-in account.

### Implemented Tier 0 decisions

#### Server-Sent Events

FastAPI streams safe progress events to Next.js for:

1. collecting farmer information
2. fetching weather
3. RAG search
4. crop ranking
5. finance
6. season plan
7. completed
8. failed

SSE is one-way progress delivery. Commands and farmer responses continue to
use normal HTTP requests. Event payloads must contain safe summaries and
identifiers, never private chain-of-thought, prompts, credentials, database
URLs, or authorization data.

#### Intent routing

A lightweight LangGraph intent router chooses among:

- continue intake
- recommendations
- crop selection
- season plan
- follow-up question

Routing is deterministic first, using current graph stage, required-field
state, pending interrupt state, validated request shape, and explicit user
actions. An LLM classifier is used only when those signals cannot resolve the
intent. The router selects a controlled workflow path; it does not create
autonomous agents.

#### Internal tool registry and workflow nodes

Typed in-process service interfaces expose validated application tools for:

- geocode
- weather
- RAG
- crop ranking
- finance
- calendar

Specialized LangGraph nodes call those services through typed input/output
contracts, timeouts, classified errors, retry rules, sanitized trace payloads,
and deterministic fixtures. Internal tools remain ordinary Python
capabilities; MCP is not required for them.

#### Observability

LangSmith may be enabled for developer debugging only and must remain optional.
It is not the judge-facing trace and must not receive secrets or unnecessary
farmer data. The authoritative judge-visible trace remains application-owned
`agent_runs` and `agent_steps` records exposed through the trace API and UI.

### Deferred

The following are deliberately excluded until evidence shows they are needed
and the governing scope is updated:

- Redis
- MCP for internal tools
- Clerk or NextAuth
- Celery or Dramatiq
- Prometheus and Grafana
- WebSockets
- a separate vector database
- an autonomous multi-agent swarm

PostgreSQL, normal async request handling, SSE, and the controlled LangGraph
workflow cover the Tier 0 architecture without these additions.

## Why this differs from the supplied conceptual diagram

The conceptual diagram is useful for communicating modules, but its Redis + SQLite + FAISS/Chroma combination duplicates storage responsibilities. The final Tier 0 implementation uses a single managed Neon PostgreSQL system:

- LangGraph Postgres checkpointer for active thread state
- relational profile/message state for the active conversation
- account-scoped memory facts and summaries only after authentication
- pgvector for RAG
- normal tables for traces, plans, calculations, and weather snapshots

## Product-level agents versus implementation nodes

The UI may describe capabilities as:

- intake agent
- crop recommendation agent
- season planning agent
- explainability agent

Inside Tier 0, these are controlled LangGraph nodes/subgraphs. They share a typed state and cannot independently perform arbitrary actions.

## Backend module layout

```text
apps/api/
├── agrisense_api/
│   ├── main.py
│   ├── api/
│   │   ├── health.py
│   │   ├── conversations.py
│   │   ├── agent.py
│   │   ├── farms.py
│   │   ├── plans.py
│   │   └── traces.py
│   ├── core/
│   │   ├── config.py
│   │   ├── logging.py
│   │   ├── errors.py
│   │   └── security.py
│   ├── agent/
│   │   ├── state.py
│   │   ├── workflow.py
│   │   ├── routing.py
│   │   ├── intake.py
│   │   ├── model_routing.py
│   │   ├── context.py
│   │   ├── checkpoint.py
│   │   └── services.py
│   ├── tools/
│   │   ├── geocoding.py
│   │   ├── weather.py
│   │   ├── soil.py
│   │   ├── rag.py
│   │   ├── crop_ranker.py
│   │   ├── finance.py
│   │   └── season_plan.py
│   ├── db/
│   │   ├── session.py
│   │   ├── models/
│   │   ├── repositories/
│   │   └── migrations/
│   ├── rag/
│   │   ├── loaders.py
│   │   ├── cleaning.py
│   │   ├── chunking.py
│   │   ├── embeddings.py
│   │   ├── ingestion.py
│   │   ├── retrieval.py
│   │   └── evaluation.py
│   └── schemas/
└── tests/
```

## Frontend layout

```text
apps/web/
├── app/
│   ├── page.tsx
│   ├── farm/
│   ├── conversation/
│   ├── recommendations/
│   ├── plans/[planId]/
│   └── traces/[runId]/
├── components/
│   ├── chat/
│   ├── intake/
│   ├── crops/
│   ├── calendar/
│   ├── finance/
│   ├── weather/
│   ├── sources/
│   └── trace/
└── lib/
```

## Deployment

```text
Vercel frontend
    -> HTTPS
sec-agrisense.duckdns.org
    -> Nginx
127.0.0.1:3001 FastAPI
    -> Neon Frankfurt
    -> OpenAI
    -> Open-Meteo / Nominatim / optional SoilGrids
```
