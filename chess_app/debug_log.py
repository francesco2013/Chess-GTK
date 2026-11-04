"""Verbose, self-contained debug logging.

One file to attach to a bug report: it starts with an environment banner (OS,
GTK, Python, display backend, renderer, fonts, argv) and then records every
input event, state change, engine decision and error.

Levels: TRACE < DEBUG < INFO < WARNING < ERROR < CRITICAL.
Default is DEBUG (clicks, moves, engine, errors).  TRACE adds per-frame drawing
and raw mouse motion -- noisy, meant for short sessions.
"""
from __future__ import annotations

import datetime
import logging
import os
import platform
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler

TRACE = 5
logging.addLevelName(TRACE, "TRACE")

APP_NAME = "chess-obsidian-ivory"
MAX_BYTES = 4 * 1024 * 1024
BACKUPS = 1

_LEVELS = {
    "trace": TRACE, "debug": logging.DEBUG, "info": logging.INFO,
    "warning": logging.WARNING, "warn": logging.WARNING,
    "error": logging.ERROR, "critical": logging.CRITICAL,
}


def parse_level(value) -> int:
    if isinstance(value, int):
        return value
    text = str(value or "").strip().lower()
    if text.isdigit():
        return int(text)
    return _LEVELS.get(text, logging.DEBUG)


def default_log_path() -> str:
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, APP_NAME, "debug.log")


class _Formatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        stamp = datetime.datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        where = f"{record.module}.{record.funcName}:{record.lineno}"
        thread = "" if record.threadName == "MainThread" else f"  «{record.threadName}»"
        try:
            msg = record.getMessage()
        except Exception:
            msg = str(record.msg)
        line = f"{stamp} {record.levelname:<5} {where:<34} {msg}{thread}"
        if record.exc_info:
            line += "\n" + "".join(traceback.format_exception(*record.exc_info)).rstrip()
        return line


def _user() -> str:
    name = os.environ.get("USER") or os.environ.get("LOGNAME")
    if name:
        return name
    try:
        import pwd
        return pwd.getpwuid(os.getuid()).pw_name
    except Exception:
        return "?"


