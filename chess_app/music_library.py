"""The recorded-music library and its desktop playback backends.

The recordings live in one place, ``web/assets/music``, so the browser build
and the GTK build share the same files. The library is scanned on demand;
adding an Ogg, MP3 or FLAC file to a genre folder needs no code change.
"""
from __future__ import annotations

import logging
import os
import random
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger("chessapp")

MUSIC_MODE_OFF = "off"
MUSIC_MODE_JAZZ = "jazz"
MUSIC_MODE_CLASSICAL = "classical"
MUSIC_MODE_IVORY = "ivory"
MUSIC_MODES = (
    (MUSIC_MODE_OFF, "Off"),
    (MUSIC_MODE_JAZZ, "Jazz"),
    (MUSIC_MODE_CLASSICAL, "Classical"),
    (MUSIC_MODE_IVORY, "Ivory Avenue"),
)
MUSIC_MODE_KEYS = tuple(key for key, _label in MUSIC_MODES)
MUSIC_MODE_LABELS = dict(MUSIC_MODES)
MUSIC_GENRES = (MUSIC_MODE_JAZZ, MUSIC_MODE_CLASSICAL)
MUSIC_DEFAULT_MODE = MUSIC_MODE_IVORY
MUSIC_DEFAULT_VOLUME = 100
MUSIC_LOCAL_RELATIVE = Path("web") / "assets" / "music"
AUDIO_EXTENSIONS = (".ogg", ".oga", ".mp3", ".flac")
CREDITS_FILENAME = "CREDITS.txt"


def music_root() -> Path:
    """The shared recordings folder, next to chess_app/ in the tree or .deb."""
    return Path(__file__).resolve().parent.parent / MUSIC_LOCAL_RELATIVE


def credits_path(root: Path | None = None) -> Path:
    return Path(root or music_root()) / CREDITS_FILENAME


def clamp_volume(value, default: int = MUSIC_DEFAULT_VOLUME) -> int:
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        number = default
    return max(0, min(100, number))


def normalise_mode(value, default: str = MUSIC_DEFAULT_MODE) -> str:
    return value if value in MUSIC_MODE_KEYS else default


@dataclass(frozen=True)
class Track:
    """One audio file plus the metadata recorded for it in CREDITS.txt."""

    genre: str
    name: str
    path: str
    title: str
    composer: str
    performer: str

    @property
    def key(self) -> str:
        return f"{self.genre}/{self.name}"

    @property
    def byline(self) -> str:
        parts = [part.strip() for part in (self.composer, self.performer)
                 if part and part.strip()]
        return " · ".join(parts)


def parse_credits(path: Path) -> dict[str, dict[str, str]]:
    """Read the File:/Title:/Composer:/Performer: blocks of CREDITS.txt."""
    entries: dict[str, dict[str, str]] = {}
    current: dict[str, str] = {}
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return entries

    def flush() -> None:
        name = current.get("File", "").strip().replace("\\", "/").lstrip("./")
        if name:
            entries[name] = dict(current)
        current.clear()

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            flush()
            continue
        match = re.match(r"^([A-Za-z][A-Za-z0-9 ]*):\s*(.*)$", line)
        if match:
            current[match.group(1).strip()] = match.group(2).strip()
    flush()
    return entries


def _fallback_title(name: str) -> str:
    stem = Path(name).stem.replace("_", " ").replace("-", " ").strip()
    return " ".join(word.capitalize() for word in stem.split()) or name


def _scan_genre(root: Path, genre: str, credits: dict[str, dict[str, str]]):
    folder = root / genre
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return ()
    tracks = []
    for name in names:
        if not name.lower().endswith(AUDIO_EXTENSIONS):
            continue
        path = folder / name
        if not path.is_file():
            continue
        meta = credits.get(f"{genre}/{name}", {})
        tracks.append(Track(
            genre=genre,
            name=name,
            path=str(path),
            title=meta.get("Title") or _fallback_title(name),
            composer=meta.get("Composer", ""),
            performer=meta.get("Performer", ""),
        ))
    return tuple(tracks)


