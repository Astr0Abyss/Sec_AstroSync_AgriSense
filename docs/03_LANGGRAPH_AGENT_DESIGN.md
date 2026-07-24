# LangGraph Agent Design

## Design principle

Use a deterministic graph around an LLM, not an LLM around an uncontrolled collection of agents.

## State

```python
class AgriSenseState(TypedDict, total=False):
    conversation_id: str
    user_id: str
    farm_id: str
    messages: list
    farmer_profile: dict
    missing_fields: list[str]
    normalized_location: dict
    weather_snapshot: dict
    rag_evidence: list[dict]
    crop_candidates: list[dict]
    selected_crop_id: str | None
    season_plan: dict | None
    financial_projection: dict | None
    trace_events: list[dict]
    current_stage: str
    retry_count: int
    errors: list[dict]
    final_response: dict | None
```

Codex should replace the illustrative type with validated project schemas.

## Tier 0 graph

```mermaid
flowchart TD
    S([START]) --> LC[Load conversation + long-term farm context]
    LC --> EI[Extract and normalize farmer input]
    EI --> DM[Detect missing required fields]
    DM -->|Missing| FQ[Generate one targeted follow-up]
    FQ --> P[Persist message/state]
    P --> E([END: wait for farmer])

    DM -->|Complete| GEO[Geocode location]
    GEO --> WX[Fetch live weather]
    WX --> RET[Retrieve agronomic evidence]
    RET --> CR[Deterministic crop scoring]
    CR --> PC[Present top 3 crops]
    PC -->|No selection| I[Interrupt: request crop selection]
    I --> E2([END: wait for farmer])

    PC -->|Selected| RET2[Retrieve crop-specific plan evidence]
    RET2 --> SP[Build dated season plan]
    SP --> FP[Calculate financial projection]
    FP --> EX[Generate cited explanation]
    EX --> MEM[Persist profile, plan, summaries, trace]
    MEM --> FINAL[Return final plan]
    FINAL --> END([END])
```

## Nodes and responsibilities

### `load_context`

- Load exact farm profile from relational tables.
- Load current graph checkpoint by thread.
- Load compact recent messages and summary.
- Do not embed or semantically infer exact required fields.

### `extract_intake`

- Use structured output to extract only values explicitly stated.
- Record confidence and source message.
- Normalize units but preserve original text.

### `detect_missing`

- Pure deterministic check over required schema.
- Returns ordered missing field list.

### `ask_followup`

- LLM generates one concise question for the highest-priority missing fields.
- No tools are called.

### `geocode_location`

- Use cache first.
- Use a real provider only when necessary.
- Save coordinates, label, provider, and timestamp.

### `fetch_weather`

- Retrieve forecast.
- Store raw relevant values and normalized risk summary.
- Do not let LLM invent rainfall or temperature.

### `retrieve_evidence`

- Build query from crop/season/soil/water/task.
- Apply metadata filters.
- Retrieve candidate chunks and produce a trace record.

### `rank_crops`

- Deterministic scoring.
- Uses source-backed crop reference data, weather, water, budget, and soil compatibility.
- Returns transparent score components.

### `request_crop_selection`

- Human-in-the-loop interrupt.
- Resume same thread after selection.

### `build_season_plan`

- Deterministic date engine plus sourced crop activity templates.
- Weather-dependent rules may shift activities.

### `calculate_finance`

- Deterministic formulas.
- No LLM arithmetic.

### `explain`

- GPT-5.6 Sol converts structured results into farmer-friendly language.
- Must cite source IDs and mention relevant weather/calculations.

### `persist`

- Upsert confirmed farm facts.
- Store result objects, trace, model metadata, and summary.

## Persistence

- Use `langgraph-checkpoint-postgres` with async PostgreSQL saver.
- `thread_id = conversation_id`.
- Run the checkpointer setup against the development database first.
- Use a persistent store or project repositories for cross-thread long-term memory.
- Encrypt checkpoint serialization if time permits and the key is configured.

## Limits

- Maximum graph steps: 12
- Maximum external tool calls: 10
- One provider retry for transient failure
- Per-tool timeout: 20 seconds
- Total request timeout: 120 seconds
- No parallel side-effecting calls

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
