# Tier 1 and Tier 2 Backlog

Do not start these until every Tier 0 acceptance criterion passes.

## Tier 1 priority order

1. Scenario simulation
2. Proactive weather-triggered plan adjustment
3. Fertilizer/irrigation scheduler refinement
4. Pest/disease risk module

Reusable cross-session farmer memory is Tier 1 and requires sign-up or another
verified authenticated account subject. Tier 0 keeps only active-conversation
state for anonymous farmers. Relational memory repositories remain a
foundation but must not write anonymous `memory_facts` or summaries.

## Tier 2 priority order

1. bdapps CaaS sandbox checkout — important because it has dedicated judging points
2. Bengali text quality
3. Market intelligence
4. Seeded supplier marketplace
5. Image disease detection
6. Voice

## Extension architecture

Tier 1 features become LangGraph subgraphs with per-invocation state unless they truly require per-thread state. They reuse the same tools, memory, traces, and domain data.

Tier 2 services remain behind explicit feature flags and cannot destabilize Tier 0.