def scan_library(root: Path | None = None) -> dict[str, tuple[Track, ...]]:
    """Return the sorted tracks of each genre; a missing folder is empty."""
    base = Path(root or music_root())
    credits = parse_credits(base / CREDITS_FILENAME)
    return {genre: _scan_genre(base, genre, credits)
            for genre in MUSIC_GENRES}


def track_url(track: Track) -> str:
    """Path relative to the page (and to the repository root) for the browser."""
    return f"assets/music/{track.genre}/{track.name}"


def library_payload(root: Path | None = None) -> dict:
    """JSON-ready library served to the browser; all URLs stay relative."""
    library = scan_library(root)
    out = {genre: [
        {
            "file": f"{genre}/{track.name}",
            "url": track_url(track),
            "title": track.title,
            "composer": track.composer,
            "performer": track.performer,
            "byline": track.byline,
        }
        for track in library.get(genre, ())
    ] for genre in MUSIC_GENRES}
    out["credits_url"] = "assets/music/CREDITS.txt"
    return out


class Playlist:
    """Shuffled, endless order without repeating the previous track at a seam."""

    def __init__(self, tracks, rng=None, last_key: str | None = None):
        self.tracks = list(tracks)
        self.rng = rng or random.Random()
        self._last = last_key
        self._order: list = []
        self.index = 0
        self._reshuffle()

    def _reshuffle(self) -> None:
        order = list(self.tracks)
        self.rng.shuffle(order)
        if (len(order) > 1 and self._last is not None
                and getattr(order[0], "key", None) == self._last):
            order[0], order[1] = order[1], order[0]
        self._order = order
        self.index = 0

    @property
    def order(self):
        return tuple(self._order)

    def current(self):
        if not self._order:
            return None
        return self._order[self.index]

    def advance(self):
        if not self._order:
            return None
        current = self.current()
        if current is not None:
            self._last = getattr(current, "key", None)
        if self.index + 1 < len(self._order):
            self.index += 1
        else:
            self._reshuffle()
        return self.current()


class MusicBackend:
    """A toggleable, volume-controlled player that blocks until a track ends."""

    name = "none"
    live_volume = False

    def play(self, path, stop_event, abort_event=None) -> str:
        raise NotImplementedError

    def stop(self) -> None:
        pass

    def set_volume(self, percent: int) -> None:
        pass

    def close(self) -> None:
        self.stop()


def _load_gst():
    try:
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
        if not Gst.is_initialized():
            Gst.init(None)
        return Gst
    except Exception as exc:
        log.debug("GStreamer unavailable: %s", exc)
        return None


class GstBackend(MusicBackend):
    """GStreamer via gi: live volume, real stop and a bus EOS/ERROR watch."""

    name = "gstreamer"
    live_volume = True

    def __init__(self, gst, playbin, volume_percent: int = MUSIC_DEFAULT_VOLUME):
        self._gst = gst
        self._player = playbin
        self._bus = playbin.get_bus()
        self._stop_event = threading.Event()
        self._volume = clamp_volume(volume_percent) / 100.0
        playbin.set_property("volume", self._volume)

    def play(self, path, stop_event, abort_event=None) -> str:
        gst = self._gst
        if (self._stop_event.is_set() or stop_event.is_set()
                or (abort_event is not None and abort_event.is_set())):
            return "stopped"
        self._player.set_state(gst.State.NULL)
        self._player.set_property("uri", Path(path).resolve().as_uri())
        self._player.set_property("volume", self._volume)
        result = self._player.set_state(gst.State.PLAYING)
        if result == gst.StateChangeReturn.FAILURE:
            log.warning("GStreamer could not start %s", Path(path).name)
            return "error"

        wanted = gst.MessageType.EOS | gst.MessageType.ERROR
        while True:
            if (self._stop_event.is_set() or stop_event.is_set()
                    or (abort_event is not None and abort_event.is_set())):
                self._player.set_state(gst.State.NULL)
                return "stopped"
            message = self._bus.timed_pop_filtered(100 * gst.MSECOND, wanted)
            if message is None:
                continue
            if message.type == gst.MessageType.EOS:
                self._player.set_state(gst.State.NULL)
                return "ended"
            error, _debug = message.parse_error()
            log.warning("GStreamer could not play %s: %s",
                        Path(path).name, error.message)
            self._player.set_state(gst.State.NULL)
            return "error"

    def stop(self) -> None:
        self._stop_event.set()
        try:
            self._player.set_state(self._gst.State.NULL)
        except Exception:
            pass

    def set_volume(self, percent: int) -> None:
        self._volume = clamp_volume(percent) / 100.0
        try:
            self._player.set_property("volume", self._volume)
        except Exception:
            pass

    def close(self) -> None:
        self.stop()
        try:
            self._player.set_state(self._gst.State.NULL)
        except Exception:
            pass


