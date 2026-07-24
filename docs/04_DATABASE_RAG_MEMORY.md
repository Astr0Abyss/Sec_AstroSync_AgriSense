# Database, RAG, and Memory Design

## One database, three separate responsibilities

### 1. LangGraph short-term memory

Use Postgres checkpoint tables created by the LangGraph Postgres checkpointer. This stores graph state by thread and enables resume, human input, and fault recovery.

### 2. Long-term farmer memory

Normal relational tables store exact confirmed facts and history.

### 3. Agricultural RAG

`rag_documents` and `rag_chunks` store source metadata, text, and `vector(1536)` embeddings.

Do not blend these responsibilities into one generic vector-memory table.

## Phase 1 foundation migration

The proposed Phase 1 migration is intentionally limited to the original
foundation table list:

- `users`
- `farms`
- `farm_profiles`
- `conversations`
- `messages`
- `conversation_summaries`
- `memory_facts`
- `rag_documents`
- `rag_chunks`
- `agent_runs`
- `agent_steps`
- `pending_confirmations`
- `weather_snapshots`
- `crop_recommendations`
- `season_plans`
- `season_activities`
- `financial_projections`
- `payment_transactions`

The remaining tables below belong to the complete Tier 0 data design and are
not Phase 1 migration blockers. They should be introduced only in the
appropriate later implementation phase with a separately reviewed migration.

## Complete Tier 0 application table target

### Identity and farm

- `users`
- `farms`
- `farm_profiles`
- `farm_profile_history`

### Conversation and memory

- `conversations`
- `messages`
- `conversation_summaries`
- `memory_facts`

### RAG

- `rag_documents`
- `rag_chunks`
- `rag_ingestion_runs`
- `rag_evaluation_cases`
- `rag_evaluation_results`

### Agent and trace

- `agent_runs`
- `agent_steps`
- `tool_calls`

### Domain outputs

- `weather_snapshots`
- `crop_reference_profiles`
- `crop_recommendations`
- `season_plans`
- `season_activities`
- `input_price_catalog`
- `financial_projections`

### Future payment

- `pending_confirmations`
- `payment_transactions`

## Key data rules

- All domain IDs use UUIDs.
- Currency is BDT with decimal/numeric fields, not float.
- Farm size stores original unit and normalized acres/hectares.
- Weather snapshots store provider, coordinates, requested variables, issued time, and relevant raw response subset.
- Every recommendation references weather snapshot ID and retrieved source chunk IDs.
- Every financial projection stores formulas/version and input price IDs.
- Long-term memory facts include confirmation status, source message, and last-confirmed timestamp.

## Indexes

Start with:

- conversation messages by `(conversation_id, created_at)`
- memory fact uniqueness by `(user_id, farm_id, key)`
- RAG metadata indexes on crop, topic, season, soil type, language
- output lookup by farm and created time
- idempotency keys on tool calls and payments

Do not add HNSW until retrieval works correctly on the small corpus. Exact cosine search is sufficient initially. Add HNSW only after measuring latency and corpus size.

## Connection use

- `DATABASE_URL`: runtime pooled connection
- `DATABASE_URL_DIRECT`: Alembic migrations, checkpointer setup if required, ingestion, indexes
- Never log either value.

## Migration process

1. Codex generates SQLAlchemy models and Alembic migration.
2. Human reviews schema and destructive statements.
3. Apply to Neon development branch.
4. Run integration tests.
5. Apply identical reviewed migration to production only before deployment.

## Memory retrieval behavior

### Before every turn

1. Load exact farm profile.
2. Load LangGraph thread checkpoint.
3. Load recent messages within token budget.
4. Load latest conversation summary if needed.
5. Load only relevant confirmed long-term memory facts.

### After every completed turn

1. Save user/assistant messages.
2. Checkpoint graph state.
3. Upsert only explicitly confirmed facts.
4. Periodically summarize older conversation history.
5. Never let an unconfirmed model inference overwrite a confirmed fact.
