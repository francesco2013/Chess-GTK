#!/usr/bin/env python3
"""Serve the browser build of Chess — Obsidian & Ivory.

    python3 server.py                 # http://127.0.0.1:8787 and open a browser
    python3 server.py --port 9000     # pick the port
    python3 server.py --no-browser    # headless / remote use
    python3 server.py --bind 0.0.0.0  # expose on the LAN

Pure standard library: no dependencies, works offline.
"""
from __future__ import annotations

import argparse
import http.server
import os
import socket
import sys
import threading
import webbrowser

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".json": "application/json",
        ".webmanifest": "application/manifest+json",
        ".svg": "image/svg+xml",
    }

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, fmt, *args):
        if getattr(self.server, "quiet", False):
            return
        sys.stderr.write("  %s\n" % (fmt % args))


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    quiet = False


def already_serving(bind: str, port: int) -> bool:
    """True if something is already listening on this port."""
    host = "127.0.0.1" if bind in ("0.0.0.0", "") else bind
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def free_port(bind: str, start: int, tries: int = 30) -> int:
    for port in range(start, start + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((bind, port))
            except OSError:
                continue
            return port
    raise SystemExit("no free port in range %d-%d" % (start, start + tries))


def main() -> int:
    ap = argparse.ArgumentParser(description="Serve the Chess web build")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--port-file", help="write the chosen port here (scripted use)")
    ap.add_argument("--new-port", action="store_true",
                    help="start a second instance instead of reopening a running one")
    args = ap.parse_args()

    if not os.path.isdir(ROOT):
        raise SystemExit("web/ directory not found next to server.py")
    index = os.path.join(ROOT, "index.html")
    if not os.path.isfile(index):
        raise SystemExit("web/index.html not found")

    # Launching again (e.g. double-clicking the menu entry twice) should reopen
    # the tab, not start a second server or silently pick a different port.
    if not args.new_port and args.port_file is None and already_serving(args.bind, args.port):
        host = "127.0.0.1" if args.bind in ("0.0.0.0", "") else args.bind
        url = "http://%s:%d/" % (host, args.port)
        print("Chess — Obsidian & Ivory (web) is already running")
        print("  %s" % url)
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    port = args.port if args.new_port else free_port(args.bind, args.port)
    handler = lambda *a, **kw: Handler(*a, directory=ROOT, **kw)  # noqa: E731
    httpd = Server((args.bind, port), handler)
    httpd.quiet = args.quiet

    url = "http://%s:%d/" % ("127.0.0.1" if args.bind in ("0.0.0.0", "") else args.bind, port)
    if args.port_file:
        with open(args.port_file, "w", encoding="utf-8") as fh:
            fh.write(str(port))

    print("Chess — Obsidian & Ivory (web)")
    print("  serving %s" % ROOT)
    print("  %s" % url)
    print("  Ctrl-C to stop")

    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
