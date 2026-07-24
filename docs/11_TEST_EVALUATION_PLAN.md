# Test and Evaluation Plan

## Unit tests

### Intake and validation

- required-field detection
- field correction
- unit normalization
- invalid/ambiguous values

### Crop scoring

- season mismatch penalty
- soil compatibility
- water constraint
- budget feasibility
- weather risk
- deterministic ordering

### Financial engine

See `08_FINANCIAL_ENGINE_SPEC.md`.

### Date engine

- sowing anchor
- activity offsets
- date shifts
- invalid date window

## Integration tests

- Neon pooled runtime connection
- direct migration/ingestion connection
- LangGraph checkpoint resume
- long-term profile persistence across new conversation
- OpenAI structured response
- NVIDIA GLM response
- Gemini response only when enabled
- Open-Meteo fixture and live smoke test
- Nominatim cache/rate-limit behavior
- pgvector insertion and cosine retrieval

## Agentic behavior tests

1. Vague message asks only for missing fields.
2. Complete profile triggers weather and RAG tools.
3. Tool result changes crop ranking.
4. Crop selection resumes the same graph thread.
5. Failed weather call produces a clear failure/fallback path, not invented forecast.
6. Insufficient RAG evidence produces an evidence warning.
7. Reopening the farm avoids repeating confirmed information.
8. Trace matches actual tools and calculations.

## RAG evaluation

At least 20 curated questions with expected source section/page. Track:

- retrieval hit@5
- source precision
- crop/topic filter accuracy
- grounded answer support
- unsupported answer refusal

## Model-provider benchmark

Run the same representative tool-routing prompts through:

- GPT-5.6 Sol
- GLM-5.2
- Gemini 3.5 Flash when API-enabled

Compare:

- structured output validity
- tool selection
- argument accuracy
- Bengali/English comprehension
- latency
- availability
- failure recovery

## End-to-end acceptance profile

Create three demo profiles:

- complete profile
- highly incomplete profile
- constrained budget/water profile

The primary four-minute demo uses the incomplete profile.

## Production smoke tests

- `/health`
- `/ready`
- create conversation
- one message and graph checkpoint
- one weather call
- one RAG query
- one deterministic calculation
- public frontend-to-backend CORS
- trace retrieval
- reboot recovery
