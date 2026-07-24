# RUNBOOK — AgriSense AI

## Public endpoints

```text
Frontend: assigned by Vercel
Backend: https://sec-agrisense.duckdns.org
VPS public IPv4: 89.124.108.156
Internal backend: http://127.0.0.1:3001
```

## SSH

```powershell
ssh deploy@89.124.108.156
```

## Existing VPS caution

The disposable `iut-test-api` service is the current known-good readiness service. Do not remove it until the FastAPI production service has passed internal and public health checks.

## Install Python runtime dependencies on VPS

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip libpq-dev build-essential
```

## Planned application directory

```text
/opt/iut-agent/app
/opt/iut-agent/shared/.env
/opt/iut-agent/releases
/opt/iut-agent/scripts
```

## Planned FastAPI service

Service name:

```text
iut-agent-api.service
```

Expected command after a separately reviewed deployment:

```bash
/opt/iut-agent/app/.venv/bin/uvicorn agrisense_api.main:app \
  --app-dir /opt/iut-agent/app/apps/api \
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

## HTTPS

After Nginx has `server_name sec-agrisense.duckdns.org;`:

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d sec-agrisense.duckdns.org
sudo certbot renew --dry-run
```

## Database safety

- Use the Neon development branch during implementation.
- Use `DATABASE_URL` for runtime.
- Use `DATABASE_URL_DIRECT` for Alembic and ingestion.
- Never print connection strings.
- Do not apply migrations to production without explicit approval.

## Deployment gate

Do not switch Nginx from the test service to FastAPI until all pass:

1. migration completed on development
2. backend tests pass
3. internal `/health` passes
4. internal `/ready` confirms database and graph persistence
5. public temporary path or alternate port test passes
6. environment file permissions are `600`
7. rollback command is documented
