# `@agrisense/shared`

This workspace package holds only the small, stable contracts needed before an
OpenAPI client is generated:

- health and readiness responses
- the standard API error envelope
- agent run statuses
- tool-call trace statuses

## Contract strategy

The FastAPI OpenAPI document is canonical. Once the backend route schemas
stabilize, generate the frontend client and complex domain types from
`/openapi.json` into a dedicated generated directory. Commit the generator
configuration and add a CI drift check so handwritten frontend types cannot
silently diverge from the backend.

Keep only cross-cutting literals and bootstrap contracts in this package. Do
not manually copy recommendation, plan, finance, or trace payload schemas here.
