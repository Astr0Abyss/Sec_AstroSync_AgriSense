# Final Architecture — AgriSense AI

## High-level architecture

```mermaid
flowchart LR
    U[Farmer / Judge] --> W[Next.js Web App\nBengali / English]
    W -->|HTTPS + SSE| API[FastAPI API on VPS\nNginx + systemd]

    API --> G[LangGraph Supervisor]
    G --> M[Postgres Checkpointer\nThread Memory]
    G --> L[Long-term Farmer Memory\nNeon Relational Tables]
    G --> T[Tool Layer]

    T --> GEO[Geocoding Tool]
    T --> WX[Open-Meteo Weather]
    T --> SOIL[SoilGrids Optional]
    T --> RAG[RAG Retriever\nNeon pgvector]
    T --> CROP[Deterministic Crop Ranker]
    T --> FIN[Deterministic Finance Engine]
    T --> PLAN[Deterministic Season Planner]

    G --> LLM[Provider Router]
    LLM --> OAI[GPT-5.6 Sol\nProduction Primary]
    LLM --> GEM[Gemini 3.5 Flash\nOptional Fallback]
    LLM --> GLM[GLM-5.2 NVIDIA\nDevelopment / Emergency]

    API --> TRACE[Agent Runs + Safe Trace]
    API --> DB[(Neon PostgreSQL)]
    API --> BD[bdapps CaaS Sandbox\nAfter Tier 0]
```

## Why this differs from the supplied conceptual diagram

The conceptual diagram is useful for communicating modules, but its Redis + SQLite + FAISS/Chroma combination duplicates storage responsibilities. The final Tier 0 implementation uses a single managed Neon PostgreSQL system:

- LangGraph Postgres checkpointer for active thread state
- relational tables for exact user/farm memory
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
├── app/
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
│   │   ├── graph.py
│   │   ├── routing.py
│   │   ├── prompts.py
│   │   └── nodes/
│   ├── tools/
│   │   ├── geocoding.py
│   │   ├── weather.py
│   │   ├── soil.py
│   │   ├── rag.py
│   │   ├── crop_ranker.py
│   │   ├── finance.py
│   │   └── season_plan.py
│   ├── llm/
│   │   ├── base.py
│   │   ├── openai_provider.py
│   │   ├── gemini_provider.py
│   │   ├── nvidia_provider.py
│   │   └── router.py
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
    -> OpenAI / NVIDIA / Gemini
    -> Open-Meteo / Nominatim / optional SoilGrids
```
