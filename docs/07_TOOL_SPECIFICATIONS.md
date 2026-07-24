# Tool Specifications

## Common tool result envelope

```json
{
  "status": "success | partial | failed",
  "data": {},
  "source": {},
  "observed_at": "ISO-8601",
  "warnings": [],
  "trace_summary": {},
  "retryable": false
}
```

## 1. Geocoding tool

### Input

- farmer-entered location text
- country hint: Bangladesh

### Output

- normalized display name
- latitude
- longitude
- provider
- cached flag

### Rules

- Cache successful responses.
- Identify the application with a valid User-Agent.
- Maximum one public Nominatim request per second.
- Do not implement autocomplete against the public endpoint.
- Do not send private/confidential data.
- Store only the location text required for the farm profile.

## 2. Weather tool

Provider: Open-Meteo forecast API.

Retrieve at minimum:

- current/forecast temperature
- daily min/max temperature
- precipitation/rain sum
- precipitation probability where available
- relative humidity
- wind speed
- reference evapotranspiration when useful

Output must preserve:

- coordinates
- timezone
- date range
- values and units
- provider attribution
- retrieval time

The recommendation layer may derive explicit risk flags, but raw relevant values must remain inspectable.

## 3. SoilGrids enrichment tool — optional

Use only after Tier 0 weather/RAG works.

- API is beta and may have downtime.
- Respect fair use: approximately five calls per minute.
- Cache by rounded coordinates.
- Do not override farmer-confirmed soil type automatically.
- Present it as supporting evidence or a possible mismatch requiring confirmation.

## 4. RAG retrieval tool

Input:

- task type
- crop
- season
- soil type
- water condition
- query text

Output:

- top chunks
- similarity scores
- source title/organization
- page/section
- URL
- metadata filters applied

## 5. Crop ranking tool

Pure deterministic function.

Input:

- normalized farm profile
- live weather summary
- source-backed crop reference profiles
- source-backed/user-overridden prices

Output:

- top three or more crops
- total score
- score components
- water need
- risk level
- expected yield range
- rough costs/revenue/profit
- source IDs

## 6. Financial calculator

Pure deterministic function. See `08_FINANCIAL_ENGINE_SPEC.md`.

## 7. Season plan builder

Input:

- selected crop
- proposed sowing date/window
- farm profile
- weather snapshot
- retrieved activity templates

Output:

- dated activities
- quantities/units
- dependencies
- weather constraints
- source IDs

## 8. Memory tools

- get exact farm profile
- upsert confirmed farm fact
- load/save conversation summary
- save completed recommendation/plan

Never allow the model to overwrite confirmed facts without user correction/confirmation.
