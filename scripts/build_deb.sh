#!/usr/bin/env bash
# Build a self-contained Ubuntu/Debian .deb from this source tree.
#   ./scripts/build_deb.sh            -> dist/chess-obsidian-ivory_<ver>_all.deb
# Install with: sudo apt install ./dist/chess-obsidian-ivory_1.1.0_all.deb
#          or: double-click the file in Files / Software Centre.
set -euo pipefail

APP="chess-obsidian-ivory"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$(dirname "${BASH_SOURCE[0]}")/../chess_app/__init__.py")"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST="$SRC/dist"
STAGE="$(mktemp -d)"
chmod 0755 "$STAGE"        # package root must not inherit mktemp's 0700
trap 'rm -rf "$STAGE"' EXIT

echo "▸ building $APP $VERSION"
install -d "$STAGE/DEBIAN" \
           "$STAGE/usr/lib/$APP" \
           "$STAGE/usr/bin" \
           "$STAGE/usr/share/applications" \
           "$STAGE/usr/share/icons/hicolor/512x512/apps" \
           "$STAGE/usr/share/doc/$APP"

# --- payload ---------------------------------------------------------------- #
cp -r "$SRC/chess_app" "$STAGE/usr/lib/$APP/chess_app"
cp -r "$SRC/web" "$STAGE/usr/lib/$APP/web"
install -m 0644 "$SRC/server.py" "$STAGE/usr/lib/$APP/server.py"
find "$STAGE/usr/lib/$APP" -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
if [ ! -f "$STAGE/usr/lib/$APP/web/assets/music/CREDITS.txt" ]; then
    echo "web/assets/music (recordings and CREDITS.txt) is missing" >&2
    exit 1
fi
install -m 0644 "$SRC/README.md" "$STAGE/usr/share/doc/$APP/README.md"
install -m 0644 "$SRC/assets/icon.png" "$STAGE/usr/share/icons/hicolor/512x512/apps/$APP.png"

cat > "$STAGE/usr/bin/$APP" <<'LAUNCHER'
#!/bin/sh
# Chess — Obsidian & Ivory
cd /usr/lib/chess-obsidian-ivory || exit 1
exec /usr/bin/python3 -m chess_app.main "$@"
LAUNCHER
chmod 0755 "$STAGE/usr/bin/$APP"

cat > "$STAGE/usr/bin/$APP-web" <<'LAUNCHER'
#!/bin/sh
# Chess — Obsidian & Ivory, browser build. Serves the app on localhost and
# opens a tab; a second launch just reopens the tab on the running server.
exec /usr/bin/python3 /usr/lib/chess-obsidian-ivory/server.py "$@"
LAUNCHER
chmod 0755 "$STAGE/usr/bin/$APP-web"

cat > "$STAGE/usr/share/applications/$APP.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Chess — Obsidian & Ivory
GenericName=Chess Game
Comment=Hand-painted GTK4 chess with a built-in engine
Exec=/usr/bin/$APP
Icon=$APP
Terminal=false
Categories=Game;BoardGame;
Keywords=chess;board;game;strategy;
StartupNotify=true
DESKTOP

cat > "$STAGE/usr/share/applications/$APP-web.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Chess — Obsidian & Ivory (Web)
GenericName=Chess Game
Comment=The same chess game, running in your browser
Exec=/usr/bin/$APP-web
Icon=$APP
Terminal=false
Categories=Game;BoardGame;
Keywords=chess;board;game;strategy;browser;
StartupNotify=true
DESKTOP

cat > "$STAGE/usr/share/doc/$APP/copyright" <<'COPY'
Chess — Obsidian & Ivory
Copyright (c) 2026

MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
COPY

# --- maintainer scripts ------------------------------------------------------ #
cat > "$STAGE/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
exit 0
POST
chmod 0755 "$STAGE/DEBIAN/postinst"

cat > "$STAGE/DEBIAN/postrm" <<'POST'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
exit 0
POST
chmod 0755 "$STAGE/DEBIAN/postrm"

# --- control ---------------------------------------------------------------- #
SIZE="$(du -sk --exclude=DEBIAN "$STAGE" | cut -f1)"
cat > "$STAGE/DEBIAN/control" <<CONTROL
Package: $APP
Version: $VERSION
Architecture: all
Maintainer: Chess App Bot <chess-app-bot@localhost>
Installed-Size: $SIZE
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, gir1.2-gtk-4.0, gir1.2-gstreamer-1.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good
Suggests: fonts-inter, fonts-cantarell, fonts-cormorant-garamond
Section: games
Priority: optional
Description: Hand-painted GTK4 chess game
 Chess — Obsidian & Ivory is a chess game for GTK 4, drawn entirely in
 vector graphics: sculpted ivory and obsidian pieces on a walnut board
 with brass corner pins and directional lighting.
 .
 Features a complete rules engine (castling, en passant, promotion, draw
 detection), a built-in alpha-beta engine with three strengths, two-player
 mode, legal-move hints, piece animation, an evaluation bar and a move list.
 Audio includes an original synthesised soundtrack and ten recorded jazz and
 classical tracks, with independent music volume and shuffle/Next controls.
 .
 Ships a browser build with identical rules, engine and appearance: run
 chess-obsidian-ivory-web to serve it on localhost and open a tab.
 .
 Pure Python and vanilla JavaScript; no bundled binary assets beyond the icon.
CONTROL

# --- build ------------------------------------------------------------------ #
mkdir -p "$DIST"
OUT="$DIST/${APP}_${VERSION}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$STAGE" "$OUT" >/dev/null
echo "✔ $OUT ($(du -h "$OUT" | cut -f1))"
echo
echo "Install with:"
echo "  sudo apt install $OUT       # resolves dependencies automatically"
echo "  sudo dpkg -i $OUT            # if you prefer dpkg"
