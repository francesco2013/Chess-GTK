#!/usr/bin/env bash
# Drive the real app with synthetic clicks: select a pawn, move it, let the
# engine reply, screenshotting each step.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"
export XDG_RUNTIME_DIR=/tmp/xdg-runtime
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
Xvfb :99 -screen 0 1300x920x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
XPID=$!
sleep 2
export DISPLAY=:99 GDK_BACKEND=x11 GSK_RENDERER=cairo LIBGL_ALWAYS_SOFTWARE=1
/usr/bin/python3 -m chess_app.main >/tmp/chessapp.log 2>&1 &
APID=$!
sleep 6

shot() { import -window root "$1" 2>/dev/null && echo "  shot: $1"; }

# board geometry in a 1240x860 window: sq=98, board origin (28, 38)
cx() { echo $(( 28 + ($1 * 2 + 1) * 49 )); }   # file index 0..7
cy() { echo $(( 38 + ($1 * 2 + 1) * 49 )); }   # row index 0..7, row 0 = rank 8

shot preview/live_1_start.png

xdotool mousemove "$(cx 4)" "$(cy 6)" click 1; sleep 0.7
shot preview/live_2_selected.png

xdotool mousemove "$(cx 4)" "$(cy 4)" click 1; sleep 1.0
shot preview/live_3_after_move.png

sleep 4                                       # engine thinks, move animates
shot preview/live_4_engine_reply.png

kill "$APID" 2>/dev/null; sleep 0.6; kill "$XPID" 2>/dev/null; wait 2>/dev/null
echo "--- app log ---"; sed -n '1,30p' /tmp/chessapp.log
