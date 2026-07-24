# API Contract — Tier 0

All routes use `/api/v1` except health routes.

## Health

### `GET /health`

Process liveness only.

### `GET /ready`

Checks database connectivity, model configuration presence, and graph/checkpointer readiness without exposing secret values.

## Conversations

### `POST /api/v1/conversations`

Creates a demo/anonymous conversation and associated user/farm shell.

Response:

```json
{
  "conversation_id": "uuid",
  "user_id": "uuid",
  "farm_id": "uuid",
  "status": "active"
}
```

### `GET /api/v1/conversations/{conversation_id}`

Returns safe current state, messages, known profile fields, and missing fields.

## Agent

### `POST /api/v1/agent/runs`

Request:

```json
{
  "conversation_id": "uuid",
  "message": "I want to grow rice",
  "language": "en",
  "intake": {
    "location": null,
    "farm_size": null,
    "soil_type": null,
    "water_availability": null,
    "budget": null,
    "target_season": null
  }
}
```

`intake` is optional and contains only values explicitly supplied or previously
confirmed. `farm_size`, when present, is `{ "value": 2, "unit": "acre" }`.
The intake/trace foundation does not extract these values with an LLM yet.

Response:

```json
{
  "run_id": "uuid",
  "status": "queued | running | waiting_for_input | completed | failed",
  "stream_url": "/api/v1/agent/runs/{run_id}/events"
}
```

### `GET /api/v1/agent/runs/{run_id}`

Returns final/safe status and result.

### `GET /api/v1/agent/runs/{run_id}/events`

SSE stream containing safe events:

```text
run.started
node.started
node.completed
node.failed
tool.started
tool.completed
tool.failed
retrieval.completed
calculation.completed
input.required
run.completed
run.failed
```

The current foundation executes queued runs when this stream is opened and
replays persisted safe trace events after termination. Weather, crop ranking,
finance, and calendar events are explicitly mocked until their later phases.

## Farm profile

### `GET /api/v1/farms/{farm_id}`

### `PATCH /api/v1/farms/{farm_id}`

Allows explicit correction of profile fields. Corrections are recorded in history.

## Crop recommendations

### `GET /api/v1/conversations/{conversation_id}/recommendations/latest`

### `POST /api/v1/conversations/{conversation_id}/select-crop`

```json
{
  "crop_id": "mustard"
}
```

Resumes the interrupted graph thread.

## Season plan

### `GET /api/v1/plans/{plan_id}`

Returns calendar, activities, citations, weather evidence, and finance reference.

## Finance

### `PATCH /api/v1/projections/{projection_id}/inputs`

Recalculates deterministic output after user-edited prices/quantities.

## Sources and traces

### `GET /api/v1/agent/runs/{run_id}/trace`

### `GET /api/v1/plans/{plan_id}/sources`

## Future payment boundary

Reserve, but do not implement until Tier 0 passes:

- `POST /api/v1/payments/quote`
- `POST /api/v1/payments/{id}/confirm`
- `GET /api/v1/payments/{id}`

## Error envelope

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Farmer-friendly message",
    "retryable": false,
    "details": {}
  },
  "request_id": "uuid"
}
```
