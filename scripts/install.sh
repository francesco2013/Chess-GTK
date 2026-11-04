#!/usr/bin/env bash
# ---------------------------------------------------------------------------
#  Chess — Obsidian & Ivory · Ubuntu/Linux installer
#
#  Default: installs for the current user only (no root needed for files).
#  Dependencies are installed with apt only if they are actually missing.
#
#    ./scripts/install.sh                 install for me (~/.local)
#    ./scripts/install.sh --system        install for everyone (/usr, uses sudo)
#    ./scripts/install.sh --uninstall     remove an existing install
#    ./scripts/install.sh --no-deps       never touch apt (offline / preinstalled)
#    ./scripts/install.sh --launch        install, then start the app
#
#  The per-user install writes only under ~/.local (bin, share/applications,
#  share/icons, share/<app>) because those are the XDG locations a normal user
#  owns — it needs no root and creates no startup/autostart entries.
# ---------------------------------------------------------------------------
set -euo pipefail

APP="chess-obsidian-ivory"
PRETTY="Chess — Obsidian & Ivory"
VERSION="1.3.1"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # repo root, not scripts/
APPDIR_NAME="chess-obsidian-ivory"
DEPS=(python3-gi python3-gi-cairo gir1.2-gtk-4.0)
OPTIONAL_FONTS=(fonts-inter fonts-cantarell fonts-cormorant-garamond)

SCOPE="user"; DO_DEPS=1; DO_UNINSTALL=0; DO_LAUNCH=0

if [ -t 1 ]; then
  B=$'\033[1m'; DIM=$'\033[2m'; R=$'\033[0m'
  GRN=$'\033[32m'; YEL=$'\033[33m'; RED=$'\033[31m'; GLD=$'\033[38;5;179m'
else
  B=""; DIM=""; R=""; GRN=""; YEL=""; RED=""; GLD=""
fi

say()  { printf '%s\n' "$*"; }
ok()   { printf '  %s✔%s %s\n' "$GRN" "$R" "$*"; }
warn() { printf '  %s!%s %s\n' "$YEL" "$R" "$*"; }
die()  { printf '\n%s✖ %s%s\n\n' "$RED" "$*" "$R" >&2; exit 1; }
step() { printf '\n%s▸ %s%s\n' "$B" "$*" "$R"; }

usage() {
  cat <<EOF
${B}$PRETTY${R} $VERSION — installer

Usage: ./scripts/install.sh [options]

  (no option)     install for the current user in ~/.local  (no sudo for files)
  --system, -s    install system-wide in /usr              (uses sudo)
  --uninstall, -u remove the installation for the chosen scope
  --no-deps       skip dependency installation (offline / already installed)
  --launch        start the app when the install finishes
  --help, -h      this message
  --version       print the version

The app needs GTK 4 (4.6+ recommended) and PyGObject. If they are missing,
they are installed with apt (which needs sudo) unless --no-deps is given.
EOF
}

for arg in "$@"; do
  case "$arg" in
    --system|-s)     SCOPE="system" ;;
    --user)          SCOPE="user" ;;
    --uninstall|-u)  DO_UNINSTALL=1 ;;
    --no-deps)       DO_DEPS=0 ;;
    --launch)        DO_LAUNCH=1 ;;
    --help|-h)       usage; exit 0 ;;
    --version)       say "$VERSION"; exit 0 ;;
    *) die "unknown option: $arg  (try --help)" ;;
  esac
done

# --------------------------------------------------------------------------- #
#  Paths for the chosen scope
# --------------------------------------------------------------------------- #
if [ "$SCOPE" = "system" ]; then
  PREFIX="/usr"; APPDIR="$PREFIX/lib/$APPDIR_NAME"
  BINDIR="$PREFIX/bin"; APPSDIR="$PREFIX/share/applications"
  ICONDIR="$PREFIX/share/icons/hicolor/512x512/apps"
  SUDO="sudo"
