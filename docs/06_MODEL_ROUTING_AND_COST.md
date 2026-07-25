# Model Routing, Latency, and Cost Controls

## Active Tier 0 language provider

```text
intake: gpt-5-mini
final: gpt-5.6-luna
bounded OpenAI fallback: gpt-5.6-terra
```

The active runtime uses only the OpenAI Responses API for language tasks. It
does not route Tier 0 language requests to NVIDIA or Gemini.

OpenAI is used for:

- extracting structured facts from an initial vague message;
- interpreting a colloquial answer when deterministic parsing cannot safely
  normalize it; and
- explaining immutable deterministic results in farmer-friendly language.

OpenAI does not calculate crop scores, dates, finance values, or RAG
similarity.

## Deterministic-first latency policy

- Skip the model when validated structured input already supplies the answer.
- Ask missing-field questions with deterministic wording.
- Use minimal reasoning and a 400-token bound for fast structured intake.
- Use none reasoning, low verbosity, streaming, and a 600-token bound for the
  final explanation and its OpenAI fallback.
- Set `store = false` on Responses API requests.
- Make one bounded attempt with a 15-second model timeout.
- Reuse one pooled HTTP client across requests.
- Keep final context bounded to the selected crop and deduplicated evidence
  excerpts; preserve Bengali and other farmer-language Unicode directly in
  JSON prompt context.
- Keep the full graph bounded to 75 seconds.
- Fetch the trace outside the farmer-visible result critical path.

## Safe OpenAI failure behavior

There is no alternate language-provider fallback. `gpt-5.6-terra` is a
same-provider fallback and is tried only after timeout, rate limit, or invalid
structured output.

- During intake, keep every confirmed value and ask the next deterministic
  missing-field question with an example.
- After ranking, calendar, and finance complete, return the verified
  structured results with deterministic summary text and an explanation
  warning.
- Never retry a terminal failed graph by replaying its old SSE stream. A
  farmer may start a clean conversation, while ordinary stream disconnects
  reconnect to the existing run.

Missing farmer information, insufficient RAG evidence, weather failure,
structured-data incompatibility, validation failure, and safety limits are
application states. They do not trigger another language model.

## Cost controls

- Use a project-scoped OpenAI key and configure provider-side spend controls.
- Never send a model request for deterministic arithmetic or field detection.
- Keep RAG context small and relevant.
- Record model, latency, and token usage when available in the safe trace.
- Use fake structured model responses in automated tests.
- Never expose a key, authorization header, prompt containing a secret, or
  provider response with private data.

## Embeddings

```text
text-embedding-3-large
1536 dimensions
```

The approved crop corpus keeps the existing embedding model and dimension.
Changing either requires re-embedding the complete corpus. Embeddings are
separate from the Tier 0 language-routing policy.
