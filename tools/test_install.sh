#!/usr/bin/env bash
# Verify an installed launcher: run it headless, screenshot, then uninstall.
set -uo pipefail
LAUNCHER="$1"; UNINSTALLER="$2"; OUT="$3"
export HOME=/tmp/fh
export XDG_RUNTIME_DIR=/tmp/xdg-runtime; mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
echo "=== installed tree ==="
find /tmp/fh/.local -type f | sed 's|/tmp/fh/||' | sort
echo
echo "=== desktop entry ==="
cat /tmp/fh/.local/share/applications/chess-obsidian-ivory.desktop
echo
Xvfb :99 -screen 0 1300x950x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
XPID=$!; sleep 2
export DISPLAY=:99 GDK_BACKEND=x11 GSK_RENDERER=cairo LIBGL_ALWAYS_SOFTWARE=1
"$LAUNCHER" >/tmp/launcher.log 2>&1 &
APID=$!
sleep 6
import -window root "$OUT" 2>/dev/null && echo "shot: $OUT"
kill "$APID" 2>/dev/null; sleep 0.5; kill "$XPID" 2>/dev/null; wait 2>/dev/null
echo "--- launcher log ---"; sed -n '1,10p' /tmp/launcher.log
echo
echo "=== uninstall ==="
"$UNINSTALLER" --uninstall --no-deps 2>&1 | tail -8
echo "=== leftovers ==="
find /tmp/fh/.local -type f 2>/dev/null | sed 's|/tmp/fh/||' || echo "(none)"