else
  # ~/.local is used only because a per-user install must be writable without
  # root; everything the app installs lives under these XDG directories.
  PREFIX="${XDG_DATA_HOME:-$HOME/.local/share}/$APPDIR_NAME"
  APPDIR="$PREFIX"
  BINDIR="$HOME/.local/bin"; APPSDIR="$HOME/.local/share/applications"
  ICONDIR="$HOME/.local/share/icons/hicolor/512x512/apps"
  SUDO=""
fi

# --------------------------------------------------------------------------- #
#  Uninstall
# --------------------------------------------------------------------------- #
if [ "$DO_UNINSTALL" = "1" ]; then
  step "Removing $PRETTY ($SCOPE)"
  for path in "$APPDIR" "$BINDIR/$APP" "$APPSDIR/$APP.desktop" "$ICONDIR/$APP.png"; do
    if [ -e "$path" ]; then
      $SUDO rm -rf "$path" && ok "removed $path"
    fi
  done
  command -v update-desktop-database >/dev/null 2>&1 && \
    $SUDO update-desktop-database "$APPSDIR" >/dev/null 2>&1 || true
  command -v gtk-update-icon-cache >/dev/null 2>&1 && \
    $SUDO gtk-update-icon-cache -q -t -f "$(dirname "$(dirname "$ICONDIR")")" >/dev/null 2>&1 || true
  say ""
  say "${GRN}Done.${R} $PRETTY has been removed."
  exit 0
fi

# --------------------------------------------------------------------------- #
#  Preflight
# --------------------------------------------------------------------------- #
step "Preparing"
[ -f "$SRC/chess_app/__init__.py" ] || die "run this from the app folder (chess_app/ not found in $SRC)"
[ -f "$SRC/assets/icon.png" ] || warn "assets/icon.png missing — icon will be skipped"
if [ "$SCOPE" = "system" ] && ! command -v sudo >/dev/null 2>&1; then
  die "--system needs sudo, which is not available"
fi
ok "source: $SRC"

# --------------------------------------------------------------------------- #
#  Python + GTK
# --------------------------------------------------------------------------- #
# GTK 4 is what matters; the app uses no API newer than 4.2, so Ubuntu 22.04
# (GTK 4.6) works.  Anything older is refused.
GTK_PROBE='import gi; gi.require_version("Gtk","4.0"); gi.require_version("Gdk","4.0")
from gi.repository import Gtk
assert Gtk.get_major_version() == 4, "GTK 4 required"
assert (Gtk.get_minor_version(), Gtk.get_micro_version()) >= (2, 0), (Gtk.get_minor_version(), Gtk.get_micro_version())'

find_python() {
  local cand path
  for cand in /usr/bin/python3 python3 python3.13 python3.12 python3.11 python3.10; do
    path="$(command -v "$cand" 2>/dev/null || true)"
    [ -n "$path" ] || continue
    path="$(readlink -f "$path")"
    "$path" -c "$GTK_PROBE" >/dev/null 2>&1 && { printf '%s' "$path"; return 0; }
  done
  return 1
}

PY="$(find_python || true)"

