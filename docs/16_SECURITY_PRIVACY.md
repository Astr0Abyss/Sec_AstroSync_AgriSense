# Security and Privacy

## Secrets

- Local development secrets stay in ignored environment files.
- Production secrets stay in `/opt/iut-agent/shared/.env` with mode `600`.
- Use project-scoped keys where possible.
- Never paste keys into Codex/chat prompts.
- Redact headers and URLs in logs.

## Farmer data

- Store only data required for the planning service.
- Use an anonymous/demo identity for judging unless real identity is required.
- Treat phone/subscriber IDs as sensitive.
- Never store OTP values.
- Allow explicit profile correction.
- Do not use unconfirmed model inferences as long-term facts.

## Agent safety

- Typed tool inputs/outputs
- backend authorization
- step/tool/time limits
- idempotency for side effects
- explicit human confirmation for CaaS
- no raw chain-of-thought display
- safe trace redaction

## External API safety

- Timeouts on every call
- Retry only idempotent transient failures
- Cache geocoding/soil calls
- Respect provider rate limits and attribution
- Persist relevant raw values for judge verification

## Database safety

- Parameterized queries
- migrations reviewed before application
- development branch first
- no production destructive reset command
- connection strings never logged
- unique idempotency keys for external transactions
