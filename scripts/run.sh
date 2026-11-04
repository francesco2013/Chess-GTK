#!/usr/bin/env bash
# Launch the app with the interpreter that has PyGObject (usually /usr/bin/python3).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # repo root
cd "$HERE"
PY=/usr/bin/python3
command -v "$PY" >/dev/null 2>&1 || PY=python3
exec "$PY" -m chess_app.main "$@"
