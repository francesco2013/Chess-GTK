"""Sound for the desktop build, generated rather than shipped.

Every cue is synthesised once into a 44.1 kHz mono WAV in the app's state
directory and then handed to whatever audio player the system already has.
Nothing is downloaded, no asset files live in the repository, and if no player
is installed the game simply runs silently — sound is never a hard dependency.

Playback is fire-and-forget on a short-lived subprocess so a move never waits
for audio.
"""
from __future__ import annotations

import json
import logging
import math
import os
import shutil
import struct
import subprocess
import threading
import wave
from array import array

log = logging.getLogger("chessapp")

SAMPLE_RATE = 44100
APP_DIR_NAME = "chess-obsidian-ivory"

# Players in preference order. All of them take a file path (ffplay needs flags).
PLAYERS = [
    ("paplay", ["paplay"]),
    ("pw-play", ["pw-play"]),
    ("aplay", ["aplay", "-q"]),
    ("ffplay", ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]),
    ("play", ["play", "-q"]),          # sox
]

# ------------------------------------------------------------------ synthesis -
# Each cue is a list of events: ("noise"|"tone", start, duration, ...).
CUES = {
    "select": [("noise", 0.0, 0.022, 2400, 0.55)],
    "move": [("noise", 0.0, 0.046, 1500, 0.75),
             ("tone", 0.0, 0.075, 152, 0.42, "sine", 92)],
    "capture": [("noise", 0.0, 0.085, 820, 0.85),
                ("tone", 0.0, 0.13, 96, 0.55, "sine", 70),
                ("tone", 0.0, 0.06, 210, 0.22, "triangle", None)],
    "castle": [("noise", 0.0, 0.04, 1500, 0.7),
               ("tone", 0.0, 0.06, 150, 0.35, "sine", 95),
               ("noise", 0.085, 0.05, 1700, 0.7),
               ("tone", 0.085, 0.07, 170, 0.35, "sine", 110)],
    "check": [("tone", 0.0, 0.16, 1245, 0.45, "triangle", None),
              ("tone", 0.02, 0.12, 1867, 0.20, "sine", None)],
    "promote": [("tone", 0.0, 0.14, 523.25, 0.40, "triangle", None),
                ("tone", 0.085, 0.14, 659.25, 0.40, "triangle", None),
                ("tone", 0.17, 0.14, 783.99, 0.40, "triangle", None)],
    "win": [("tone", 0.0, 0.30, 523.25, 0.38, "triangle", None),
            ("tone", 0.0, 0.18, 1046.5, 0.10, "sine", None),
            ("tone", 0.105, 0.30, 659.25, 0.38, "triangle", None),
            ("tone", 0.105, 0.18, 1318.5, 0.10, "sine", None),
            ("tone", 0.21, 0.30, 783.99, 0.38, "triangle", None),
            ("tone", 0.21, 0.18, 1568.0, 0.10, "sine", None),
            ("tone", 0.315, 0.34, 1046.5, 0.38, "triangle", None),
            ("tone", 0.315, 0.20, 2093.0, 0.10, "sine", None)],
    "draw": [("tone", 0.0, 0.26, 440.0, 0.35, "triangle", None),
             ("tone", 0.13, 0.26, 349.23, 0.35, "triangle", None)],
    "undo": [("tone", 0.0, 0.11, 420.0, 0.32, "sine", 260)],
    "reject": [("tone", 0.0, 0.09, 180.0, 0.30, "square", 150)],
}

DURATIONS = {
    "select": 0.14, "move": 0.18, "capture": 0.26, "castle": 0.26, "check": 0.26,
    "promote": 0.40, "win": 0.72, "draw": 0.48, "undo": 0.18, "reject": 0.16,
}


def _biquad_bandpass(centre: float, q: float = 1.1):
    """Cookbook band-pass coefficients (stable for the range we use)."""
    w0 = 2.0 * math.pi * centre / SAMPLE_RATE
    alpha = math.sin(w0) / (2.0 * q)
    b0 = alpha
    b1 = 0.0
    b2 = -alpha
    a0 = 1.0 + alpha
    a1 = -2.0 * math.cos(w0)
    a2 = 1.0 - alpha
    return (b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)


def _add_noise(buf, start, dur, centre, gain):
    b0, b1, b2, a1, a2 = _biquad_bandpass(centre)
    i0 = int(start * SAMPLE_RATE)
    count = int(dur * SAMPLE_RATE)
    x1 = x2 = y1 = y2 = 0.0
    rnd = _lcg()
    for i in range(count):
        x = rnd() * 2.0 - 1.0
        y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1 = x1, x
        y2, y1 = y1, y
        # fast attack, exponential decay: a wooden knock rather than a click
        t = i / max(1, count - 1)
        env = math.exp(-6.0 * t) * (1.0 - math.exp(-140.0 * t))
        idx = i0 + i
        if 0 <= idx < len(buf):
            buf[idx] += y * env * gain


def _add_tone(buf, start, dur, hz, gain, shape="sine", end_hz=None):
    i0 = int(start * SAMPLE_RATE)
    count = int(dur * SAMPLE_RATE)
    phase = 0.0
    for i in range(count):
        t = i / max(1, count - 1)
        freq = hz if end_hz is None else hz * ((end_hz / hz) ** t)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        if shape == "triangle":
            value = 2.0 * abs(2.0 * ((phase / (2 * math.pi)) % 1.0) - 1.0) - 1.0
        elif shape == "square":
            value = 1.0 if math.sin(phase) >= 0 else -1.0
        else:
            value = math.sin(phase)
        env = math.exp(-4.5 * t) * (1.0 - math.exp(-260.0 * t))
        idx = i0 + i
        if 0 <= idx < len(buf):
            buf[idx] += value * env * gain


