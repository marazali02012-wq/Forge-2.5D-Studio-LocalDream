#!/usr/bin/env bash
set -euo pipefail
loc="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
: "${FORGE_DIRECT_TOKEN:?Set a managed secret, not a command-line argument.}"
: "${FORGE_RUNTIME_DIR:?Point to the already provisioned verified runtime.}"
python3 "$loc/../local-hybrid/launch.py" --runtime "$FORGE_RUNTIME_DIR" --check-only
if [[ -n "${FORGE_PROXY_HOST:-}" ]]; then
  exec python3 "$loc/serve_static.py" --runtime "$FORGE_RUNTIME_DIR" --port "${PORT:-7860}" --bind 0.0.0.0 --host "$FORGE_PROXY_HOST" --behind-https-proxy
fi
exec python3 "$loc/serve_static.py" --runtime "$FORGE_RUNTIME_DIR" --port "${PORT:-7860}"
