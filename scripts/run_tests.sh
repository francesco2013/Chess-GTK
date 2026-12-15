#!/usr/bin/env bash
# Run every suite; exits non-zero on the first failure.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # repo root
cd "$HERE"
PY=/usr/bin/python3
command -v "$PY" >/dev/null 2>&1 || PY=python3
fail=0
for t in tests/test_perft.py tests/test_ai.py tests/test_controller.py tests/test_i18n.py \
         tests/test_app_smoke.py tests/test_logging.py tests/test_sound.py \
         tests/test_music.py; do
  echo "=== $t ==="
  "$PY" "$t" || fail=1
  echo
done
[ $fail -eq 0 ] && echo "ALL SUITES PASSED" || echo "SOME SUITES FAILED"
exit $fail
