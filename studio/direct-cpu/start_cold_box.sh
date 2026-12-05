#!/usr/bin/env bash
# Optional init command for the pre-installed, protected test Box.
set -euo pipefail
cd -- "$(dirname -- "$0")"
: "${FORGE_COLD_PREVIEW_HOST:?Set the exact protected Upstash preview hostname}"
: "${FORGE_COLD_RUNTIME:?Set the absolute pre-installed runtime directory}"
: "${FORGE_COLD_PYTHON:?Set the absolute Python executable}"
: "${FORGE_COLD_TOKEN_FILE:?Set the private worker token file path}"
port=${FORGE_COLD_PORT:-7860}
[[ "$port" == 7860 || "$port" == 7862 ]]
[[ "$FORGE_COLD_PREVIEW_HOST" =~ ^[a-z0-9][a-z0-9-]{0,61}-${port}\.preview\.box\.upstash\.com$ ]]
[[ "$FORGE_COLD_RUNTIME" = /* && "$FORGE_COLD_PYTHON" = /* && "$FORGE_COLD_TOKEN_FILE" = /* ]]
live_token_mode=$(stat -c '%a' -- "$FORGE_COLD_TOKEN_FILE")
[[ -f "$FORGE_COLD_TOKEN_FILE" && ! -L "$FORGE_COLD_TOKEN_FILE" && "$live_token_mode" =~ ^(400|600)$ ]]
FORGE_WORKER_TOKEN=$(<"$FORGE_COLD_TOKEN_FILE")
[[ "$FORGE_WORKER_TOKEN" =~ ^[0-9a-f]{64}$ ]]
export FORGE_WORKER_TOKEN
exec "$FORGE_COLD_PYTHON" upstash_relay.py worker --bind 0.0.0.0 --behind-https-proxy \
  --port "$port" --host "$FORGE_COLD_PREVIEW_HOST" --upstream-host "$FORGE_COLD_PREVIEW_HOST" \
  --runtime "$FORGE_COLD_RUNTIME"
