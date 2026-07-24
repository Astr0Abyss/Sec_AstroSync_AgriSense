# Frontend UX and Agent Trace

## Current implementation boundary

The responsive Tier 0 frontend is implemented in `apps/web` with:

- overview, conversation, recommendations, plan/finance, trace, and system
  routes
- a live `/conversation` workflow and isolated, explicitly labeled preview
  fixtures
- the existing shared health/readiness/error/status contracts
- a typed fetch-based SSE client for the real agent stream
- visible loading, empty, error, unavailable, and route error states

The conversation route creates a relational conversation/thread, submits
structured intake, renders missing-field progress, confirms location, shows
weather/RAG/ranking evidence, resumes after crop selection, and renders the
backend calendar, finance, citations, and safe trace. No browser arithmetic is
authoritative. Standalone recommendation, demo-plan, and demo-trace routes keep
labeled fixtures for design tests and demos.

The stream client uses one bounded fetch per execution/resume so a completed
SSE response does not reconnect and duplicate events. Browser verification
covers all required milestone names, same-thread resume, mobile reflow, console
errors, overlays, and secret markers.

## Priority

The challenge says not to overinvest in UI. Build a clear, trustworthy, responsive interface rather than many pages.

## Core experience

### Screen 1 — Conversation and intake

- chat input
- known farm profile summary
- missing-field progress
- English/Bengali text toggle if available

### Screen 2 — Crop comparison

At least three cards showing:

- suitability score
- score breakdown
- water need
- risk level
- yield range
- rough cost/profit
- concise reasons and source count

### Screen 3 — Season plan

- dated calendar/timeline
- activity, quantity, cost, source
- weather-adjusted warnings

### Screen 4 — Financial projection

- itemized table
- editable source-backed prices
- cost/revenue/profit/ROI/break-even
- low/base/high scenario

### Side panel/drawer — Trace

Display safe events with expandable details:

- node name and status
- tool call and sanitized parameters
- relevant raw API values
- retrieved documents and page/section
- calculation inputs/formula/output
- provider/model used
- latency

## Trust design

Every recommendation should offer:

- `Why this?`
- `Weather used`
- `Sources`
- `Calculation`
- `Uncertainty`

## Accessibility

- large tap targets
- simple labels
- strong contrast
- mobile-first layout
- avoid technical jargon in farmer-facing messages
- preserve technical trace for judges in a separate panel

## Attribution

Display near weather output:

```text
Weather data by Open-Meteo.com
```

Display OpenStreetMap/Nominatim attribution where geocoding results are presented.
