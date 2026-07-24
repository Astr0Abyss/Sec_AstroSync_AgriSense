# Deployment scripts

- `health-check.sh` requires both loopback `/health` and `/ready` to pass.
- `rollback.sh` accepts only an existing release below
  `/opt/iut-agent/releases`, atomically changes the `current` symlink, restarts
  `iut-agent-api`, and verifies the rollback.
- `production_preflight.py` compares pooled/direct Neon identity without
  printing connection strings, database names, users, or endpoint identifiers.
