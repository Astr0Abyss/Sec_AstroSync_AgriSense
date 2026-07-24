# Model Routing and Cost Controls

## Production primary

```text
gpt-5.6-sol
```

Use through the OpenAI Responses API with:

- reasoning effort: medium initially
- structured outputs for intake and routing
- tool/function calls through validated backend adapters
- output limit around 2,500 tokens for the final farmer response

GPT-5.6 Sol should be used for:

- structured intake extraction when rules alone are insufficient
- planning/routing
- targeted follow-up wording
- evidence synthesis
- final explanation

It should not perform financial arithmetic or final crop scoring.

## Development default

```text
z-ai/glm-5.2
https://integrate.api.nvidia.com/v1
```

Use GLM-5.2 for repeated development tests and prompt iteration to protect the OpenAI budget. Treat NVIDIA's endpoint as a prototype service, not the sole judging dependency.

## Optional fallback

```text
gemini-3.5-flash
```

A Gemini consumer/Pro subscription does not automatically supply Gemini API quota. Enable this provider only after a Gemini API key works in a real test and applicable billing/quota is understood.

## Fallback order

Production recommended:

```text
OpenAI GPT-5.6 Sol
  -> Gemini 3.5 Flash if API-enabled
  -> NVIDIA GLM-5.2 emergency
```

If Gemini API is not enabled:

```text
OpenAI GPT-5.6 Sol
  -> NVIDIA GLM-5.2
```

## Valid fallback triggers

- provider timeout
- HTTP 429/rate limit
- provider 5xx/service unavailable
- connection failure
- malformed provider response after one schema-repair attempt

## Invalid fallback triggers

- farmer information is missing
- RAG evidence is insufficient
- weather provider failed
- validation failed
- crop scoring produced no eligible candidates
- payment confirmation is missing
- agent reached a safety limit

These require application handling, not another model.

## OpenAI budget controls

- Create a project-scoped key.
- Set spend alerts/cap around the allocated USD 100.
- Never use Sol for embeddings or deterministic operations.
- Cache stable prompt prefixes where supported.
- Keep RAG context small and relevant.
- Store concise conversation summaries instead of replaying unlimited history.
- Track model, input/output token usage, and estimated cost per agent run.
- Use GLM for development load tests.

## Embeddings

```text
text-embedding-3-large
1536 dimensions
```

The initial focused corpus makes embedding cost small relative to generation. Do not change the embedding model or dimension without re-embedding the complete corpus.
