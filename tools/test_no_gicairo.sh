#!/usr/bin/env bash
# Launch the app with gi-cairo deliberately blocked, to see what breaks.
set -uo pipefail
export XDG_RUNTIME_DIR=/tmp/xdg-runtime; mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
Xvfb :99 -screen 0 1200x900x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
XPID=$!; sleep 2
export DISPLAY=:99 GDK_BACKEND=x11 GSK_RENDERER=cairo LIBGL_ALWAYS_SOFTWARE=1
export PYTHONPATH=/tmp/blockcairo
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
/usr/bin/python3 -m chess_app.main >/tmp/nocairo.log 2>&1 &
APID=$!
sleep 6
import -window root /tmp/nocairo.png 2>/dev/null && echo "shot taken"
kill "$APID" 2>/dev/null; sleep 0.5; kill "$XPID" 2>/dev/null; wait 2>/dev/null
echo "--- log (first 20 lines) ---"
sed -n '1,20p' /tmp/nocairo.log
