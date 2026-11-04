#!/usr/bin/env bash
# Serve the browser build of Chess — Obsidian & Ivory.
#   ./scripts/run_web.sh         # http://127.0.0.1:8787 and open a browser
#   ./scripts/run_web.sh --port 9000 --no-browser
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 server.py "$@"
