#!/usr/bin/env bash
# Burst-capture a move animation to prove the lifted-piece path renders.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; cd "$HERE"
export XDG_RUNTIME_DIR=/tmp/xdg-runtime; mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
Xvfb :99 -screen 0 1300x950x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
XPID=$!; sleep 2
export DISPLAY=:99 GDK_BACKEND=x11 GSK_RENDERER=cairo LIBGL_ALWAYS_SOFTWARE=1
CHESS_AUTOPLAY="e2,e4" /usr/bin/python3 -m chess_app.main >/tmp/chessapp.log 2>&1 &
APID=$!
sleep 5.2                      # autoplay fires at ~0.6s and ~1.0s
for i in $(seq 1 8); do
  import -window root "preview/anim_$i.png" 2>/dev/null
done
kill "$APID" 2>/dev/null; sleep 0.5; kill "$XPID" 2>/dev/null; wait 2>/dev/null
ls preview/anim_*.png | wc -l
