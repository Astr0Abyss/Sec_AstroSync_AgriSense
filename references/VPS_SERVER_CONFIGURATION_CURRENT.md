# IUT Agent VPS + Laptop Development Environment
## Updated deployment and implementation reference

**Project:** IUT Agentic AI Hackathon 2026
**Team:** SEC_AstroSync
**Primary operator:** Shahriar
**Last verified:** 23 July 2026
**Purpose:** Complete reference for using the prepared VPS and laptop environment to build, deploy, test, and maintain the final agentic AI project.

> Passwords, private SSH-key contents, API keys, OTPs, tokens, database credentials, bdapps passwords, and billing details are intentionally excluded.

---

## 1. Current Readiness Summary

### VPS foundation

Installed, configured, tested, enabled at boot, and verified after reboot:

```text
Ubuntu 24.04.4 LTS
Node.js 24.18.0
Nginx
Docker
UFW
Fail2ban
OpenSSH
2 GB swap
systemd service for disposable test API
public HTTP health endpoint
mock bdapps SMS callback endpoint
```

Verified active:

```text
ssh
nginx
docker
fail2ban
iut-test-api
```

Verified enabled at startup:

```text
nginx
docker
fail2ban
iut-test-api
```

Public readiness endpoint:

```text
http://89.124.108.156/health
```

Expected response:

```json
{
  "status": "ok",
  "service": "iut-agent-test-api"
}
```

### Laptop foundation

Installed and verified:

```text
Git 2.45.2.windows.1
Node.js 24.18.0
npm 11.6.0
npx 11.6.0
Python 3.11.0
pip 26.1.2
OpenSSH for Windows 9.5p2
Codex desktop app
approximately 51 GB free on C:
```

Docker Desktop is not installed locally and is not currently required.

---

## 2. VPS Information

| Item | Value |
|---|---|
| Provider | VDSina |
| Server ID | `910884` |
| Label | `IUT Agent VPS` |
| Region | Amsterdam 1, Netherlands |
| Public IPv4 | `89.124.108.156` |
| Provider hostname | `v910884.hosted-by-vdsina.com` |
| Operating system | Ubuntu 24.04.4 LTS |
| Kernel | `6.8.0-136-generic` |
| Architecture | `x86_64` |
| CPU | 2 vCPU |
| RAM | 4 GB plan, approximately 3.8 GiB usable |
| Swap | 2 GiB |
| Disk | 80 GB plan, approximately 79 GB mounted |
| Disk usage at baseline | approximately 5.7 GB used |
| Normal SSH account | `deploy` |
| Emergency account | `root`, SSH-key only |
| SSH port | `22` |
| Public HTTP port | `80` |
| Public HTTPS port | `443`, allowed but TLS not yet configured |
| Internal application port | `3001`, loopback only |

Important:

```text
Do not delete or reinstall the VPS after bdapps whitelists 89.124.108.156.
```

---

## 3. Laptop Information

### Environment

```text
Operating system: Windows
Primary shell: Windows PowerShell
Codex interface: Codex desktop app
Working user folder: C:\Users\Shahr
```

### Installed versions

```text
Git:       2.45.2.windows.1
Node.js:   24.18.0
npm:       11.6.0
npx:       11.6.0
Python:    3.11.0
pip:       26.1.2
OpenSSH:   OpenSSH_for_Windows_9.5p2
LibreSSL:  3.8.2
```

### Storage

```text
Free space on C: approximately 51 GB
```

### Codex

The Codex desktop app is installed and working under:

```text
Jatir Vai's Workspace
```

The missing `codex` PowerShell command is not a blocker because the desktop app is already available.

### Docker

Docker Desktop is not installed locally.

This is acceptable because:

- Docker is installed and active on the VPS.
- Node.js apps can run directly on the laptop.
- Docker can be installed later only if the final project requires local containers.

### SSH key