if [ -z "$PY" ] && [ "$DO_DEPS" = "1" ]; then
  step "Installing GTK 4 + PyGObject"
  if ! command -v apt-get >/dev/null 2>&1; then
    die "GTK 4 / PyGObject are missing and apt-get is not available.
    Install these packages with your distribution's package manager:
      $(printf '%s ' "${DEPS[@]}")"
  fi
  missing=()
  for pkg in "${DEPS[@]}"; do
    if ! dpkg-query -W -f='${db:Status-Status}' "$pkg" 2>/dev/null | grep -q '^installed$'; then
      missing+=("$pkg")
    fi
  done
  if [ ${#missing[@]} -eq 0 ]; then
    warn "packages look installed but GTK 4 did not import — repairing"
    missing=("${DEPS[@]}")
  else
    say "  ${DIM}missing: ${missing[*]}${R}"
  fi
  sudo apt-get update -qq
  sudo apt-get install -y "${missing[@]}"
  # fonts are cosmetic: never fail the install over them
  for f in "${OPTIONAL_FONTS[@]}"; do
    dpkg-query -W -f='${db:Status-Status}' "$f" 2>/dev/null | grep -q '^installed$' || \
      sudo apt-get install -y --no-install-recommends "$f" >/dev/null 2>&1 || true
  done
  PY="$(find_python || true)"
fi

if [ -z "$PY" ]; then
  die "GTK 4 for Python was not found.
    On Ubuntu/Debian install:
      sudo apt install ${DEPS[*]}
    (python3-gi must match the system python3.)
    Then re-run: ./scripts/install.sh --no-deps"
fi
ok "python: $PY"
ok "GTK: $("$PY" -c 'import gi; gi.require_version("Gtk","4.0"); from gi.repository import Gtk; print("%d.%d.%d" % (Gtk.get_major_version(), Gtk.get_minor_version(), Gtk.get_micro_version()))')"

# --------------------------------------------------------------------------- #
#  Copy the application
# --------------------------------------------------------------------------- #
step "Installing to $APPDIR"
$SUDO mkdir -p "$APPDIR" "$BINDIR" "$APPSDIR" "$ICONDIR"
$SUDO rm -rf "$APPDIR/chess_app"
$SUDO cp -r "$SRC/chess_app" "$APPDIR/chess_app"
$SUDO find "$APPDIR/chess_app" -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
[ -f "$SRC/README.md" ] && $SUDO cp "$SRC/README.md" "$APPDIR/README.md" || true
ok "application files"

# launcher
TMPL="$(mktemp)"
cat > "$TMPL" <<LAUNCHER
#!/bin/sh
# $PRETTY launcher — generated by install.sh
cd "$APPDIR" || exit 1
exec "$PY" -m chess_app.main "\$@"
LAUNCHER
$SUDO install -m 0755 "$TMPL" "$BINDIR/$APP"
rm -f "$TMPL"
ok "command: $BINDIR/$APP"

# icon
if [ -f "$SRC/assets/icon.png" ]; then
  $SUDO install -m 0644 "$SRC/assets/icon.png" "$ICONDIR/$APP.png"
  ok "icon"
fi

# desktop entry
TMPL="$(mktemp)"
cat > "$TMPL" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Chess — Obsidian & Ivory
GenericName=Chess Game
Comment=Hand-painted GTK4 chess with a built-in engine
Exec=$BINDIR/$APP
Icon=$APP
Terminal=false
Categories=Game;BoardGame;
Keywords=chess;board;game;strategy;
StartupNotify=true
DESKTOP
$SUDO install -m 0644 "$TMPL" "$APPSDIR/$APP.desktop"
rm -f "$TMPL"
ok "menu entry"

command -v update-desktop-database >/dev/null 2>&1 && \
  $SUDO update-desktop-database "$APPSDIR" >/dev/null 2>&1 || true
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  ICONROOT="$(dirname "$(dirname "$ICONDIR")")"
  $SUDO gtk-update-icon-cache -q -t -f "$ICONROOT" >/dev/null 2>&1 || true
fi

# --------------------------------------------------------------------------- #
#  Verify
# --------------------------------------------------------------------------- #
step "Verifying"
if "$BINDIR/$APP" --version >/dev/null 2>&1; then
  ok "launcher runs"
else
  warn "the launcher did not start — run '$BINDIR/$APP' to see the error"
fi

say ""
say "${GRN}${B}$PRETTY $VERSION is installed.${R}"
say ""
say "  Launch it:   ${B}$APP${R}          ${DIM}(or from your applications menu)${R}"
if [ "$SCOPE" = "user" ]; then
  case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) warn "$HOME/.local/bin is not on your PATH — add this to ~/.profile:"
       say "      export PATH=\"\$HOME/.local/bin:\$PATH\"" ;;
  esac
fi
say "  Uninstall:   ${B}$SRC/scripts/install.sh --uninstall${R}"
say ""

if [ "$DO_LAUNCH" = "1" ]; then
  exec "$BINDIR/$APP"
fi
