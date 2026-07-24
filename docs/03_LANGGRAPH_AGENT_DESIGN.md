# LangGraph Agent Design

## Design principle

Use a deterministic graph around an LLM, not an LLM around an uncontrolled collection of agents.

## Implemented state

```python
class AgriSenseState(TypedDict, total=False):
    conversation_id: str
    user_id: str
    farm_id: str
    run_id: str
    message: str
    language: str
    intake: dict
    memory_summary: str | None
    missing_fields: list[str]
    confirmed_location: dict
    location_candidates: list[dict]
    weather_result: dict
    weather_observation: dict
    rag_evidence: list[dict]
    rag_confident: bool
    crop_ranking_result: dict
    selected_crop_id: str | None
    selected_crop_evidence: list[dict]
    planting_date: str | None
    calendar_result: dict
    finance_result: dict
    model_calls: list[dict]
    pending_input: dict | None
    current_stage: str
    errors: list[dict]
    final_response: dict
```

The state is implemented in `agent/state.py`. Every complex value is validated
through the project Pydantic schemas before use and remains serializable by the
PostgreSQL checkpointer.

## Tier 0 graph

```mermaid
flowchart TD
    S([START]) --> LC[Load conversation + long-term farm context]
    LC --> EI[Extract and normalize farmer input]
    EI --> DM[Detect missing required fields]
    DM -->|Missing| FQ[Generate one targeted follow-up]
    FQ --> P[Persist message/state]
    P --> E([END: wait for farmer])

    DM -->|Complete| GEO[Use confirmed location or geocode]
    GEO -->|Ambiguous| LI[Interrupt: confirm location]
    LI --> GEO2[Validate offered candidate]
    GEO2 --> WX
    GEO --> WX[Fetch live weather]
    WX --> RET[Retrieve agronomic evidence]
    RET --> CR[Deterministic crop scoring]
    CR --> I[Interrupt: request crop selection]
    I --> E2([END: wait for farmer])
    E2 -->|POST selection + same thread| RET2[Retrieve crop-specific plan evidence]
    RET2 --> SP[Build dated season plan]
    SP --> FP[Calculate financial projection]
    FP --> EX[Generate cited explanation]
    EX --> MEM[Persist profile, plan, summaries, trace]
    MEM --> FINAL[Return final plan]
    FINAL --> END([END])
```

## Nodes and responsibilities

### `load_context`

- Load exact conversation, farm, profile, and latest summary from relational tables.
- LangGraph loads the current graph checkpoint by `conversation_id`.
- Load compact recent messages and summary.
- Do not embed or semantically infer exact required fields.

### `extract_intake`

- Use the configured lightweight provider and `IntakeExtraction` structured output.
- Merge only non-null explicit values; supplied/confirmed values take precedence.
- Record confidence and source message.
- Normalize units but preserve original text.

### `detect_missing`

- Pure deterministic check over required schema.
- Returns ordered missing field list.

### `ask_followup`

- Deterministic wording asks one concise question for the highest-priority field.
- No tools are called.

### `geocode_location`

- Use cache first.
- Use a real provider only when necessary.
- A single candidate may proceed; multiple candidates interrupt for explicit
  confirmation and accept only one offered coordinate pair.
- Save coordinates, label, provider, and timestamp.

### `fetch_weather`

- Retrieve forecast.
- Store raw relevant values and normalized risk summary.
- Do not let LLM invent rainfall or temperature.

### `retrieve_evidence`

- Build query from crop/season/soil/water/task.
- Apply metadata filters.
- Retrieve candidate chunks and produce a trace record.
- Compare the highest similarity with `RAG_MIN_SIMILARITY`.
- Low confidence preserves deterministic results but adds a source-review
  warning; the explainer must not invent unsupported agronomy.

### `rank_crops`

- Deterministic scoring.
- Uses source-backed crop reference data, weather, water, budget, and soil compatibility.
- Returns transparent score components.

### `request_crop_selection`

