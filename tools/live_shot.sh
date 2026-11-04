#!/usr/bin/env bash
# Launch the app on a virtual X display, grab the real window, then tear down.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"
OUT="${1:-preview/live_gtk.png}"
SIZE="${2:-1400x1000}"

export XDG_RUNTIME_DIR=/tmp/xdg-runtime
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"

Xvfb :99 -screen 0 "${SIZE}x24" -nolisten tcp >/tmp/xvfb.log 2>&1 &
XPID=$!
sleep 2

export DISPLAY=:99 GDK_BACKEND=x11 GSK_RENDERER=cairo LIBGL_ALWAYS_SOFTWARE=1
/usr/bin/python3 -m chess_app.main >/tmp/chessapp.log 2>&1 &
APID=$!
sleep 6

if ! kill -0 "$APID" 2>/dev/null; then
  echo "APP EXITED EARLY"; sed -n '1,60p' /tmp/chessapp.log
else
  import -window root "$OUT" 2>/tmp/import.log && echo "screenshot -> $OUT"
  xdotool search --name "Chess" getwindowname %@ 2>/dev/null | head -3
fi

kill "$APID" 2>/dev/null
sleep 0.7
kill "$XPID" 2>/dev/null
wait 2>/dev/null
echo "--- app log (first 40) ---"
sed -n '1,40p' /tmp/chessapp.log
