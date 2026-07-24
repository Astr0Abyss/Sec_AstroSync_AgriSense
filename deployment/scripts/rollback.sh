#!/usr/bin/env bash
set -euo pipefail

release_path="${1:?usage: rollback.sh /opt/iut-agent/releases/<release>}"

case "${release_path}" in
    /opt/iut-agent/releases/*) ;;
    *) echo "Refusing a release outside /opt/iut-agent/releases" >&2; exit 2 ;;
esac

test -d "${release_path}/apps/api"
ln -sfn "${release_path}" /opt/iut-agent/current
systemctl restart iut-agent-api
/opt/iut-agent/scripts/health-check.sh