def _lcg(seed: int = 0x5EED):
    """Deterministic noise: the same cue renders byte-identically every run."""
    state = seed & 0xFFFFFFFF

    def rnd() -> float:
        nonlocal state
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        return state / 0x7FFFFFFF

    return rnd


def render_cue(kind: str) -> array:
    """Render one cue to a float buffer in [-1, 1]."""
    total = int(DURATIONS[kind] * SAMPLE_RATE)
    buf = [0.0] * total
    for event in CUES[kind]:
        if event[0] == "noise":
            _, start, dur, centre, gain = event
            _add_noise(buf, start, dur, centre, gain)
        else:
            _, start, dur, hz, gain, shape, end_hz = event
            _add_tone(buf, start, dur, hz, gain, shape, end_hz)

    peak = max(1e-9, max(abs(v) for v in buf))
    if peak > 0.98:                     # keep headroom, never clip
        buf = [v * (0.98 / peak) for v in buf]
    return buf


def write_wav(path: str, samples) -> None:
    data = array("h", (int(max(-1.0, min(1.0, v)) * 32767) for v in samples))
    if os.sys.byteorder == "big":
        data.byteswap()
    with wave.open(path, "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(SAMPLE_RATE)
        fh.writeframes(data.tobytes())


# --------------------------------------------------------------------- player -
def find_player():
    """First usable player on PATH as (name, argv prefix), else (None, None)."""
    for name, argv in PLAYERS:
        exe = shutil.which(argv[0])
        if exe:
            return name, [exe] + argv[1:]
    return None, None


class Sound:
    """Generates cues on demand and plays them without blocking the UI thread."""

    def __init__(self, enabled: bool = True, state_dir: str | None = None):
        self.state_dir = state_dir or _default_state_dir()
        self.cue_dir = os.path.join(self.state_dir, "sounds")
        self.enabled = enabled
        self._player_name, self._player_argv = find_player()
        self._files: dict[str, str] = {}
        self._lock = threading.Lock()
        self._children: list[subprocess.Popen] = []
        self._warned = False
        if self.enabled and self._player_argv is None:
            log.info("no audio player found (paplay/pw-play/aplay/ffplay/play): "
                     "chess will run silently; install pulseaudio-utils or "
                     "pipewire-bin to enable sound")
        if self.enabled and self._player_argv is not None:
            threading.Thread(target=self._prepare_all, daemon=True,
                             name="sound-prewarm").start()

    # -- files ---------------------------------------------------------------
    def _path_for(self, kind: str) -> str:
        return os.path.join(self.cue_dir, f"{kind}.wav")

    def _ensure_cue(self, kind: str) -> str:
        with self._lock:
            cached = self._files.get(kind)
            if cached and os.path.exists(cached):
                return cached
        os.makedirs(self.cue_dir, exist_ok=True)
        path = self._path_for(kind)
        if not os.path.exists(path):
            write_wav(path, render_cue(kind))
            log.debug("rendered sound cue %s", kind)
        with self._lock:
            self._files[kind] = path
        return path

    def _prepare_all(self) -> None:
        """Render every cue up front so the first move is not delayed."""
        try:
            for kind in CUES:
                self._ensure_cue(kind)
        except Exception as exc:                      # never break the game
            log.warning("could not prepare sound cues: %s", exc)

    # -- playback ------------------------------------------------------------
    def play(self, kind: str) -> bool:
        if not self.enabled or kind not in CUES:
            return False
        if self._player_argv is None:
            if not self._warned:
                log.debug("sound requested but no player is available")
                self._warned = True
            return False
        try:
            path = self._ensure_cue(kind)
        except Exception as exc:
            log.warning("could not render cue %s: %s", kind, exc)
            return False
        try:
            child = subprocess.Popen(
                self._player_argv + [path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                close_fds=True,
            )
        except Exception as exc:
            log.warning("could not start %s: %s", self._player_name, exc)
            return False
        self._children = [c for c in self._children if c.poll() is None]
        self._children.append(child)
        log.debug("played cue %s via %s", kind, self._player_name)
        return True

    # -- preference ----------------------------------------------------------
    def set_enabled(self, on: bool) -> bool:
        self.enabled = bool(on)
        self._save_preference()
        return self.enabled

    def toggle(self) -> bool:
        return self.set_enabled(not self.enabled)

    @property
    def player(self) -> str | None:
        return self._player_name

    def _prefs_path(self) -> str:
        return os.path.join(self.state_dir, "settings.json")

    def _save_preference(self) -> None:
        try:
            os.makedirs(self.state_dir, exist_ok=True)
            with open(self._prefs_path(), "w", encoding="utf-8") as fh:
                json.dump({"sound": self.enabled}, fh)
        except OSError as exc:
            log.debug("could not persist sound preference: %s", exc)

    @classmethod
    def stored_preference(cls, state_dir: str | None = None) -> bool:
        path = os.path.join(state_dir or _default_state_dir(), "settings.json")
        try:
            with open(path, encoding="utf-8") as fh:
                return bool(json.load(fh).get("sound", True))
        except (OSError, ValueError):
            return True


def _default_state_dir() -> str:
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, APP_DIR_NAME)
