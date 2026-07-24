# systemd service

`iut-agent-api.service` runs the active `/opt/iut-agent/current` release as the
unprivileged `deploy` user, loads the protected shared environment file, binds
only to loopback port 3001, and restarts automatically on failure and reboot.

Install only after a release has passed the temporary port-3002 health and
readiness checks.
