# Demo and Submission Plan

## Four-minute live demo

### 0:00–0:25 — Problem

A farmer begins with an incomplete request and currently has to combine weather, manuals, prices, and calculations manually.

### 0:25–1:05 — Agentic intake

Enter a vague request. Show targeted missing-field questions and persistence of supplied information.

### 1:05–1:45 — Real tools and RAG

Show geocoding, weather tool, retrieved agricultural sources, and safe trace values.

### 1:45–2:25 — Crop ranking

Show three crops, transparent scores, risks, water needs, and rough profits. Select one.

### 2:25–3:15 — Season plan and finance

Show dated calendar, itemized costs, revenue, profit, ROI, break-even, and sources. Edit one price and show deterministic recalculation.

### 3:15–3:40 — Memory and explainability

Reopen/reload and show the farmer profile is remembered. Expand why/source/weather panels.

### 3:40–4:00 — Technical close

Show architecture and explain that LangGraph coordinates real tools, Neon memory/RAG, deterministic engines, and safe model routing.

If bdapps CaaS is implemented and stable, insert a concise sandbox checkout demonstration without sacrificing the Tier 0 flow.

## Q&A preparation

Be ready to answer:

- Why is this an agent rather than a chatbot?
- Which outputs are deterministic?
- How do you prevent hallucinated agricultural advice?
- How do short-term and long-term memory differ?
- Why did you use Neon pgvector instead of a separate vector DB?
- What happens when a provider or weather service fails?
- What is real, sourced default, or mock?
- How is CaaS protected from duplicate/unauthorized debit?

## Submission checklist

- public or judge-accessible repository
- final commit before cutoff
- accurate README
- setup/run/test instructions
- tools/APIs and licenses
- tier mapping
- real/sourced/mock table
- public frontend/backend
- backup recording/screenshots
- no secrets