class CommandBackend(MusicBackend):
    """A player process (gst-play-1.0 or ffplay) as the fallback backend."""

    def __init__(self, executable: str, kind: str,
                 volume_percent: int = MUSIC_DEFAULT_VOLUME):
        self.executable = executable
        self.kind = kind
        self.name = kind
        self._volume = clamp_volume(volume_percent)
        self._stop_event = threading.Event()
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()

    def _argv(self, path: str) -> list[str]:
        if self.kind == "gst-play-1.0":
            return [self.executable, "--no-interactive", "--volume",
                    f"{self._volume / 100.0:.3f}", path]
        return [self.executable, "-nodisp", "-autoexit", "-loglevel", "quiet",
                "-volume", str(self._volume), path]

    def _terminate(self, proc: subprocess.Popen) -> None:
        try:
            proc.terminate()
        except OSError:
            return
        try:
            proc.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
                proc.wait(timeout=1.0)
            except (OSError, subprocess.TimeoutExpired):
                pass

    def play(self, path, stop_event, abort_event=None) -> str:
        if self._stop_event.is_set() or stop_event.is_set():
            return "stopped"
        try:
            proc = subprocess.Popen(
                self._argv(path),
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, close_fds=True)
        except OSError as exc:
            log.warning("could not start %s: %s", self.kind, exc)
            return "error"
        with self._lock:
            self._proc = proc

        while True:
            if (self._stop_event.is_set() or stop_event.is_set()
                    or (abort_event is not None and abort_event.is_set())):
                self._terminate(proc)
                with self._lock:
                    self._proc = None
                return "stopped"
            code = proc.poll()
            if code is not None:
                with self._lock:
                    self._proc = None
                return "ended" if code == 0 else "error"
            time.sleep(0.05)

    def stop(self) -> None:
        self._stop_event.set()
        with self._lock:
            proc = self._proc
        if proc is not None:
            self._terminate(proc)

    def set_volume(self, percent: int) -> None:
        self._volume = clamp_volume(percent)


def _gst_can_play_ogg(gst) -> bool:
    required = ("playbin", "oggdemux", "vorbisdec", "autoaudiosink")
    return all(gst.ElementFactory.find(name) is not None for name in required)


def create_backend(volume_percent: int = MUSIC_DEFAULT_VOLUME) -> MusicBackend | None:
    """Best available Backend: GStreamer gi, gst-play-1.0, then ffplay."""
    gst = _load_gst()
    if gst is not None and _gst_can_play_ogg(gst):
        playbin = gst.ElementFactory.make("playbin", "chess-music")
        if playbin is not None:
            try:
                return GstBackend(gst, playbin, volume_percent)
            except Exception as exc:
                log.debug("could not create GStreamer music player: %s", exc)

    for executable, kind in (("gst-play-1.0", "gst-play-1.0"), ("ffplay", "ffplay")):
        found = shutil.which(executable)
        if found:
            return CommandBackend(found, kind, volume_percent)
    log.info("no music playback backend found "
             "(GStreamer, gst-play-1.0, ffplay); recordings stay silent")
    return None
