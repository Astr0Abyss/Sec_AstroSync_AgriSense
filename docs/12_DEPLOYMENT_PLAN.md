# Deployment Plan

## Frontend

- Next.js on Vercel
- Production branch: `main`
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

## Planned systemd unit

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
UMask=027

[Install]
WantedBy=multi-user.target
```

Codex must adapt paths to the actual repository and test the unit before enabling it.

## Nginx and HTTPS

- `server_name sec-agrisense.duckdns.org;`
- proxy to `127.0.0.1:3001`
- add Certbot certificate
- preserve request IDs and forwarding headers
- configure reasonable timeouts for SSE

## CORS

Allow only:

- local development origin
- actual Vercel production domain

Do not use wildcard credentials-enabled CORS.

## Production database

- Apply reviewed migrations to Neon production only after development tests.
- Ingest the same source manifest and corpus version.
- Store production URLs only in `/opt/iut-agent/shared/.env` with mode `600`.