```text
Private key: C:\Users\Shahr\.ssh\id_ed25519
Public key:  C:\Users\Shahr\.ssh\id_ed25519.pub
```

Never upload or commit the private key.

---

## 4. Connection Commands

Connect:

```powershell
ssh deploy@89.124.108.156
```

Verify:

```bash
whoami
sudo whoami
```

Expected:

```text
deploy
root
```

Exit:

```bash
exit
```

Closing the laptop or terminal does not stop the VPS.

---

## 5. SSH Hardening

File:

```text
/etc/ssh/sshd_config.d/00-iut-hardening.conf
```

Settings:

```text
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
```

Check:

```bash
sudo sshd -t
sudo sshd -T | grep -E 'pubkeyauthentication|passwordauthentication|kbdinteractiveauthentication|permitrootlogin'
```

Expected:

```text
pubkeyauthentication yes
passwordauthentication no
kbdinteractiveauthentication no
permitrootlogin without-password
```

Reload:

```bash
sudo systemctl reload ssh.service
```

---

## 6. Firewall

UFW defaults:

```text
deny incoming
allow outgoing
deny routed
```

Allowed:

```text
22/tcp   OpenSSH, rate limited
80/tcp   HTTP
443/tcp  HTTPS
```

Check:

```bash
sudo ufw status verbose
```

Do not expose:

```text
3001
PostgreSQL
Redis
Docker API
internal MCP ports
database administration ports
```

---

## 7. Fail2ban

File:

```text
/etc/fail2ban/jail.d/sshd.local
```

```ini
[sshd]
enabled = true
maxretry = 5
findtime = 10m
bantime = 1h
```

Check:

```bash
sudo fail2ban-client status
sudo fail2ban-client status sshd
```

---

## 8. Swap

```text
File: /swapfile
Size: 2 GiB
Persistent entry: /swapfile none swap sw 0 0
```

Check:

```bash
free -h
swapon --show
grep '^/swapfile ' /etc/fstab
```

---

## 9. Node.js Runtime

### VPS

```text
Node.js: 24.18.0
npm: 11.6.0
npx: 11.6.0
```

Locations:

```text
/usr/local/bin/node
/usr/local/bin/npm
/usr/local/bin/npx
/opt/nodejs/node-v24.18.0-linux-x64/bin/node
```

### Laptop

```text
Node.js: 24.18.0
npm: 11.6.0
npx: 11.6.0
Location: C:\Program Files\nodejs\node.exe
```

Laptop and VPS are aligned on the same tested Node.js version.

---

## 10. Server Directory Layout

```text
/opt/iut-agent/
├── app/
├── releases/
├── shared/
├── logs/
├── scripts/
└── test-api/
```

Intended use:

```text
app/       active production project
releases/  timestamped releases
shared/    persistent environment files
logs/      optional application logs
scripts/   deploy, restart, health, rollback
test-api/  disposable readiness API
```

Ownership:

```text
deploy:deploy
```

---

## 11. Disposable Test API

Files:

```text
/opt/iut-agent/test-api/server.js
/opt/iut-agent/test-api/package.json
```

Endpoints:

```text
GET  /health
GET  /ready
POST /webhooks/bdapps/sms
```

Internal:

```text
http://127.0.0.1:3001
```

Public through Nginx:

```text
http://89.124.108.156
```

Health tests:

```bash
curl -sS http://127.0.0.1:3001/health | jq
curl -sS http://89.124.108.156/health | jq
```

Mock bdapps test:

```bash
curl -sS   -X POST   http://89.124.108.156/webhooks/bdapps/sms   -H 'Content-Type: application/json'   -H 'X-Request-Id: public-test-001'   --data '{
    "requestId": "bdapps-public-test-001",
    "message": "Public callback test",
    "sourceAddress": "masked-test-user"
  }' | jq
```

Expected:

```json
{
  "statusCode": "S1000",
  "statusDetail": "Success"
}
```

---

## 12. systemd Service

File:

```text
/etc/systemd/system/iut-test-api.service
```

Service:

```text
iut-test-api
```

Important configuration:

```text
User=deploy
Group=deploy
WorkingDirectory=/opt/iut-agent/test-api
HOST=127.0.0.1
PORT=3001
ExecStart=/usr/local/bin/node /opt/iut-agent/test-api/server.js
Restart=always
```

Commands:

```bash
sudo systemctl status iut-test-api --no-pager
sudo systemctl restart iut-test-api
sudo systemctl stop iut-test-api
sudo systemctl start iut-test-api
sudo systemctl is-active iut-test-api
sudo systemctl is-enabled iut-test-api
```

Logs:

```bash
sudo journalctl -u iut-test-api -n 100 --no-pager
sudo journalctl -u iut-test-api -f
```

---

## 13. Nginx Reverse Proxy

Files:

```text
/etc/nginx/sites-available/iut-agent
/etc/nginx/sites-enabled/iut-agent
```

Flow:

```text
Public port 80
  -> Nginx
  -> 127.0.0.1:3001
```

Validate:

```bash
sudo nginx -t
```

Reload:

```bash
sudo systemctl reload nginx
```

Public health:

```text
http://89.124.108.156/health
```

---

## 14. Port Security

Check:

```bash
sudo ss -ltnp | grep -E '(:22|:80|:443|:3001)\b'
```

Correct:

```text
0.0.0.0:22
[::]:22
0.0.0.0:80
[::]:80
127.0.0.1:3001
```

Incorrect:

```text
0.0.0.0:3001
```

Port 443 will listen after HTTPS is configured.

---

## 15. Reboot Recovery

Verified after reboot:

```text
ssh          active
nginx        active
docker       active
fail2ban     active
iut-test-api active
```

Also verified:

```text
internal health endpoint
public health endpoint
public IPv4
UFW
swap
```

---

## 16. Intended Final Architecture

```text
Users / Judges
      |
      v
Vercel frontend
      |
      | HTTPS
      v
api.<domain>
      |
      v
Nginx on VPS
      |
      v
Agent backend on 127.0.0.1:3001
      |
      +-- Agent orchestrator
      +-- LLM provider adapter
      +-- Agent tools
      +-- bdapps integration
      +-- MCP clients
      +-- External APIs
      +-- Database client
      +-- Background jobs
      +-- Logging and tracing
      |
      v
Managed database
```

All outbound bdapps requests should originate from:

```text
89.124.108.156
```

Do not call bdapps directly from browser code, Vercel client code, teammate laptops, or another unapproved server.

---

## 17. Recommended Main Routes

```text
GET  /health
GET  /ready

POST /api/agent/run
GET  /api/agent/tasks/:taskId

POST /webhooks/bdapps/sms
POST /webhooks/bdapps/sms-report
POST /webhooks/bdapps/subscription
POST /webhooks/bdapps/ussd
```

Optional:

```text
POST /api/otp/request
POST /api/otp/verify
GET  /api/subscription/status
POST /api/subscription/cancel
POST /api/agent/tasks/:taskId/cancel
```

---

## 18. Recommended Repository Layout

```text
repo/
├── apps/
│   ├── web/
│   └── api/
├── packages/
│   ├── agent/
│   ├── bdapps/
│   ├── database/
│   ├── shared/
│   └── integrations/
├── deployment/
│   ├── nginx/
│   ├── systemd/
│   └── scripts/
├── AGENTS.md
├── ARCHITECTURE.md
├── API_CONTRACT.md
├── TASKS.md
├── README.md
├── package.json
└── .env.example
```

For a smaller project, use:

```text
frontend/
backend/
deployment/
docs/
```

---

## 19. Production Environment Variables

Recommended server file:

```text
/opt/iut-agent/shared/.env
```

Example:

```env
NODE_ENV=production
HOST=127.0.0.1
PORT=3001

DATABASE_URL=

LLM_PROVIDER=
LLM_MODEL=
LLM_API_KEY=

BDAPPS_BASE_URL=https://developer.bdapps.com
BDAPPS_APPLICATION_ID=
BDAPPS_PASSWORD=
BDAPPS_SMS_SOURCE_ADDRESS=
BDAPPS_SMS_KEYWORD=

PUBLIC_APP_URL=
PUBLIC_API_URL=

LOG_LEVEL=info
```

Protect:

```bash
sudo chown deploy:deploy /opt/iut-agent/shared/.env
chmod 600 /opt/iut-agent/shared/.env
```

Recommended `.gitignore`:

```gitignore
.env
.env.*
!.env.example
*.pem
*.key
node_modules/
dist/
build/
coverage/
```

---

## 20. Replacing the Test API

Only after the final backend is ready:

```bash
cd /opt/iut-agent/app
git clone <REPOSITORY_URL> .
npm ci
npm run build
```

The real backend must bind to:

```text
127.0.0.1:3001
```

Test:

```bash
curl -sS http://127.0.0.1:3001/health | jq
```

Create a new service named:

```text
iut-agent-api.service
```

Do not overwrite the working test service before the production service passes health checks.

Then:

```bash
sudo systemctl stop iut-test-api
sudo systemctl disable iut-test-api
sudo systemctl daemon-reload
sudo systemctl enable --now iut-agent-api
```

Verify:

```bash
sudo systemctl is-active iut-agent-api
curl -sS http://127.0.0.1:3001/health | jq
curl -sS http://89.124.108.156/health | jq
```

---

## 21. Production systemd Template

```ini
[Unit]
Description=IUT Agent Production API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=deploy
Group=deploy
WorkingDirectory=/opt/iut-agent/app

EnvironmentFile=/opt/iut-agent/shared/.env

ExecStart=/usr/local/bin/node /opt/iut-agent/app/dist/server.js

Restart=always
RestartSec=3
TimeoutStartSec=30
TimeoutStopSec=20

NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true
RestrictSUIDSGID=true
UMask=027

[Install]
WantedBy=multi-user.target
```

Adjust `ExecStart` to the actual build output.

---

## 22. Domain and HTTPS

Recommended subdomain:

```text
api.<project-domain>
```

DNS:

```text
A record:
api.<project-domain> -> 89.124.108.156
```

Verify:

```bash
dig +short api.<project-domain>
```

Then update Nginx:

```nginx
server_name api.<project-domain>;
```

Configure HTTPS with Certbot/Nginx or Caddy.

Do not configure the final bdapps callback until HTTPS works.

Final callback examples:

```text
https://api.<project-domain>/webhooks/bdapps/sms
https://api.<project-domain>/webhooks/bdapps/sms-report
https://api.<project-domain>/webhooks/bdapps/subscription
```

---

## 23. GitHub Deployment

Laptop checks:

```powershell
git --version
node --version
npm --version
ssh -T git@github.com
```

Branches:

```text
main
feat/agent-backend
feat/frontend
feat/bdapps-integrations
```

First deployment:

```bash
cd /opt/iut-agent/app
git clone <REPOSITORY_URL> .
npm ci
npm run build
```

Update:

```bash
cd /opt/iut-agent/app
git fetch origin
git checkout main
git pull --ff-only origin main
npm ci
npm run build
sudo systemctl restart iut-agent-api
curl -fsS http://127.0.0.1:3001/health
```

Use a deploy key or minimum-permission token. Do not store personal full-access tokens in the repository.

---

## 24. Deployment Script Behavior

Recommended deploy script:

```text
/opt/iut-agent/scripts/deploy.sh
```

It should:

```text
1. acquire deployment lock
2. fetch main
3. create timestamped release
4. install locked dependencies
5. run lint/typecheck/tests
6. build
7. link shared .env
8. switch current symlink
9. restart production service
10. run health check
11. rollback on failure
```

Do not run destructive migrations without human review.

---

