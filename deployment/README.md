# Deployment boundary

Phase 1 reserves this directory for reviewed deployment assets. It does not
deploy or alter the prepared VPS.

- `nginx/` will hold the reverse-proxy configuration.
- `systemd/` will hold the FastAPI service unit.
- `scripts/` will hold release, health-check, and rollback scripts.

Future backend processes must bind to `127.0.0.1:3001`. Do not enable any
asset from this directory without a separate deployment review.