def _distro() -> str:
    try:
        with open("/etc/os-release", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
    except Exception:
        pass
    return platform.platform()


def _versions() -> list[str]:
    out = [f"python      : {platform.python_version()} ({sys.executable})"]
    try:
        import gi
        out.append(f"pygobject   : {gi.__version__}")
        gi.require_version("Gtk", "4.0")
        from gi.repository import GLib, Gtk, Pango
        out.append(f"gtk         : {Gtk.get_major_version()}.{Gtk.get_minor_version()}."
                   f"{Gtk.get_micro_version()}")
        out.append(f"glib        : {GLib.MAJOR_VERSION}.{GLib.MINOR_VERSION}.{GLib.MICRO_VERSION}")
        out.append(f"pango       : {Pango.version_string()}")
    except Exception as exc:
        out.append(f"pygobject   : unavailable ({exc})")
    try:
        import cairo
        out.append(f"pycairo     : {cairo.version} (cairo {cairo.cairo_version_string()})")
    except Exception as exc:
        out.append(f"pycairo     : unavailable ({exc})")
    try:
        import gi
        gi.require_foreign("cairo")
        out.append("gi-cairo    : OK")
    except Exception:
        out.append("gi-cairo    : MISSING (window would render blank)")
    try:
        from chess_app import __version__
    except Exception:
        from . import __version__          # type: ignore
    out.append(f"app         : {__version__}")
    out.append(f"app dir     : {os.path.dirname(os.path.abspath(__file__))}")
    return out


def _display_info() -> list[str]:
    out = []
    for key in ("XDG_SESSION_TYPE", "GDK_BACKEND", "GSK_RENDERER", "GDK_SCALE",
                "GDK_DPI_SCALE", "WAYLAND_DISPLAY", "DISPLAY", "XDG_RUNTIME_DIR",
                "XDG_STATE_HOME", "LANG", "LC_ALL"):
        val = os.environ.get(key)
        if val:
            out.append(f"  {key:<16} {val}")
    try:
        from gi.repository import Gdk
        display = Gdk.Display.get_default()
        if display is not None:
            try:
                out.append(f"  display name     {display.get_name()}")
            except Exception:
                pass
            try:
                monitors = display.get_monitors()
                for i in range(min(monitors.get_n_items(), 4)):
                    mon = monitors.get_item(i)
                    geo = mon.get_geometry()
                    out.append(f"  monitor {i}        {geo.width}x{geo.height}"
                               f" scale {mon.get_scale_factor()} {mon.get_model() or ''}".rstrip())
            except Exception:
                pass
    except Exception as exc:
        out.append(f"  (display info unavailable: {exc})")
    return out


def _font_info() -> list[str]:
    try:
        from gi.repository import Pango
        names = set()
        families = Pango.CairoFontMap.get_default().list_families()
        for fam in families:
            names.add(fam.get_name())
        wanted = ("Cantarell", "Inter", "Cormorant Garamond", "DejaVu Sans", "DejaVu Serif")
        found = [w for w in wanted if w in names]
        return [f"  families         {len(names)} total; preferred present: "
                f"{', '.join(found) if found else 'none'}"]
    except Exception:
        return []


def log_environment(logger: logging.Logger, argv=None, level=None, log_file=None):
    """Write the banner a maintainer needs before reading anything else."""
    lines = [
        "=" * 74,
        f"Chess — Obsidian & Ivory {'' if True else ''}debug session",
        "=" * 74,
        f"started     : {datetime.datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"argv        : {list(sys.argv if argv is None else argv)}",
        f"cwd         : {os.getcwd()}",
        f"user        : {_user()} (uid {os.getuid()})",
        f"host        : {platform.node()}",
        f"os          : {_distro()} [{platform.machine()}]",
        f"kernel      : {platform.release()}",
        f"log level   : {logging.getLevelName(level if level is not None else logger.getEffectiveLevel())}",
        f"log file    : {log_file or '(console only)'}",
        "--- versions ---------------------------------------------------------",
    ]
    lines += [f"  {v}" for v in _versions()]
    lines.append("--- environment ------------------------------------------------------")
    lines += _display_info()
    lines += _font_info()
    lines += ["=" * 74]
    block = "\n".join(lines)
    logger.info("\n%s", block)
    return block


def _install_excepthooks(logger: logging.Logger):
    """Log uncaught exceptions *and* keep the normal terminal output."""
    prev_main = sys.excepthook
    prev_thread = threading.excepthook

    def hook(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            prev_main(exc_type, exc_value, exc_tb)
            return
        logger.critical("UNCAUGHT EXCEPTION in main thread",
                        exc_info=(exc_type, exc_value, exc_tb))
        prev_main(exc_type, exc_value, exc_tb)      # never hide it from the user
    sys.excepthook = hook

    def thread_hook(args):
        if args.exc_type is SystemExit:
            return
        name = args.thread.name if args.thread else "?"
        logger.critical(f"UNCAUGHT EXCEPTION in thread {name}",
                        exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
        prev_thread(args)
    threading.excepthook = thread_hook


def _install_glib_handler(logger: logging.Logger):
    """Route GTK/GLib warnings and criticals into the log."""
    try:
        from gi.repository import GLib
    except Exception:
        return None
    flags = (GLib.LogLevelFlags.LEVEL_WARNING
             | GLib.LogLevelFlags.LEVEL_CRITICAL
             | GLib.LogLevelFlags.LEVEL_ERROR)

    def handler(domain, level, message, user_data):
        if level & (GLib.LogLevelFlags.LEVEL_CRITICAL | GLib.LogLevelFlags.LEVEL_ERROR):
            logger.error("glib[%s] %s", domain, message)
        else:
            logger.warning("glib[%s] %s", domain, message)
        return None

    for domain in ("Gtk", "Gdk", "GLib", "Gio", "Pango", "GdkPixbuf", "Gsk", "Graphene"):
        try:
            GLib.log_set_handler(domain, flags, handler, None)
        except Exception:
            pass
    return handler


def setup(level="debug", path=None, console=True, quiet=False) -> logging.Logger:
    """Configure logging once; safe to call repeatedly (tests, relaunches)."""
    root = logging.getLogger()
    numeric = parse_level(level)
    if getattr(root, "_chess_logging", False):
        root.setLevel(numeric)
        for h in root.handlers:
            if isinstance(h, logging.Handler) and getattr(h, "_chess_console", False):
                h.setLevel(numeric)
        return root

    root.setLevel(numeric)
    fmt = _Formatter()

    console_handler = None
    if console and not quiet:
        console_handler = logging.StreamHandler(stream=sys.stderr)
        console_handler.setFormatter(fmt)
        console_handler.setLevel(numeric)
        console_handler._chess_console = True          # type: ignore[attr-defined]
        root.addHandler(console_handler)

    resolved = None
    if path is not False:
        target = path or default_log_path()
        try:
            os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
            file_handler = RotatingFileHandler(target, maxBytes=MAX_BYTES,
                                               backupCount=BACKUPS, encoding="utf-8")
            file_handler.setFormatter(fmt)
            file_handler.setLevel(TRACE)               # file always gets everything
            root.addHandler(file_handler)
            resolved = os.path.abspath(target)
        except Exception as exc:                        # never block startup
            root.warning("could not open log file %r: %s", target, exc)

    logging.captureWarnings(True)
    _install_excepthooks(root)
    _install_glib_handler(root)
    root._chess_logging = True                          # type: ignore[attr-defined]
    root._chess_log_file = resolved                     # type: ignore[attr-defined]
    return root


def reset():
    """Tear the logging config down (tests, or switching modes at runtime)."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        if getattr(handler, "_chess_console", False) or isinstance(handler, RotatingFileHandler):
            root.removeHandler(handler)
            try:
                handler.close()
            except Exception:
                pass
    root._chess_logging = False           # type: ignore[attr-defined]
    root._chess_log_file = None           # type: ignore[attr-defined]
    root.setLevel(logging.WARNING)


def log_file_path(logger=None) -> str | None:
    target = logger if logger is not None else logging.getLogger()
    if target is not logging.getLogger():
        target = target.root            # setup() records it on the root logger
    return getattr(target, "_chess_log_file", None)


class FrameThrottle:
    """Keep per-frame logging from destroying the frame rate."""

    def __init__(self, every: int = 30):
        self.every = every
        self.count = 0

    def should_log(self, force: bool = False) -> bool:
        self.count += 1
        return force or (self.count % max(1, self.every) == 0)