## 25. Health Check Script

```bash
#!/usr/bin/env bash
set -euo pipefail

URL="${1:-http://127.0.0.1:3001/health}"

curl   --fail   --silent   --show-error   --max-time 10   "$URL"
```

Save as:

```text
/opt/iut-agent/scripts/health-check.sh
```

Then:

```bash
chmod +x /opt/iut-agent/scripts/health-check.sh
```

---

## 26. Rollback

Recommended release structure:

```text
/opt/iut-agent/releases/20260724-120000
/opt/iut-agent/releases/20260724-140000
/opt/iut-agent/current -> latest working release
```

Rollback:

```text
switch current symlink
restart service
run health check
```

Keep at least one known working release.

---

## 27. bdapps Rules

Whitelisted IP:

```text
89.124.108.156
```

Priority:

```text
1. Subscription
2. OTP
3. SMS
4. CaaS only if useful
5. USSD only if relevant
```

Webhook handlers should:

```text
validate payload
verify applicationId
store requestId
prevent duplicate processing
acknowledge quickly
move slow work to background execution
send final result separately
redact sensitive data
```

Acknowledgement:

```json
{
  "statusCode": "S1000",
  "statusDetail": "Success"
}
```

Idempotency:

```text
If requestId already exists:
    return success
    do not execute again
```

Store for OTP:

```text
referenceNo
subscription state
masked subscriberId
verification timestamp
```

Store for SMS:

```text
incoming requestId
outgoing messageId
subscriberId
delivery status
taskId
timestamps
```

CaaS must require explicit user confirmation.

---

## 28. Agent Runtime Requirements

Minimum flow:

```text
User goal
  -> Agent interpretation
  -> Tool choice
  -> Validated execution
  -> Tool result
  -> Continue, retry, ask, escalate, or complete
```

Minimum safety:

```text
tool-call limit
overall request timeout
per-tool timeout
retry limit
idempotency
approval for risky actions
structured logs
failure states
user-visible progress
```

---

## 29. Laptop Development Workflow

Suggested working folder:

```text
D:\IUT-Hackathon
```

or:

```text
C:\Users\Shahr\Desktop\IUT-Hackathon
```

Create:

```powershell
mkdir IUT-Hackathon
cd IUT-Hackathon
git init
```

Then open in Codex.

Codex workflow:

```text
Inspect
Plan
Implement one bounded feature
Run tests
Review diff
Commit
```

Create early:

```text
AGENTS.md
ARCHITECTURE.md
API_CONTRACT.md
TASKS.md
README.md
```

---

## 30. Team Collaboration

Suggested ownership:

```text
Shahriar:
  architecture
  agent backend
  database
  integration review
  production deployment

Member 2:
  frontend
  UI states
  OTP/subscription screens
  agent timeline

Member 3:
  bdapps
  external APIs
  MCP
  deployment support
  testing
```

Rules:

```text
separate branches
no direct work on main
small pull requests
one production deployer
avoid editing shared config simultaneously
freeze architecture near submission
```

---

## 31. Useful Laptop Commands

```powershell
git --version
node --version
npm --version
npx --version
python --version
pip --version
ssh -V
```

SSH key:

```powershell
Test-Path "$env:USERPROFILE\.ssh\id_ed25519"
Test-Path "$env:USERPROFILE\.ssh\id_ed25519.pub"
```

Server health:

```powershell
curl.exe http://89.124.108.156/health
```

Connect:

```powershell
ssh deploy@89.124.108.156
```

Storage:

```powershell
Get-PSDrive C | Select-Object Used,Free
```

---

## 32. Useful VPS Commands

```bash
sudo systemctl is-active ssh nginx docker fail2ban iut-test-api
sudo systemctl is-enabled nginx docker fail2ban iut-test-api

uptime
free -h
swapon --show
df -h /

sudo ufw status verbose
sudo ss -ltnp
curl -4 -s https://api.ipify.org
echo

sudo nginx -t

sudo journalctl -u iut-test-api -n 100 --no-pager
sudo journalctl -u iut-test-api -f
```

