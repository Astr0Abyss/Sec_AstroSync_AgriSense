# RUNBOOK — AgriSense AI

## Public endpoints

```text
Frontend: https://agrisense-ai-tier0.vercel.app
Backend: https://sec-agrisense.duckdns.org
Health: https://sec-agrisense.duckdns.org/health
API docs: https://sec-agrisense.duckdns.org/docs
VPS public IPv4: 89.124.108.156
Internal backend: http://127.0.0.1:3001
```

## SSH

```powershell
ssh deploy@89.124.108.156
```

## Current VPS state

`iut-agent-api` is the active and enabled production service.
`iut-test-api` is retained but stopped and disabled as a rollback boundary.
Nginx proxies only to `127.0.0.1:3001`; the application port is not public.

## Install Python runtime dependencies on VPS

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip libpq-dev build-essential
```

## Application directory

```text
/opt/iut-agent/current
/opt/iut-agent/shared/.env
/opt/iut-agent/releases
/opt/iut-agent/scripts
```

## FastAPI service

Service name:

```text
iut-agent-api.service
```

Current command:

```bash
/opt/iut-agent/current/apps/api/.venv/bin/uvicorn agrisense_api.main:app \
  --host 127.0.0.1 \
  --port 3001 \
  --workers 2 \
  --proxy-headers
```

## Health checks

```bash
curl -fsS http://127.0.0.1:3001/health
curl -fsS http://127.0.0.1:3001/ready
curl -fsS https://sec-agrisense.duckdns.org/health
```

## Logs

```bash
sudo journalctl -u iut-agent-api -n 100 --no-pager
sudo journalctl -u iut-agent-api -f
```

## Restart

```bash
sudo systemctl restart iut-agent-api
sudo systemctl status iut-agent-api --no-pager -l
```

## Nginx

```bash
sudo nginx -t
sudo systemctl reload nginx
```

The checked-in Nginx template disables proxy buffering/cache, sends
`X-Accel-Buffering: no`, and uses 180-second read/send timeouts for SSE.
CORS allows only `https://agrisense-ai-tier0.vercel.app` in production.

## HTTPS

The current Let’s Encrypt certificate is installed for
`sec-agrisense.duckdns.org`. Renewal remains managed by Certbot:

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d sec-agrisense.duckdns.org
sudo certbot renew --dry-run
```

## Database safety

- Use only the explicitly approved Neon target.
- Use `DATABASE_URL` for runtime.
- Use `DATABASE_URL_DIRECT` for Alembic and ingestion.
- Never print connection strings.
- Current authorized Alembic revision: `20260725_0004`.
- Do not apply a future migration without explicit approval.

## Deployment gate

The 24 July 2026 deployment passed:

1. migration current/upgrade/current at `20260724_0002`
2. backend tests pass
3. internal `/health` passes
4. internal `/ready` confirms database and graph persistence
5. isolated loopback port 3002 and public HTTPS tests pass
6. environment file permissions are `600`
7. rollback command is installed
8. Vercel build is READY
9. the public farmer journey completes through refresh persistence
