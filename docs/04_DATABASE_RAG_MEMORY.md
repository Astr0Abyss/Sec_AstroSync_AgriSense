# Database, RAG, and Memory Design

## One database, three separate responsibilities

### 1. LangGraph short-term memory

Use Postgres checkpoint tables created by the LangGraph Postgres checkpointer. This stores graph state by thread and enables resume, human input, and fault recovery.

### 2. Long-term farmer memory

Normal relational tables can store exact confirmed facts and history only for
an authenticated, non-anonymous account subject. Anonymous Tier 0 users keep
active-conversation profile/message/checkpoint state but do not write reusable
`memory_facts` or summaries.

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
- Account-scoped long-term memory facts include confirmation status, source
  message, and last-confirmed timestamp.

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
- `DATABASE_URL_DIRECT`: Alembic migrations, checkpointer setup if required, indexes
- Never log either value.

Phase 3 ingestion and retrieval are runtime services and therefore use
`DATABASE_URL`. Alembic alone used `DATABASE_URL_DIRECT` for revision
`20260724_0002`.

## Phase 3 implemented development state

The reviewed `20260724_0002` revision is applied to Neon development only. It
adds the relational source-of-truth tables for the validated seven-crop
handoff and extends RAG chunk metadata for idempotency and filtering.

- 149 core structured crop records are stored relationally.
- 27 source records and 12 validation-issue records are preserved.
- 16 RAG documents own 42 unique chunks.
- All 42 chunks have `text-embedding-3-large` vectors with 1536 dimensions.
- Exact cosine retrieval supports `crop_id`, `topic`, status, and `top_k`.
- Content hashes and natural IDs make repeat ingestion idempotent.
- Empty numeric/source fields remain null.
- No HNSW index has been added.

Structured crop records are the only numeric source for later deterministic
finance and ranking code. RAG chunk text is explanation/citation evidence only.

A later seven-chunk soil-evidence delta is prepared for the same supported crop
catalog. The `ingest-vectors` command synchronizes only `rag_documents` and
`rag_chunks`, embeds only new or content-changed chunks, and updates metadata
without regenerating an unchanged vector. Safe resolved source references are
stored in vector metadata without writing the relational source table. The
verified live count remains 42
until a configured Neon/OpenAI ingestion and retrieval smoke test records the
new live state. Jute and Sesame evidence from the wider handoff is intentionally
excluded because those crops are not in the Tier 0 structured runtime catalog.

## Migration process

1. Codex generates SQLAlchemy models and Alembic migration.
2. Human reviews schema and destructive statements.
3. Apply to Neon development branch after `alembic current`.
4. Run integration tests.
5. Apply identical reviewed migration to production only before deployment.

Steps 1–4 are complete for `20260724_0002` in development. Step 5 remains
unperformed and requires separate approval.

## Memory retrieval behavior

### Before every turn

1. Load the exact profile for the active conversation.
2. Load LangGraph thread checkpoint.
3. Load recent messages within token budget.
4. For an authenticated account only, load the latest summary and relevant
   confirmed long-term memory facts.

### After every completed turn

1. Save user/assistant messages.
2. Checkpoint graph state.
3. For an authenticated account only, upsert explicitly confirmed facts and
   summarize older history.
4. Never let an unconfirmed model inference overwrite a confirmed fact.

Phase 3 implements typed repositories for versioned conversation summaries
and confirmed facts scoped by both `user_id` and `farm_id`. Unit and Neon
development integration tests verify isolation. LangGraph checkpointing and
turn-level wiring are implemented. The runtime account gate disables those
reusable writes for anonymous subjects until sign-up is implemented.
