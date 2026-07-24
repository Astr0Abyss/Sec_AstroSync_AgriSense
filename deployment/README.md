# Production deployment

These reviewed assets back the live Tier 0 deployment completed on 24 July
2026.

- `nginx/` contains the HTTPS/SSE reverse-proxy configuration.
- `systemd/` contains the enabled FastAPI service unit.
- `scripts/` contains safe preflight, health-check, and rollback utilities.

The backend binds only to `127.0.0.1:3001`. Future infrastructure or migration
changes still require a separate deployment review.
