# API Contract — Tier 0

All routes use `/api/v1` except health routes.

## Health

### `GET /health`

Process liveness only.

### `GET /ready`

Checks database connectivity, model configuration presence, and graph/checkpointer readiness without exposing secret values.

## Conversations

### `POST /api/v1/conversations`

Implemented. Without a bearer session it creates an anonymous user, farm,
blank farm profile, and active conversation. With a valid account session it
creates the conversation against that account's existing farm so the context
loader can reuse the six confirmed profile fields. Anonymous profile/message
records support only their conversation; reusable `memory_facts` and summaries
remain account-gated.

Response:

```json
{
  "conversation_id": "uuid",
  "user_id": "uuid",
  "farm_id": "uuid",
  "thread_id": "uuid (same as conversation_id)",
  "status": "active"
}
```

### `GET /api/v1/conversations/{conversation_id}`

Planned. The integrated frontend currently receives safe state through the
agent-run status and trace routes.

## Agent

### `POST /api/v1/agent/runs`

Request:

```json
{
  "conversation_id": "uuid",
  "message": "I want to grow rice",
  "language": "en",
  "reply_to_field": null,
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
`target_season`, when present, is `Rabi`, `Kharif 1`, or `Kharif 2`; common
farmer wording such as winter/Boro, Aus, and Aman is normalized to those
values. `reply_to_field` is optional and identifies which single requested
field the message answers. A validated structured answer then bypasses model
extraction; an unstructured answer is interpreted through OpenAI without
overwriting any confirmed field.
`confirmed_location` and `planting_date` are optional. The graph uses structured
model output only to extract explicit values and never guesses missing fields.
The Next.js client always sends the cumulative explicit structured intake; the
backend remains authoritative for validation and persistence.

If OpenAI is temporarily unavailable during intake, the response remains
`waiting_for_input` with the next deterministic targeted question. If fewer
than three structured crops match the requested season, the run safely asks
for a supported season correction rather than exposing an incompatible crop.

Response:

```json
{
  "run_id": "uuid",
  "status": "queued | running | waiting_for_input | completed | failed",
  "stream_url": "/api/v1/agent/runs/{run_id}/events"
}
```

### `GET /api/v1/agent/runs/{run_id}`

Returns status, routing metadata, and one typed `safe_output` variant:

- empty output while queued;
- targeted intake follow-up;
- location confirmation with typed candidates;
- crop selection with at least three typed rankings, live weather, citations,
  score breakdowns, assumptions, and structured source IDs;
- completed output with the full ranking, dated calendar, deterministic
  finance result, weather, citations, and source IDs; or
- sanitized failure output.

Every non-empty `safe_output` also carries a sanitized `collected_intake`
snapshot. The browser normalizes and replaces its current-conversation values
with this authoritative snapshot so model-extracted facts survive follow-up
turns and refreshes, including deliberate removal of a rejected value, without
exposing private memory or provider data.

The OpenAPI components reuse `CropRankingResponse`, `CalendarResult`,
`FinancialProjectionResult`, and `WeatherObservation`. Decimal values may be
JSON numbers or decimal strings; the browser treats both as display-only
values and never recalculates them.

### `GET /api/v1/agent/runs/{run_id}/events`

SSE streams the required Tier 0 milestones:

```text
intake_started
missing_fields_detected
location_confirmed
weather_fetched
rag_retrieved
crops_ranked
crop_selection_required
season_plan_created
finance_calculated
final_response_created
completed
failed
```

Safe node/tool/input/terminal events are emitted in addition to these
milestones. Opening the stream executes a queued initial or resumed run.
The queued-to-running transition is claimed atomically, so concurrent stream
opens do not execute the same invocation twice. Live sequence numbers remain
strictly increasing across a crop-selection interrupt and resume on the same
run. On disconnect, the bounded producer persists its next stable boundary;
the client polls run status and may reconnect to replay canonical persisted
milestones and safe steps. Reconnect requests may send `Last-Event-ID` with
the last live sequence they received. Stable replay IDs begin at the persisted
next-live-event cursor, repeated replays reuse those IDs, and events at or
before `Last-Event-ID` are omitted.

Replay terminal semantics follow the authoritative run status:

- `waiting_for_input` emits `input.required`;
- `completed` emits `completed`, then `run.completed`;
- `failed` or `cancelled` emits `failed`, then `run.failed`; and
- `queued` or `running` emits no synthetic replay event and must be polled.

## Location

### `GET /api/v1/location/search`

Required query parameters:

- `district`
- `upazila`

The service constructs `{upazila}, {district}, Bangladesh`, sends a
Bangladesh-only Nominatim search, and returns typed candidates for explicit
farmer confirmation. Results include retrieval time, cache state, attribution,
and safe provider metadata. Provider failures use a sanitized HTTP 503 error
envelope.

## Weather

### `GET /api/v1/weather`

Required query parameters:

- `latitude` from -90 through 90
- `longitude` from -180 through 180

Optional `forecast_days` defaults to 7 and accepts 1 through 16. Responses
contain Asia/Dhaka current, hourly, and daily Open-Meteo values with raw units,
`retrieved_at`, `is_stale`, attribution, and provider metadata. Each daily item
with a numeric `rain_sum` includes deterministic `agricultural_advice`.
Provider failures use a sanitized HTTP 503 error envelope.

## Account and farm profile

### `POST /api/v1/auth/signup`

Creates a Robi (`018`) or Airtel (`016`) farmer account, one farm profile, and
a revocable opaque session. The request requires display name, phone, password,
location, farm size/value, soil choice, water choice, budget, and target
season. Passwords and session tokens are never stored in plaintext.

### `POST /api/v1/auth/signin`

Accepts the Robi/Airtel number and password and returns an opaque bearer
session plus the saved profile.

### `POST /api/v1/auth/signout`

Revokes the current bearer session.

### `GET /api/v1/auth/me`

### `GET /api/v1/profile`

Returns the signed-in owner's account and confirmed farm profile.

### `PUT /api/v1/profile`

Replaces the six confirmed farm fields and display preferences. Categorical
values are restricted to the published schema; close spelling mistakes are
canonicalized and unsupported values return validation errors.

### `GET /api/v1/farms/{farm_id}`

### `PATCH /api/v1/farms/{farm_id}`

Deferred compatibility routes; the implemented owner-scoped profile boundary
is `/api/v1/profile`.

## Crop recommendations

### `GET /api/v1/conversations/{conversation_id}/recommendations/latest`

Planned. The integrated client reads rankings from the implemented agent-run
status response.

### `POST /api/v1/conversations/{conversation_id}/select-crop`

```json
{
  "crop_id": "mustard"
}
```

Validates that the crop was offered, queues `Command(resume=...)`, and returns
the existing run ID and stream URL. Reopen that stream to continue the same
`conversation_id` checkpoint thread. The waiting-to-queued resume claim is
atomic. An identical duplicate selection while that run is queued, running, or
completed is idempotent and returns the same run. A different selection, a
selection for the wrong pending-input type, or an attempt to resume an older
interrupt after a newer run exists receives `409 AGENT_INPUT_NOT_EXPECTED`.

### `POST /api/v1/conversations/{conversation_id}/confirm-location`

```json
{
  "location": {
    "display_name": "Rangpur Sadar, Rangpur, Bangladesh",
    "latitude": 25.7439,
    "longitude": 89.2752,
    "provider": "Nominatim / OpenStreetMap"
  }
}
```

Only a candidate offered by the interrupted graph is accepted.

## Season plan

### `GET /api/v1/plans/{plan_id}`

Implemented for authenticated farmers. Ownership is enforced through the
signed-in account's farm. The response includes the persisted crop, dated
activities, source IDs, and deterministic financial result.

### `GET /api/v1/plans`

Returns the signed-in farmer's saved plan summaries in newest-first order.

## Plant disease screening

### `POST /api/v1/disease/screen`

Authenticated multipart upload accepting one `image` field (JPG, PNG, or WEBP,
maximum 10 MB) plus optional `plan_id` or `conversation_id`. When plan context
is supplied, the route verifies farm ownership and compares the model's crop
class with the saved crop. The image is decoded and inferred in memory and is
not written to PostgreSQL or disk.

The response includes the top three predictions, confidence, expected-crop
match, safe action, uncertainty flag, model metadata, and an explicit
non-diagnostic safety note. Low confidence or a crop mismatch requires another
photo. No pesticide prescription is produced.

## Finance

### `POST /api/v1/finance/recalculate`

Implemented. Accepts the crop ID, normalized farm area, optional budget, the
eight supported per-acre cost overrides, expected yield per acre, and selling
price per kilogram. The backend reloads the active structured crop bundle and
returns the canonical `FinancialProjectionResult`. Unsupported categories and
invalid numeric values return the safe validation envelope. The browser
performs no arithmetic.

## Sources and traces

### `GET /api/v1/agent/runs/{run_id}/trace`

Implemented. Returns the typed run plus ordered persisted safe steps. The
Next.js `/traces/{run_id}` page uses this route directly.

### `GET /api/v1/plans/{plan_id}/sources`

Planned. The integrated client reads citations from the agent-run response.

## Bounded Tier 1 / Tier 2 routes

All routes use the `/api/v1/advanced` prefix.

- `GET /crops` returns active structured crops only when Neon also contains a
  validated vector chunk for that crop. It is the farmer selector source.
- `POST /scenarios/simulate` requires an authenticated farmer and returns the
  deterministic scenario directly.
- `POST /pest-risk` requires an authenticated farmer and returns the
  rule-based screening result directly.
- No advanced route requests an OTP or performs a payment.
- `POST /language/normalize` handles supported Bangla digits and controlled
  terms without filling missing farmer fields.
- `GET /marketplace/offers` returns labeled seeded demo offers only.
- `GET /capabilities` exposes implemented and deferred boundaries.

## bdapps boundary

bdapps OTP and CaaS are deferred and inactive. The historical payment-intent
migration remains in the migration chain, but no application route reads or
writes it and no debit is performed.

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
