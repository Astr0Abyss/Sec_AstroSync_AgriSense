# Project Status and Final Architecture Decisions

## Current status

| Area | Status | Meaning |
|---|---|---|
| GitHub private repository | Local foundation ready | Empty remote; work remains local on `feat/foundation` |
| Phase 1 application foundation | Verified locally | FastAPI, Next.js, shared contracts, CI, and proposed migration |
| VPS foundation | Ready | Ubuntu, SSH, Nginx, UFW, Fail2ban, systemd test API |
| Public IPv4 | Ready | Use for bdapps allowlisting |
| DuckDNS | Ready | `sec-agrisense.duckdns.org` resolves to VPS |
| HTTPS | Pending | Configure before final callbacks/deployment |
| Neon project | Ready | Frankfurt region |
| Neon development branch | Ready | Non-auto-deleting development branch |
| pgvector / pgcrypto | Ready | Extensions enabled |
| Database secrets | Ready locally | Pooled and direct URLs stored privately |
| Database application schema | Proposed, not applied | Alembic revision `20260724_0001` awaits human review |
| OpenAI API budget | Planned | USD 100 for production and embeddings |
| NVIDIA GLM-5.2 | Planned | Development default, prototype endpoint |
| Gemini fallback | Conditional | Requires Gemini API key/quota; consumer Pro subscription is separate |
| RAG corpus | Pending | Collect focused official/public documents |
| bdapps | Pending | Implement CaaS after Tier 0 core is stable |

## Architecture decision records

### ADR-001 — Python FastAPI backend

Use FastAPI because the selected agent stack is Python-first: LangGraph, LangChain, document processing, evaluation, and data tooling. The prepared VPS can run Python alongside the existing Nginx/systemd setup.

### ADR-002 — Neon replaces Redis plus FAISS/Chroma for Tier 0

Use Neon PostgreSQL for:

- structured application data
- exact farmer facts
- short-term LangGraph checkpoints
- persistent memory
- agent traces
- pgvector RAG

This avoids operating Redis and a separate vector database during a 24-hour build. Redis can be added later for high-throughput queues/caching, but it is not required for the final core.

### ADR-003 — Controlled supervisor graph, not uncontrolled agent swarm

Use one top-level LangGraph with specialized nodes/subgraphs. It is still a multi-capability agent platform, but every transition is testable and observable. Independent agents are deferred until a measured need exists.

### ADR-004 — Model routing

- GPT-5.6 Sol: production primary planner and explainer
- GLM-5.2: development default and emergency fallback
- Gemini 3.5 Flash: optional stable fallback only after API access is verified
- deterministic modules: calculations, scoring, dates, validation, permissions

### ADR-005 — RAG over model recall

Agronomic quantities and schedules must come from retrieved sources or explicit source-backed reference tables. The model formats and explains evidence; it does not invent agricultural facts.

### ADR-006 — Tier 0 before all extensions

No Tier 1 or Tier 2 implementation starts until a full Tier 0 flow works end to end and the acceptance checklist is green.
