#!/usr/bin/env bash
set -euo pipefail

base_url="${1:-http://127.0.0.1:3001}"

curl --fail --silent --show-error --max-time 10 "${base_url}/health" >/dev/null
curl --fail --silent --show-error --max-time 15 "${base_url}/ready" >/dev/null
