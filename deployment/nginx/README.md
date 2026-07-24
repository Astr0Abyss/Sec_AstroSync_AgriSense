# Nginx placeholder

The production reverse-proxy configuration is intentionally deferred. Future
configuration must preserve request IDs, proxy only to `127.0.0.1:3001`, and
support the streaming timeouts described in `docs/12_DEPLOYMENT_PLAN.md`.
