#!/usr/bin/env bash
# Test suites for the browser build: rules (perft), engine, music/library and
# server checks, and a real-browser end-to-end pass over the DevTools protocol.
#   ./scripts/run_web_tests.sh          # perft to depth 3
#   ./scripts/run_web_tests.sh 4        # deeper perft
set -uo pipefail
cd "$(dirname "$0")/.."

DEPTH="${1:-3}"
FAILED=0

if ! command -v node >/dev/null 2>&1; then
  echo "node is required for the web suites (sudo apt install nodejs)"; exit 1
fi

run() {
  echo
  echo "=== $1 ==="
  shift
  if "$@"; then :; else FAILED=$((FAILED + 1)); fi
}

run "rules: perft parity (depth $DEPTH)" node tests_web/perft.mjs "$DEPTH"
run "engine: tactics + self-play" node tests_web/ai.mjs
run "language: catalogue and helpers" node tests_web/i18n.mjs
# one server for the music/library checks and the browser suite; the tests get
# its URL, they never start processes themselves
PORTFILE="$(mktemp)"
python3 server.py --no-browser --quiet --new-port --port 8931 --port-file "$PORTFILE" &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null; rm -f "$PORTFILE"' EXIT
for _ in $(seq 1 40); do [[ -s "$PORTFILE" ]] && break; sleep 0.1; done
PORT="$(cat "$PORTFILE" 2>/dev/null || echo 8931)"
export CHESS_URL="http://127.0.0.1:$PORT/"

run "music: soundtrack, library and server" node tests_web/music.mjs "$CHESS_URL"

# the e2e suite needs a chromium to drive
if command -v chromium >/dev/null 2>&1 || [[ -n "${CHROMIUM:-}" ]]; then
  run "browser: end-to-end" node tests_web/e2e.mjs
else
  echo
  echo "=== browser: end-to-end ==="
  echo "SKIP (no chromium found — set CHROMIUM=/path/to/chromium)"
fi

kill "$SERVER_PID" 2>/dev/null
rm -f "$PORTFILE"
trap - EXIT

echo
if [[ "$FAILED" -eq 0 ]]; then echo "ALL WEB SUITES PASSED"; else echo "$FAILED WEB SUITE(S) FAILED"; fi
exit "$FAILED"
