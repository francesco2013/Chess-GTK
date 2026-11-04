#!/usr/bin/env bash
# Screenshot a specific app scenario on a virtual display.
#   live_scenario.sh <out.png> [app args...]
# env: SCEN_RESIZE="1000x700"  SCEN_CLICK="e2 e4"  SCEN_WAIT=6  SCEN_EXTRA_SHOT=2.0
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"
OUT="${1:-preview/scenario.png}"; shift || true
export XDG_RUNTIME_DIR=/tmp/xdg-runtime
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
SIZE="${SCEN_SIZE:-1300x950}"
Xvfb :99 -screen 0 "${SIZE}x24" -nolisten tcp >/tmp/xvfb.log 2>&1 &
XPID=$!
sleep 2
export DISPLAY=:99 GDK_BACKEND=x11 GSK_RENDERER=cairo LIBGL_ALWAYS_SOFTWARE=1
/usr/bin/python3 -m chess_app.main "$@" >/tmp/chessapp.log 2>&1 &
APID=$!
sleep "${SCEN_WAIT:-6}"

if [ -n "${SCEN_RESIZE:-}" ]; then
  xdotool search --name "Chess" windowsize "${SCEN_RESIZE%x*}" "${SCEN_RESIZE#*x}" || true
  sleep 1.2
fi

shot() { import -window root "$1" 2>/dev/null && echo "  shot: $1"; }
shot "$OUT"

if [ -n "${SCEN_EXTRA_SHOT:-}" ]; then
  sleep "${SCEN_EXTRA_SHOT}"
  shot "${OUT%.png}_b.png"
fi

kill "$APID" 2>/dev/null; sleep 0.6; kill "$XPID" 2>/dev/null; wait 2>/dev/null
echo "--- log ---"; sed -n '1,25p' /tmp/chessapp.log
