#!/usr/bin/env bash
# Prove the installed launcher writes its log to the default XDG location.
set -uo pipefail
export HOME=/tmp/fh3
export XDG_RUNTIME_DIR=/tmp/xdg-runtime; mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
rm -rf /tmp/fh3/.local/state
Xvfb :99 -screen 0 1200x900x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
XPID=$!; sleep 2
export DISPLAY=:99 GDK_BACKEND=x11 GSK_RENDERER=cairo LIBGL_ALWAYS_SOFTWARE=1
CHESS_AUTOPLAY="d2,d4" /tmp/fh3/.local/bin/chess-obsidian-ivory --quiet >/dev/null 2>&1 &
APID=$!
sleep 7
kill "$APID" 2>/dev/null; sleep 0.5; kill "$XPID" 2>/dev/null; wait 2>/dev/null
echo "=== default log location ==="
ls -lh /tmp/fh3/.local/state/chess-obsidian-ivory/ 2>/dev/null || echo "(no log directory!)"
