# AgriSense AI — Codex Starter Pack

This pack finalizes the implementation plan for **SEC_AstroSync — AgriSense AI**.

## Put these files in the repository root

Copy everything inside this folder into:

```text
Sec_AstroSync_AgriSense/
```

Recommended first review order:

1. `docs/00_PROJECT_STATUS_AND_DECISIONS.md`
2. `docs/01_FINAL_ARCHITECTURE.md`
3. `docs/02_TIER0_SCOPE_AND_ACCEPTANCE.md`
4. `AGENTS.md`
5. `TASKS.md`
6. `docs/14_CODEX_EXECUTION_PROMPTS.md`

## Current readiness assumed by this pack

- GitHub repository and collaborators: ready
- Ubuntu VPS, SSH, Nginx, firewall, systemd test service: ready
- DuckDNS: `sec-agrisense.duckdns.org` points to the VPS
- Neon project: ready
- Neon `development` branch: ready
- PostgreSQL extensions `vector` and `pgcrypto`: enabled
- Development pooled and direct database URLs: stored locally, not committed
- OpenAI credit: planned budget of USD 100
- NVIDIA GLM-5.2 prototype endpoint: available for development/testing
- Gemini: optional fallback only after a real Gemini API key and quota are verified

## Architecture correction

The supplied conceptual diagram uses Redis plus FAISS/Chroma. For this 24-hour build, the finalized Tier 0 architecture intentionally uses **Neon PostgreSQL for structured memory and LangGraph checkpoints, and Neon pgvector for RAG**. Redis, FAISS, and Chroma are deferred because they duplicate capabilities and increase deployment risk.

The system is presented as a multi-agent platform at the product level, but Tier 0 is implemented as **one controlled LangGraph supervisor with specialized nodes/subgraphs**. This gives visible agentic behavior without the failure modes of several independent autonomous agents.
