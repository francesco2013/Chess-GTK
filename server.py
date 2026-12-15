"""Serve the browser build of Chess — Obsidian & Ivory.

    python3 server.py                 # serve on port 8787 and open a local tab
    python3 server.py --port 9000     # pick the port
    python3 server.py --no-browser    # headless (do not open a tab)

Loopback only: the server binds 127.0.0.1, so nothing is reachable from
another machine and the app never contacts the network itself. Standard
library only, no dependencies.

The same server scans web/assets/music for its small /api/music manifest and
serves the audio files with their MIME types and byte-range support.
"""
from __future__ import annotations

import argparse
import http.server
import json
import os
import socket
import sys
import threading
import urllib.parse
import webbrowser

from chess_app.music_library import AUDIO_EXTENSIONS, library_payload

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")

# The service is bound to the loopback address only, by design.
LOOPBACK = "127.0.0.1"
DEFAULT_PORT = 8787


def local_url(port: int) -> str:
    """The one URL this service ever exposes."""
    return f"http://127.0.0.1:{port}/"


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".json": "application/json",
        ".webmanifest": "application/manifest+json",
        ".svg": "image/svg+xml",
        ".glb": "model/gltf-binary",
        ".ogg": "audio/ogg",
        ".oga": "audio/ogg",
        ".mp3": "audio/mpeg",
        ".flac": "audio/flac",
    }

    def end_headers(self):
        request_path = urllib.parse.urlsplit(self.path).path.lower()
        if request_path.endswith(AUDIO_EXTENSIONS):
            self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _is_music_library(self) -> bool:
        path = urllib.parse.urlsplit(self.path).path.rstrip("/")
        return path.endswith("/api/music")

    def _send_music_library(self) -> None:
        try:
            payload = library_payload(os.path.join(self.directory, "assets", "music"))
            body = json.dumps(payload).encode("utf-8")
        except Exception as exc:                      # never break the page
            self.log_error("music library scan failed: %s", exc)
            self.send_error(500, "Could not scan the music library")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        if self._is_music_library():
            self._send_music_library()
            return
        super().do_GET()

    def do_HEAD(self):
        if self._is_music_library():
            self._send_music_library()
            return
        super().do_HEAD()

    def send_head(self):
        self._range_remaining = None
        path = self.translate_path(self.path)
        header = self.headers.get("Range")
        if (header and os.path.isfile(path)
                and path.lower().endswith(AUDIO_EXTENSIONS)):
            bounds = self._parse_range(header, os.path.getsize(path))
            if bounds == "unsatisfiable":
                self.send_response(416)
                self.send_header("Content-Range",
                                 f"bytes */{os.path.getsize(path)}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return None
            if bounds is not None:
                return self._serve_range(path, bounds[0], bounds[1])
        return super().send_head()

    @staticmethod
    def _parse_range(header: str, size: int):
        if not header.startswith("bytes=") or "," in header:
            return None
        spec = header[6:].strip()
        if "-" not in spec:
            return None
        first, last = spec.split("-", 1)
        try:
            if first == "":
                suffix = int(last)
                if suffix <= 0:
                    return None
                start = max(0, size - suffix)
                end = size - 1
            else:
                start = int(first)
                end = int(last) if last else size - 1
                if start < 0:
                    return None
                end = min(end, size - 1)
        except ValueError:
            return None
        if start >= size or end < start or size <= 0:
            return "unsatisfiable"
        return start, end

    def _serve_range(self, path: str, start: int, end: int):
        try:
            handle = open(path, "rb")
        except OSError:
            self.send_error(404)
            return None
        try:
            stat = os.fstat(handle.fileno())
            length = end - start + 1
            self.send_response(206)
            self.send_header("Content-Type", self.guess_type(path))
            self.send_header("Content-Range", f"bytes {start}-{end}/{stat.st_size}")
            self.send_header("Content-Length", str(length))
            self.send_header("Last-Modified", self.date_time_string(stat.st_mtime))
            self.end_headers()
            handle.seek(start)
        except Exception:
            handle.close()
            raise
        self._range_remaining = length
        return handle

    def copyfile(self, source, outputfile):
        remaining = getattr(self, "_range_remaining", None)
        if remaining is None:
            return super().copyfile(source, outputfile)
        try:
            while remaining > 0:
                chunk = source.read(min(64 * 1024, remaining))
                if not chunk:
                    break
                outputfile.write(chunk)
                remaining -= len(chunk)
        finally:
            self._range_remaining = None

    def log_message(self, fmt, *args):
        if getattr(self.server, "quiet", False):
            return
        sys.stderr.write("  %s\n" % (fmt % args))


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    quiet = False


def already_serving(port: int) -> bool:
    """True if something is already listening on the loopback port."""
    try:
        with socket.create_connection((LOOPBACK, port), timeout=0.4):
            return True
    except OSError:
        return False


def free_port(start: int, tries: int = 30) -> int:
    for port in range(start, start + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((LOOPBACK, port))
            except OSError:
                continue
            return port
    raise SystemExit("no free port in range %d-%d" % (start, start + tries))


def main() -> int:
    ap = argparse.ArgumentParser(description="Serve the Chess web build on loopback")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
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
    if not args.new_port and args.port_file is None and already_serving(args.port):
        url = local_url(args.port)
        print("Chess — Obsidian & Ivory (web) is already running")
        print("  %s" % url)
        if not args.no_browser:
            webbrowser.open(url)      # local loopback URL only
        return 0

    port = args.port if args.new_port else free_port(args.port)
    httpd = Server((LOOPBACK, port),
                   lambda *a, **kw: Handler(*a, directory=ROOT, **kw))
    httpd.quiet = args.quiet
    url = local_url(port)

    if args.port_file:
        with open(args.port_file, "w", encoding="utf-8") as fh:
            fh.write(str(port))

    print("Chess — Obsidian & Ivory (web)")
    print("  serving %s" % ROOT)
    print("  %s" % url)
    print("  loopback only · Ctrl-C to stop")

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
