#!/usr/bin/env bash
# Launch an app payload (any directory containing chess_app/) headless and
# screenshot it.  usage: launch_payload.sh <payload-dir> <out.png> [extra args]
set -uo pipefail
PAYLOAD="$1"; OUT="$2"; shift 2
export XDG_RUNTIME_DIR=/tmp/xdg-runtime; mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
Xvfb :99 -screen 0 1300x950x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
XPID=$!; sleep 2
export DISPLAY=:99 GDK_BACKEND=x11 GSK_RENDERER=cairo LIBGL_ALWAYS_SOFTWARE=1
( cd "$PAYLOAD" && exec /usr/bin/python3 -m chess_app.main "$@" ) >/tmp/payload.log 2>&1 &
APID=$!
sleep 6
import -window root "$OUT" 2>/dev/null && echo "shot: $OUT"
xdotool search --name "Chess" getwindowname %@ 2>/dev/null | head -2
kill "$APID" 2>/dev/null; sleep 0.5; kill "$XPID" 2>/dev/null; wait 2>/dev/null
echo "--- log ---"; sed -n '1,15p' /tmp/payload.log
