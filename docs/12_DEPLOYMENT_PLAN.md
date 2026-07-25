# Deployment Plan

## Current production status

Updated on 25 July 2026. Service health, readiness, authenticated-route
protection, frontend rendering, and production build output were verified.
The user will perform the requested signed-in CropCare field-image journey:

- Frontend: https://agrisense-ai-tier0.vercel.app
- Vercel deployment: `dpl_G6FkSKcEDEuYhFV7U2hMNYzqhSZN` (`READY`)
- Backend: https://sec-agrisense.duckdns.org
- Active backend release:
  `/opt/iut-agent/releases/20260725-052207-plan-dates`
- FastAPI service: `iut-agent-api` (active and enabled)
- Temporary service: `iut-test-api` (retained, stopped, disabled)
- Alembic: `20260724_0002`
- Nginx: HTTPS proxy to loopback port 3001 with SSE buffering disabled
- CropCare disease screening: deployed at `POST /api/v1/disease/screen`
- Saved plan retrieval: deployed at `GET /api/v1/plans` and
  `GET /api/v1/plans/{plan_id}`
- SSE recovery: missing optional soil-table data uses the documented neutral
  fallback; failed transactions roll back before failure persistence; browser
  reconnect polling is bounded and Start over remains available.
- Saved-plan dates: exact dates use either the farmer-confirmed planting date
  or the labeled deterministic current/next sourced-window anchor.

## Frontend

- Next.js on Vercel
- Deployment branch: `deploy/tier0-production`
- Environment variable:

```env
NEXT_PUBLIC_API_URL=https://sec-agrisense.duckdns.org
```

No private backend secret belongs in Vercel client variables.

## Backend VPS

Existing infrastructure is ready. Add Python/FastAPI without disrupting the test API.

### Preparation

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip libpq-dev build-essential
```

### Deployment strategy

1. Clone/release code under `/opt/iut-agent/releases/<timestamp>`.
2. Create virtual environment.
3. Install locked dependencies.
4. Run backend lint/tests.
5. Run reviewed Alembic migration against target branch.
6. Link `/opt/iut-agent/current` to release.
7. Restart `iut-agent-api`.
8. Run internal and public health checks.
9. Roll back symlink/service if unhealthy.

## Systemd unit

```ini
[Unit]
Description=AgriSense FastAPI Backend
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=deploy
Group=deploy
WorkingDirectory=/opt/iut-agent/current/apps/api
EnvironmentFile=/opt/iut-agent/shared/.env
ExecStart=/opt/iut-agent/current/apps/api/.venv/bin/uvicorn agrisense_api.main:app --host 127.0.0.1 --port 3001 --workers 2 --proxy-headers
Restart=always
RestartSec=3
TimeoutStartSec=60
TimeoutStopSec=20
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=read-only
UMask=027

[Install]
WantedBy=multi-user.target
```

The deployed unit is versioned at
`deployment/systemd/iut-agent-api.service`. `ProtectHome=read-only` is required
so psycopg can read the deploy user’s PostgreSQL TLS trust path.

## Nginx and HTTPS

- `server_name sec-agrisense.duckdns.org;`
- proxy to `127.0.0.1:3001`
- add Certbot certificate
- preserve request IDs and forwarding headers
- disable proxy buffering/cache and emit `X-Accel-Buffering: no`
- use 180-second read/send timeouts for SSE

## CORS

Production allows only `https://agrisense-ai-tier0.vercel.app`. Local
development uses its separate ignored environment.

Do not use wildcard credentials-enabled CORS.

## Production database

- The reviewed revisions are applied through `20260724_0002`.
- The authorized target contains the verified seven-crop structured data and
  42 pgvector chunks; the live retrieval path was exercised in production.
- Store production URLs only in `/opt/iut-agent/shared/.env` with mode `600`.