- LangGraph `interrupt()` exposes only the three offered crop IDs.
- `POST /api/v1/conversations/{conversation_id}/select-crop` validates the
  offered crop and queues `Command(resume=...)`.
- The waiting-run to queued-run transition is claimed atomically. Repeating
  the same selection while that run is queued, running, or completed returns
  the existing run; a different or stale selection is rejected.
- Reopening the existing run stream resumes the same checkpoint thread with
  `thread_id = conversation_id`.

### `build_season_plan`

- Deterministic date engine plus sourced crop activity templates.
- Weather-dependent rules may shift activities.

### `calculate_finance`

- Deterministic formulas.
- No LLM arithmetic.

### `explain`

- The strongest environment-configured provider converts immutable structured
  results into farmer-friendly language.
- Must cite source IDs and mention relevant weather/calculations.
- The prompt explicitly forbids calculation or modification of scores, money,
  quantities, dates, and source IDs.

### `persist`

- Upsert confirmed farm facts.
- Store user/assistant messages, summary, weather snapshot, three
  recommendations, selected plan/activities, finance projection, and safe
  model metadata.
- `agent_runs` and `agent_steps` persist status, node/tool/calculation/
  retrieval/persistence records, durations, classified failures, and sources.

## Persistence

- Use `langgraph-checkpoint-postgres` with `AsyncPostgresSaver`.
- `thread_id = conversation_id`.
- Idempotent saver setup uses `DATABASE_URL_DIRECT` against Neon development;
  runtime checkpoint traffic uses pooled `DATABASE_URL`.
- Checkpointer tables are LangGraph-managed and do not require an application
  Alembic revision.
- Use a persistent store or project repositories for cross-thread long-term memory.
- Encrypt checkpoint serialization if time permits and the key is configured.

## Limits

- Maximum graph steps per invocation: 20
- Maximum external tool calls: 10
- One provider retry for transient failure
- Per-tool timeout: 20 seconds
- Total request timeout: 120 seconds
- No parallel side-effecting calls

All limits are environment-configured within hard Pydantic bounds. Model
fallback is valid only for timeout, rate limit, connection/service failure, or
malformed structured output. Missing intake, low RAG confidence, weather
failure, deterministic validation failure, and safety limits never trigger a
different model provider.

## SSE milestones

The backend emits and tests this order across initial execution and resume:

1. `intake_started`
2. `missing_fields_detected`
3. `location_confirmed`
4. `weather_fetched`
5. `rag_retrieved`
6. `crops_ranked`
7. `crop_selection_required`
8. `season_plan_created`
9. `finance_calculated`
10. `final_response_created`
11. `completed`

Any classified terminal failure emits `failed`. Generic safe node/tool and
terminal events remain available for detailed trace and replay.

Only one client may atomically claim a queued run for execution, so concurrent
stream connections cannot execute the same graph invocation twice. Live event
sequence numbers remain strictly increasing when the same run crosses a
LangGraph interrupt and resumes. If a client disconnects, the bounded producer
is allowed to reach and persist its next waiting, completed, or failed
boundary. A reconnect then polls the authoritative run state and may reopen the
same route for a canonical replay of persisted milestones, safe step events,
and exactly the appropriate terminal boundary: `input.required`,
`completed`/`run.completed`, or `failed`/`run.failed`. Queued and running
reconnects emit no guessed replay state and are polled until a stable boundary.
Stable replay IDs begin at the persisted next-live-event cursor and remain
stable across repeated replay. The route honors `Last-Event-ID`; the frontend
sends its last live sequence and semantically deduplicates replayed milestone,
node, tool, input, and terminal events.

## Safe visible trace

Trace records may expose:

- node name
- tool name
- safe parameters
- safe raw values
- retrieved source metadata
- formulas and numeric result
- duration and status

Trace records must not expose:

- chain-of-thought
- reasoning tokens
- system prompts
- secrets
- authorization headers
- database strings
- private contact data