Production later:

```bash
sudo journalctl -u iut-agent-api -n 100 --no-pager
sudo journalctl -u iut-agent-api -f
```

---

## 33. Complete Current Verification

```bash
echo "=== SYSTEM ==="
uptime
free -h
df -h /
swapon --show

echo "=== SERVICES ==="
sudo systemctl is-active ssh nginx docker fail2ban iut-test-api

echo "=== ENABLED ==="
sudo systemctl is-enabled nginx docker fail2ban iut-test-api

echo "=== SECURITY ==="
sudo ufw status
sudo fail2ban-client status sshd

echo "=== PORTS ==="
sudo ss -ltnp | grep -E '(:22|:80|:443|:3001)\b'

echo "=== INTERNAL HEALTH ==="
curl -sS http://127.0.0.1:3001/health | jq

echo "=== PUBLIC HEALTH ==="
curl -sS http://89.124.108.156/health | jq

echo "=== PUBLIC IP ==="
curl -4 -s https://api.ipify.org
echo

echo "=== REBOOT ==="
test -f /var/run/reboot-required   && echo "Reboot required"   || echo "No reboot required"
```

---

## 34. Pending Work

After the final challenge starts:

```text
fresh GitHub repository
actual project source
real database
agent tools
LLM provider
bdapps application
Subscription
OTP
SMS
domain
HTTPS
production systemd service
deployment script
rollback
monitoring
final demo
```

---

## 35. Hackathon Implementation Order

```text
1. Understand problem and judging flow
2. Create fresh repository
3. Create AGENTS.md, ARCHITECTURE.md, API_CONTRACT.md
4. Scaffold frontend/backend
5. Add /health
6. Deploy minimum backend to VPS
7. Create bdapps app and submit application ID
8. Build one working agent loop
9. Add one useful tool
10. Connect database
11. Add Subscription and OTP
12. Add SMS
13. Add visible agent progress
14. Add idempotency, timeouts, errors
15. Configure domain and HTTPS
16. Run end-to-end test
17. Freeze features
18. Prepare demo and backup recording
```

---

## 36. Emergency Recovery

API problem:

```bash
sudo systemctl status iut-test-api --no-pager -l
sudo journalctl -u iut-test-api -n 100 --no-pager
sudo systemctl restart iut-test-api
curl -sS http://127.0.0.1:3001/health | jq
```

Nginx problem:

```bash
sudo nginx -t
sudo systemctl status nginx --no-pager
sudo systemctl restart nginx
curl -sS http://127.0.0.1/health | jq
```

Public health problem:

```bash
sudo ufw status
sudo ss -ltnp | grep -E ':80|:3001'
sudo systemctl is-active nginx iut-test-api
```

PowerShell npm policy:

```powershell
Get-ExecutionPolicy -Scope CurrentUser
```

Expected:

```text
RemoteSigned
```

---

## 37. Codex Safety Rules

Codex may:

```text
inspect code
write project files
run tests
build
prepare deployment scripts
review logs
propose config changes
```

Codex should not automatically:

```text
change UFW
change SSH
change billing
delete VPS files
delete databases
rotate secrets
modify DNS
perform CaaS charges
push directly to main
run destructive migrations
```

Require human review for those actions.

---

## 38. Final Current Status

```text
VPS foundation: ready
Laptop environment: ready
Node alignment: ready
Codex desktop: ready
SSH access: ready
Firewall: ready
Fail2ban: ready
Docker on VPS: ready
Nginx: ready
systemd startup: ready
public health endpoint: ready
mock bdapps webhook: ready
reboot recovery: verified
```

Current health URL:

```text
http://89.124.108.156/health
```

Current SSH command:

```powershell
ssh deploy@89.124.108.156
```

The server and laptop are ready for the main project after the challenge begins.
