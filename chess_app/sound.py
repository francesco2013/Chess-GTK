"""Sound for the desktop build, generated rather than shipped.

Every cue is synthesised once into a 44.1 kHz mono WAV in the app's state
directory (the jazz soundtrack at 22.05 kHz) and then handed to whatever
audio player the system already has. Nothing is downloaded, no asset files
live in the repository, and if no player is installed the game simply runs
silently — sound is never a hard dependency.

Playback is fire-and-forget on a short-lived subprocess so a move never waits
for audio.
"""
from __future__ import annotations

import json
import logging
import math
import os
import pwd
import random
import shutil
import subprocess
import threading
import wave
from array import array

from . import music_library as music_lib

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


def write_wav(path: str, samples, rate: int = SAMPLE_RATE) -> None:
    data = array("h", (int(max(-1.0, min(1.0, v)) * 32767) for v in samples))
    if os.sys.byteorder == "big":
        data.byteswap()
    with wave.open(path, "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(rate)
        fh.writeframes(data.tobytes())


def _write_wav_atomic(path: str, samples, rate: int = SAMPLE_RATE) -> None:
    """Write next to the target and rename into place, so an interrupted
    render (or a prewarm racing a player) never leaves a half-written file."""
    temporary = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        write_wav(temporary, samples, rate=rate)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


# ------------------------------------------------------------------- music ---
# "Ivory Avenue" — an original, happy 32-bar AABA swing tune in C major.
# The same arrangement is played live by the browser build (web/js/audio.js):
#
#   * tempo 120 bpm, with the eighth notes swung onto a triplet grid
#   * piano comping through rootless jazz voicings (maj9, m9, 13, ...)
#   * an upright-style walking bass that approaches every new root by a
#     semitone
#   * ride cymbal and hi-hat pedal for the classic "ding, ding-a-ding" pulse
#   * a vibraphone playing the head, with a bridge that visits F#dim7
#
# The desktop build renders it once into a 22.05 kHz WAV and loops that file;
# the browser schedules the same bars with the Web Audio API. Nothing is
# sampled or downloaded.

MUSIC_TITLE = "Ivory Avenue"
MUSIC_RATE = 22050
MUSIC_BPM = 120.0
MUSIC_BEAT = 60.0 / MUSIC_BPM
MUSIC_BAR_BEATS = 4.0
MUSIC_BARS = 32
MUSIC_PHRASE_DUR = MUSIC_BARS * MUSIC_BAR_BEATS * MUSIC_BEAT
MUSIC_LOOPS = 2
MUSIC_XFADE = 4.0                       # default seam blend for assemble_loops
MUSIC_TAIL = 1.0                        # ringing tails folded onto the next pass
MUSIC_START_FADE = 0.01
MUSIC_END_FADE = 1.0
MUSIC_SWING = 2.0 / 3.0                # length of the first swung eighth
MUSIC_PEAK = 0.85                       # final headroom, safely below clipping
MUSIC_FILE = "music-jazz.wav"           # bumping the name retires old caches

# Music settings live in settings.json next to the cue preference. The legacy
# "music" boolean is still written for older builds and is read for migration.
MUSIC_CHOICE_SETTING = "music_choice"
MUSIC_VOLUME_SETTING = "music_volume"
MUSIC_LEGACY_SETTING = "music"

# root: bass MIDI note; third/fifth/seventh: semitones above it; voicing:
# the piano's rootless right hand (MIDI notes, comfortable middle register).
MUSIC_CHORDS = {
    "Cmaj7": {"root": 36, "third": 4, "fifth": 7, "seventh": 11,
              "voicing": (64, 67, 71, 74)},                    # E G B D
    "Am7": {"root": 33, "third": 3, "fifth": 7, "seventh": 10,
            "voicing": (67, 72, 76)},                          # G C E
    "Dm7": {"root": 38, "third": 3, "fifth": 7, "seventh": 10,
            "voicing": (65, 69, 72, 76)},                      # F A C E
    "G7": {"root": 43, "third": 4, "fifth": 7, "seventh": 10,
           "voicing": (65, 69, 71, 76)},                       # F A B E
    "Em7": {"root": 40, "third": 3, "fifth": 7, "seventh": 10,
            "voicing": (67, 71, 74, 78)},                      # G B D F#
    "A7": {"root": 33, "third": 4, "fifth": 7, "seventh": 10,
           "voicing": (67, 71, 73, 76)},                       # G B C# E
    "Fmaj7": {"root": 41, "third": 4, "fifth": 7, "seventh": 11,
              "voicing": (64, 67, 69, 72)},                    # E G A C
    "F#dim7": {"root": 42, "third": 3, "fifth": 6, "seventh": 9,
               "voicing": (66, 69, 72, 75)},                   # F# A C Eb
}

# One bar per entry; two names split the bar into two-beat chords.
# A A' | B | A, with a ii-V turnaround into the top of the loop.
MUSIC_PROGRESSION = (
    ("Cmaj7",), ("Am7",), ("Dm7",), ("G7",),
    ("Em7",), ("A7",), ("Dm7",), ("G7",),
    ("Cmaj7",), ("Am7",), ("Dm7",), ("G7",),
    ("Em7", "A7"), ("Dm7", "G7"), ("Cmaj7",), ("Cmaj7",),
    ("Fmaj7",), ("F#dim7",), ("Cmaj7",), ("A7",),
    ("Dm7",), ("G7",), ("Em7", "A7"), ("Dm7", "G7"),
    ("Cmaj7",), ("Am7",), ("Dm7",), ("G7",),
    ("Em7", "A7"), ("Dm7", "G7"), ("Cmaj7",), ("Dm7", "G7"),
)

# The vibraphone head, written in straight eighth-note positions (beats
# within the bar, length in beats, note name). _swing() turns the eighths
# into the lopsided feel once the time comes to render them.
MUSIC_MELODY = (
    # A
    ((0.0, 0.5, "E5"), (0.5, 0.5, "G5"), (1.0, 1.5, "B5"),
     (2.5, 0.5, "A5"), (3.0, 1.0, "G5")),
    ((0.0, 0.5, "E5"), (0.5, 0.5, "C5"), (1.0, 1.0, "A4"),
     (2.0, 0.5, "C5"), (2.5, 0.5, "E5"), (3.0, 1.0, "G5")),
    ((0.0, 0.5, "F5"), (0.5, 0.5, "E5"), (1.0, 1.0, "D5"),
     (2.0, 0.5, "A4"), (2.5, 0.5, "C5"), (3.0, 1.0, "D5")),
    ((0.0, 1.0, "B4"), (1.0, 0.5, "D5"), (1.5, 0.5, "F5"),
     (2.0, 1.0, "E5"), (3.0, 1.0, "D5")),
    ((0.0, 0.5, "G5"), (0.5, 0.5, "E5"), (1.0, 1.0, "B4"),
     (2.0, 0.5, "D5"), (2.5, 0.5, "E5"), (3.0, 1.0, "G5")),
    ((0.0, 0.5, "E5"), (0.5, 0.5, "C#5"), (1.0, 1.5, "A4"),
     (2.5, 0.5, "C#5"), (3.0, 1.0, "E5")),
    ((0.0, 1.0, "F5"), (1.0, 0.5, "D5"), (1.5, 0.5, "E5"),
     (2.0, 1.0, "F5"), (3.0, 0.5, "E5"), (3.5, 0.5, "C5")),
    ((0.0, 1.5, "D5"), (1.5, 0.5, "B4"), (2.0, 0.5, "G4"),
     (2.5, 0.5, "A4"), (3.0, 0.5, "B4"), (3.5, 0.5, "D5")),
    # A' (same opening, a new answer)
    ((0.0, 0.5, "E5"), (0.5, 0.5, "G5"), (1.0, 1.5, "B5"),
     (2.5, 0.5, "A5"), (3.0, 1.0, "G5")),
    ((0.0, 0.5, "E5"), (0.5, 0.5, "C5"), (1.0, 1.0, "A4"),
     (2.0, 0.5, "C5"), (2.5, 0.5, "E5"), (3.0, 1.0, "G5")),
    ((0.0, 1.0, "A4"), (1.0, 0.5, "C5"), (1.5, 0.5, "D5"),
     (2.0, 0.5, "F5"), (2.5, 0.5, "E5"), (3.0, 1.0, "D5")),
    ((0.0, 1.0, "B4"), (1.0, 0.5, "D5"), (1.5, 0.5, "F5"),
     (2.0, 1.0, "G5"), (3.0, 0.5, "F5"), (3.5, 0.5, "D5")),
    ((0.0, 0.5, "E5"), (0.5, 0.5, "G5"), (1.0, 1.0, "B5"),
     (2.0, 0.5, "A5"), (2.5, 0.5, "G5"), (3.0, 1.0, "E5")),
    ((0.0, 0.5, "C#5"), (0.5, 0.5, "E5"), (1.0, 1.0, "G5"),
     (2.0, 0.5, "E5"), (2.5, 0.5, "C#5"), (3.0, 1.0, "A4")),
    ((0.0, 0.5, "E5"), (0.5, 0.5, "G5"), (1.0, 0.5, "A5"),
     (1.5, 0.5, "G5"), (2.0, 1.0, "E5"), (3.0, 1.0, "C5")),
    ((3.0, 0.5, "G5"), (3.5, 0.5, "A5")),          # pickup into the bridge
    # B
    ((0.0, 1.0, "C6"), (1.0, 0.5, "A5"), (1.5, 0.5, "G5"),
     (2.0, 1.5, "A5"), (3.5, 0.5, "C6")),
    ((0.0, 0.5, "F#5"), (0.5, 0.5, "A5"), (1.0, 1.0, "C6"),
     (2.0, 0.5, "A5"), (2.5, 0.5, "F#5"), (3.0, 1.0, "D5")),
    ((0.0, 0.5, "E5"), (0.5, 0.5, "G5"), (1.0, 1.5, "B5"),
     (2.5, 0.5, "A5"), (3.0, 1.0, "G5")),
    ((0.0, 1.0, "E5"), (1.0, 0.5, "C#5"), (1.5, 0.5, "E5"),
     (2.0, 1.0, "G5"), (3.0, 1.0, "E5")),
    ((0.0, 0.5, "F5"), (0.5, 0.5, "G5"), (1.0, 1.0, "A5"),
     (2.0, 0.5, "F5"), (2.5, 0.5, "E5"), (3.0, 1.0, "D5")),
    ((0.0, 1.0, "B4"), (1.0, 0.5, "D5"), (1.5, 0.5, "F5"),
     (2.0, 1.0, "E5"), (3.0, 1.0, "D5")),
    ((0.0, 0.5, "E5"), (0.5, 0.5, "G5"), (1.0, 1.0, "B5"),
     (2.0, 0.5, "C#5"), (2.5, 0.5, "E5"), (3.0, 1.0, "G5")),
    ((0.0, 1.0, "F5"), (1.0, 0.5, "E5"), (1.5, 0.5, "D5"),
     (2.0, 1.0, "B4"), (3.0, 0.5, "D5"), (3.5, 0.5, "F5")),
    # A (home, with a turnaround that leads back to the top)
    ((0.0, 0.5, "E5"), (0.5, 0.5, "G5"), (1.0, 1.5, "B5"),
     (2.5, 0.5, "A5"), (3.0, 1.0, "G5")),
    ((0.0, 0.5, "E5"), (0.5, 0.5, "C5"), (1.0, 0.5, "A4"),
     (1.5, 0.5, "C5"), (2.0, 0.5, "E5"), (2.5, 0.5, "G5"),
     (3.0, 1.0, "E5")),
    ((0.0, 0.5, "F5"), (0.5, 0.5, "E5"), (1.0, 1.0, "D5"),
     (2.0, 0.5, "A4"), (2.5, 0.5, "C5"), (3.0, 1.0, "D5")),
    ((0.0, 1.0, "B4"), (1.0, 0.5, "D5"), (1.5, 0.5, "F5"),
     (2.0, 1.0, "E5"), (3.0, 1.0, "D5")),
    ((0.0, 0.5, "G5"), (0.5, 0.5, "E5"), (1.0, 1.0, "B4"),
     (2.0, 0.5, "D5"), (2.5, 0.5, "C#5"), (3.0, 1.0, "A4")),
    ((0.0, 1.0, "D5"), (1.0, 0.5, "F5"), (1.5, 0.5, "A5"),
     (2.0, 0.5, "G5"), (2.5, 0.5, "F5"), (3.0, 1.0, "D5")),
    ((0.0, 2.0, "E5"), (2.0, 1.0, "G5"), (3.0, 1.0, "C5")),
    ((0.0, 1.0, "A4"), (1.0, 0.5, "C5"), (1.5, 0.5, "D5"),
     (2.0, 0.5, "F5"), (2.5, 0.5, "E5"), (3.0, 1.0, "D5")),
)

# Piano comping rhythms (beat, length in beats) and the pattern chosen for
# each of the 32 bars. Syncopated, but never so busy that the head gets lost.
MUSIC_COMP = (
    ((0.0, 0.75), (1.5, 0.4), (3.0, 0.8)),
    ((0.0, 1.0), (2.0, 0.5), (3.0, 0.75)),
    ((0.5, 0.5), (1.5, 0.75), (2.5, 0.4), (3.5, 0.4)),
    ((0.0, 0.5), (1.0, 0.75), (2.5, 0.5), (3.5, 0.4)),
    ((0.0, 1.5), (2.5, 0.5), (3.5, 0.4)),
    ((0.0, 0.5), (1.5, 0.5), (2.0, 0.75), (3.5, 0.4)),
    ((1.0, 0.75), (2.5, 0.5), (3.0, 0.75)),
    ((0.0, 0.75), (2.5, 0.75)),
)
MUSIC_COMP_BARS = (
    0, 2, 1, 3, 0, 2, 1, 4,                # A
    2, 0, 4, 3, 1, 2, 5, 4,                # A'
    0, 1, 2, 3, 4, 5, 6, 7,                # B
    0, 2, 1, 3, 0, 2, 6, 7,                # A / turnaround
)

# The swing ride pattern: quarter notes with the second eighth thrown in
# after beats two and four. Hi-hat pedal marks the backbeat.
MUSIC_RIDE = ((0.0, 1.0), (1.0, 0.78), (1.5, 0.58),
              (2.0, 0.9), (3.0, 0.78), (3.5, 0.58))
MUSIC_HATS = (1.0, 3.0)

_NOTE_SEMITONES = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
    "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10,
    "B": 11,
}


def _swing(beat: float) -> float:
    """Map a straight score position (in beats) onto a swing triplet grid.

    An eighth on the half-beat is delayed to two thirds of the beat, and the
    next eighth is shortened to fit; everything on a quarter-note stays put.
    """
    whole = math.floor(beat + 1e-9)
    frac = beat - whole
    if frac < 0.5:
        return whole + frac * (4.0 / 3.0)
    return whole + 2.0 / 3.0 + (frac - 0.5) * (2.0 / 3.0)


def _midi_hz(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def _note_hz(name: str) -> float:
    """'F#5' -> frequency in Hz (A4 = 440)."""
    if len(name) > 2 and name[1] in "#b":
        pitch, octave = name[:2], int(name[2:])
    else:
        pitch, octave = name[0], int(name[1:])
    midi = 12 * (octave + 1) + _NOTE_SEMITONES[pitch]
    return _midi_hz(midi)


def _bar_segments(chords):
    """[(chord, start beat, beats)] for a bar of one or two chords."""
    if len(chords) == 1:
        return ((chords[0], 0.0, MUSIC_BAR_BEATS),)
    return tuple((name, MUSIC_BAR_BEATS * i / len(chords),
                  MUSIC_BAR_BEATS / len(chords))
                 for i, name in enumerate(chords))


def _chord_at(chords, position: float) -> str:
    for name, start, beats in _bar_segments(chords):
        if start <= position < start + beats:
            return name
    return _bar_segments(chords)[-1][0]


def _approach(root: int, target: int) -> int:
    """The chromatic neighbour of the next root that is closest to this one."""
    below, above = target - 1, target + 1
    return below if abs(below - root) <= abs(above - root) else above


def _bass_line(bar_idx: int):
    """Four quarter notes of walking bass, always leading somewhere."""
    chords = MUSIC_PROGRESSION[bar_idx]
    segments = _bar_segments(chords)
    following = MUSIC_PROGRESSION[(bar_idx + 1) % MUSIC_BARS][0]
    notes = []
    for i, (name, start, beats) in enumerate(segments):
        chord = MUSIC_CHORDS[name]
        root = chord["root"]
        next_name = (segments[i + 1][0] if i + 1 < len(segments) else following)
        next_root = MUSIC_CHORDS[next_name]["root"]
        if beats >= MUSIC_BAR_BEATS:
            middle = ((chord["third"], chord["fifth"]) if bar_idx % 2 == 0
                      else (chord["fifth"], chord["third"]))
            notes.extend(((start, root), (start + 1, root + middle[0]),
                          (start + 2, root + middle[1]),
                          (start + 3, _approach(root, next_root))))
        else:
            notes.extend(((start, root), (start + beats / 2,
                                          _approach(root, next_root))))
    return tuple(notes)


def _add_vibraphone(buf, rate, start, dur, hz, gain):
    """A vibraphone bar: a quick mallet strike, a long ring and the motor's
    gentle tremolo. Partials are the bar's 1 : 4 : 10 overtones."""
    i0 = int(start * rate)
    if i0 >= len(buf):
        return
    count = int((dur + 0.5) * rate)
    limit = min(count, len(buf) - i0)
    w1 = math.tau * hz / rate
    w4, w10 = 4.0 * w1, 10.0 * w1
    p1 = p4 = p10 = 0.0
    decay = 2.4
    for i in range(limit):
        t = i / rate
        attack = min(1.0, t / 0.006)
        out = math.sin(p1) * math.exp(-decay * t)
        out += 0.18 * math.sin(p4) * math.exp(-4.4 * t)
        out += 0.05 * math.sin(p10) * math.exp(-6.5 * t)
        out *= attack
        if t > dur:
            out *= math.exp(-14.0 * (t - dur))
        out *= 1.0 + 0.07 * math.sin(math.tau * 4.8 * t)
        buf[i0 + i] += out * gain
        p1 += w1
        p4 += w4
        p10 += w10


def _add_piano_note(buf, rate, start, dur, hz, gain):
    """A warm, slightly inharmonic piano tone with a fast hammer attack."""
    i0 = int(start * rate)
    if i0 >= len(buf):
        return
    count = int((dur + 0.16) * rate)
    limit = min(count, len(buf) - i0)
    w1 = math.tau * hz / rate
    w2, w3 = 2.002 * w1, 3.006 * w1
    p1 = p2 = p3 = 0.0
    for i in range(limit):
        t = i / rate
        attack = 1.0 - math.exp(-400.0 * t)
        out = math.sin(p1) * math.exp(-2.6 * t)
        out += 0.38 * math.sin(p2) * math.exp(-3.9 * t)
        out += 0.14 * math.sin(p3) * math.exp(-5.4 * t)
        out *= attack
        if t > dur:
            out *= math.exp(-28.0 * (t - dur))
        buf[i0 + i] += out * gain
        p1 += w1
        p2 += w2
        p3 += w3


def _add_bass_note(buf, rate, start, dur, hz, gain):
    """Plucked upright bass: a strong fundamental and a short finger noise."""
    i0 = int(start * rate)
    if i0 >= len(buf):
        return
    count = int((dur + 0.12) * rate)
    limit = min(count, len(buf) - i0)
    w1 = math.tau * hz / rate
    w2, w3 = 2.0 * w1, 3.0 * w1
    p1 = p2 = p3 = 0.0
    for i in range(limit):
        t = i / rate
        attack = 1.0 - math.exp(-350.0 * t)
        out = math.sin(p1) * math.exp(-2.1 * t)
        out += 0.34 * math.sin(p2) * math.exp(-3.2 * t)
        out += 0.10 * math.sin(p3) * math.exp(-4.6 * t)
        out *= attack
        if t > dur:
            out *= math.exp(-20.0 * (t - dur))
        buf[i0 + i] += out * gain
        p1 += w1
        p2 += w2
        p3 += w3


def _add_ride(buf, rate, start, gain, seed):
    """Ride cymbal: a bright wash of high-passed noise under an inharmonic
    'ping' made of three clustered partials."""
    i0 = int(start * rate)
    if i0 >= len(buf):
        return
    count = int(0.36 * rate)
    limit = min(count, len(buf) - i0)
    rnd = _lcg(seed)
    w1 = math.tau * 3180.0 / rate
    w2 = math.tau * 4670.0 / rate
    w3 = math.tau * 6890.0 / rate
    p1 = p2 = p3 = 0.0
    previous = 0.0
    for i in range(limit):
        t = i / rate
        noise = rnd() * 2.0 - 1.0
        wash = noise - previous               # one-zero high-pass
        previous = noise
        attack = 1.0 - math.exp(-1600.0 * t)
        ping = (0.42 * math.sin(p1) * math.exp(-24.0 * t)
                + 0.30 * math.sin(p2) * math.exp(-29.0 * t)
                + 0.18 * math.sin(p3) * math.exp(-35.0 * t))
        wash *= 0.16 * math.exp(-17.0 * t)
        buf[i0 + i] += (ping + wash) * attack * gain
        p1 += w1
        p2 += w2
        p3 += w3


def _add_hat(buf, rate, start, gain, seed):
    """Short, bright closed hi-hat pedal."""
    i0 = int(start * rate)
    if i0 >= len(buf):
        return
    count = int(0.12 * rate)
    limit = min(count, len(buf) - i0)
    rnd = _lcg(seed)
    previous = 0.0
    for i in range(limit):
        t = i / rate
        noise = rnd() * 2.0 - 1.0
        high = noise - previous
        previous = noise
        env = (1.0 - math.exp(-2500.0 * t)) * math.exp(-55.0 * t)
        buf[i0 + i] += high * env * gain


def _render_music_buffer(seed: int, total_dur: float):
    """All notes whose attacks fall within `total_dur`, without normalising."""
    total = int(total_dur * MUSIC_RATE)
    buf = [0.0] * total
    for bar_idx in range(MUSIC_BARS):
        bar_start = bar_idx * MUSIC_BAR_BEATS * MUSIC_BEAT
        if bar_start >= total_dur:
            break
        chords = MUSIC_PROGRESSION[bar_idx]

        # -- rhythm section ------------------------------------------------- #
        for hit, (position, accent) in enumerate(MUSIC_RIDE):
            start = bar_start + _swing(position) * MUSIC_BEAT
            if start >= total_dur:
                continue
            _add_ride(buf, MUSIC_RATE, start, 0.052 * accent,
                      seed + bar_idx * 131 + hit * 17)
        for hit, position in enumerate(MUSIC_HATS):
            start = bar_start + _swing(position) * MUSIC_BEAT
            if start >= total_dur:
                continue
            _add_hat(buf, MUSIC_RATE, start, 0.023,
                     seed + 7919 + bar_idx * 131 + hit * 29)

        # -- piano comping --------------------------------------------------- #
        for hit, (position, length) in enumerate(MUSIC_COMP[MUSIC_COMP_BARS[bar_idx]]):
            start = bar_start + _swing(position) * MUSIC_BEAT
            if start >= total_dur:
                continue
            dur = (_swing(position + length) - _swing(position)) * MUSIC_BEAT
            accent = 1.0 if position in (0.0, 2.0) else 0.8
            chord = MUSIC_CHORDS[_chord_at(chords, position)]
            for midi in chord["voicing"]:
                _add_piano_note(buf, MUSIC_RATE, start, dur, _midi_hz(midi),
                                0.040 * accent)

        # -- walking bass ---------------------------------------------------- #
        for position, midi in _bass_line(bar_idx):
            start = bar_start + _swing(position) * MUSIC_BEAT
            if start >= total_dur:
                continue
            _add_bass_note(buf, MUSIC_RATE, start, 0.92 * MUSIC_BEAT,
                           _midi_hz(midi), 0.17)

        # -- vibraphone head ------------------------------------------------- #
        for position, length, note in MUSIC_MELODY[bar_idx]:
            start = bar_start + _swing(position) * MUSIC_BEAT
            if start >= total_dur:
                continue
            dur = (_swing(position + length) - _swing(position)) * MUSIC_BEAT
            _add_vibraphone(buf, MUSIC_RATE, start, dur, _note_hz(note), 0.125)

    return buf


def _normalise_music(buf):
    peak = max(abs(v) for v in buf) if buf else 0.0
    if peak > 1e-9:
        scale = MUSIC_PEAK / peak
        buf = [v * scale for v in buf]
    return buf


def render_music_phrase(seed: int = 0x5EED, duration: float | None = None):
    """One pass of the 32-bar tune as a float buffer.

    `duration` renders only the first N seconds — the test suite uses it to
    keep its checks fast; the soundtrack itself always uses the full phrase.
    """
    total_dur = (MUSIC_PHRASE_DUR if duration is None
                 else min(max(0.0, duration), MUSIC_PHRASE_DUR))
    return _normalise_music(_render_music_buffer(seed, total_dur))


def _fold_loop_tail(buffer, cycle_len: int):
    """Wrap a cycle's ringing tail (everything past `cycle_len`) onto its
    first samples, so ending and starting the loop is one continuous phrase."""
    out = list(buffer[:cycle_len])
    for i, value in enumerate(buffer[cycle_len:cycle_len * 2]):
        out[i] += value
    return out


def render_music_cycle(seed: int = 0x5EED):
    """One seamless 64-second pass: the final notes' tails are folded back
    onto the top of the tune, exactly as the browser scheduler lets them ring
    across the loop boundary."""
    cycle_len = int(MUSIC_PHRASE_DUR * MUSIC_RATE)
    rendered = _render_music_buffer(seed, MUSIC_PHRASE_DUR + MUSIC_TAIL)
    return _normalise_music(_fold_loop_tail(rendered, cycle_len))


def assemble_loops(phrase, loops: int = MUSIC_LOOPS, xfade: float = MUSIC_XFADE):
    """Stitch `loops` copies of the phrase with a linear crossfade at the
    seams: inside the overlap the two copies' weights sum to one, so the loop
    point is a convex blend and never clicks."""
    xf = int(xfade * MUSIC_RATE)
    n = len(phrase)
    step = n - xf
    total = step * (loops - 1) + n
    out = [0.0] * total
    for k in range(loops):
        off = k * step
        for i, v in enumerate(phrase):
            idx = off + i
            if idx >= total:
                break
            w = 1.0
            if k > 0 and i < xf:
                w *= i / xf
            if k < loops - 1 and i >= n - xf:
                w *= (n - i) / xf
            out[idx] += v * w
    return out


def render_music(seed: int = 0x5EED, loops: int = MUSIC_LOOPS,
                 end_fade: float = MUSIC_END_FADE):
    """The full soundtrack file: whole seamless cycles back to back. Only
    the two outer edges of the file are faded — the joins between cycles (and
    the wrapped tails) stay exact, so the phrase repeats without smearing."""
    cycle = render_music_cycle(seed)
    out = cycle * loops
    intro = min(int(MUSIC_START_FADE * MUSIC_RATE), len(out) // 2)
    if intro > 0:
        for i in range(intro):
            out[i] *= i / intro
    fade = min(int(end_fade * MUSIC_RATE), len(out) // 2)
    if fade > 0:
        for i in range(fade):
            out[len(out) - fade + i] *= (fade - i) / fade
    return out


# --------------------------------------------------------------------- player -
def find_player():
    """First usable player on PATH as (name, argv prefix), else (None, None)."""
    for name, argv in PLAYERS:
        exe = shutil.which(argv[0])
        if exe:
            return name, [exe] + argv[1:]
    return None, None


def _settings_path(state_dir: str | None = None) -> str:
    return os.path.join(state_dir or _default_state_dir(), "settings.json")


def _load_settings(state_dir: str | None = None) -> dict:
    try:
        with open(_settings_path(state_dir), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_setting(state_dir: str | None, key: str, value) -> None:
    """Merge one key into settings.json so sound and music never clobber
    each other's preference."""
    settings = _load_settings(state_dir)
    settings[key] = value
    try:
        os.makedirs(state_dir or _default_state_dir(), exist_ok=True)
        with open(_settings_path(state_dir), "w", encoding="utf-8") as fh:
            json.dump(settings, fh)
    except OSError as exc:
        log.debug("could not persist %s preference: %s", key, exc)


def _save_settings(state_dir: str | None, updates: dict) -> None:
    """Merge several keys in one write (used for mode + legacy mirrors)."""
    settings = _load_settings(state_dir)
    settings.update(updates)
    try:
        os.makedirs(state_dir or _default_state_dir(), exist_ok=True)
        with open(_settings_path(state_dir), "w", encoding="utf-8") as fh:
            json.dump(settings, fh)
    except OSError as exc:
        log.debug("could not persist %s: %s", ", ".join(updates), exc)


def _legacy_music_enabled(value) -> bool:
    """Interpret the old boolean-ish "music" value; missing means on."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() not in ("", "0", "false", "off", "no")
    return True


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
                _write_wav_atomic(path, render_cue(kind))
                log.debug("rendered sound cue %s", kind)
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
        _save_setting(self.state_dir, "sound", self.enabled)

    @classmethod
    def stored_preference(cls, state_dir: str | None = None) -> bool:
        return bool(_load_settings(state_dir).get("sound", True))


class Music:
    """The soundtrack: Ivory Avenue, shuffled jazz/classical, or silence.

    The synthesised tune is still rendered once and cached; the recordings are
    scanned from the shared web/assets/music tree and played by GStreamer (or
    gst-play-1.0/ffplay when the GStreamer bindings are unavailable). One
    worker owns playback and a shuffled library is advanced at every EOS;
    the blocking play loop never runs on the UI thread.
    """

    SYNTH_BYLINE = "Synthesised in the app"

    def __init__(self, sound: Sound, enabled: bool | None = None,
                 state_dir: str | None = None, *, mode: str | None = None,
                 volume: int | None = None, library=None,
                 player_factory=None, rng=None, on_change=None):
        self.sound = sound
        self.state_dir = state_dir or sound.state_dir
        self.path = os.path.join(self.state_dir, "sounds", MUSIC_FILE)
        self._migrate_settings(self.state_dir)

        if mode is None:
            if enabled is None:
                mode = self.stored_mode(self.state_dir)
            else:
                mode = (music_lib.MUSIC_MODE_IVORY if enabled
                        else music_lib.MUSIC_MODE_OFF)
        self.mode = music_lib.normalise_mode(mode)
        self.last_mode = (self.mode if self.mode != music_lib.MUSIC_MODE_OFF
                          else music_lib.MUSIC_MODE_IVORY)
        if volume is None:
            volume = self.stored_volume(self.state_dir)
        self.volume = music_lib.clamp_volume(volume)
        self._library = (library if library is not None
                         else music_lib.scan_library())
        self._player_factory = player_factory or music_lib.create_backend
        self._rng = rng or random.Random()
        self._playlists: dict[str, music_lib.Playlist] = {}
        self._current: music_lib.Track | None = None
        self.playing = False
        self.on_change = on_change

        self._lock = threading.RLock()
        self._session = 0
        self._thread: threading.Thread | None = None
        self._stop_event: threading.Event | None = None
        self._track_abort: threading.Event | None = None
        self._backend: music_lib.MusicBackend | None = None
        self._set_current_locked()

    # -- preferences --------------------------------------------------------
    @classmethod
    def _migrate_settings(cls, state_dir: str | None = None) -> None:
        """Turn a legacy boolean "music" into the new mode setting."""
        settings = _load_settings(state_dir)
        if settings.get(MUSIC_CHOICE_SETTING) in music_lib.MUSIC_MODE_KEYS:
            return
        if MUSIC_LEGACY_SETTING not in settings:
            return
        choice = (music_lib.MUSIC_MODE_IVORY
                  if _legacy_music_enabled(settings[MUSIC_LEGACY_SETTING])
                  else music_lib.MUSIC_MODE_OFF)
        _save_settings(state_dir, {
            MUSIC_CHOICE_SETTING: choice,
            MUSIC_LEGACY_SETTING: choice != music_lib.MUSIC_MODE_OFF,
        })

    @classmethod
    def stored_mode(cls, state_dir: str | None = None) -> str:
        settings = _load_settings(state_dir)
        choice = settings.get(MUSIC_CHOICE_SETTING)
        if choice in music_lib.MUSIC_MODE_KEYS:
            return choice
        if MUSIC_LEGACY_SETTING in settings:
            return (music_lib.MUSIC_MODE_IVORY
                    if _legacy_music_enabled(settings[MUSIC_LEGACY_SETTING])
                    else music_lib.MUSIC_MODE_OFF)
        return music_lib.MUSIC_DEFAULT_MODE

    @classmethod
    def stored_volume(cls, state_dir: str | None = None) -> int:
        return music_lib.clamp_volume(
            _load_settings(state_dir).get(MUSIC_VOLUME_SETTING,
                                          music_lib.MUSIC_DEFAULT_VOLUME))

    @classmethod
    def stored_preference(cls, state_dir: str | None = None) -> bool:
        """Bool view kept for callers that only ask whether music is on."""
        return cls.stored_mode(state_dir) != music_lib.MUSIC_MODE_OFF

    @classmethod
    def credits_path(cls):
        return music_lib.credits_path()

    @property
    def enabled(self) -> bool:
        return self.mode != music_lib.MUSIC_MODE_OFF

    def set_volume(self, percent: int) -> int:
        self.volume = music_lib.clamp_volume(percent)
        _save_settings(self.state_dir, {MUSIC_VOLUME_SETTING: self.volume})
        with self._lock:
            backend = self._backend
        if backend is not None:
            try:
                backend.set_volume(self.volume)
            except Exception as exc:
                log.debug("could not change music volume: %s", exc)
        self._notify()
        return self.volume

    def _persist_mode(self) -> None:
        _save_settings(self.state_dir, {
            MUSIC_CHOICE_SETTING: self.mode,
            MUSIC_LEGACY_SETTING: self.mode != music_lib.MUSIC_MODE_OFF,
        })

    # -- library and now playing --------------------------------------------
    def _set_current_locked(self) -> None:
        if self.mode in music_lib.MUSIC_GENRES:
            playlist = self._playlist(self.mode)
            self._current = playlist.current() if playlist else None
        else:
            self._current = None

    def _playlist(self, genre: str) -> music_lib.Playlist | None:
        playlist = self._playlists.get(genre)
        if playlist is not None:
            return playlist
        tracks = tuple(self._library.get(genre, ()))
        if not tracks:
            return None
        playlist = music_lib.Playlist(tracks, rng=self._rng)
        self._playlists[genre] = playlist
        return playlist

    @property
    def current_track(self):
        return self._current

    def now_playing(self) -> tuple[str, str]:
        if self.mode == music_lib.MUSIC_MODE_OFF:
            return "Music off", ""
        if self.mode == music_lib.MUSIC_MODE_IVORY:
            return MUSIC_TITLE, self.SYNTH_BYLINE
        track = self._current
        if track is None:
            label = music_lib.MUSIC_MODE_LABELS.get(self.mode, "Music")
            return f"No {label.lower()} tracks found", ""
        return track.title, track.byline

    def has_next(self) -> bool:
        with self._lock:
            if self.mode not in music_lib.MUSIC_GENRES:
                return False
            playlist = self._playlist(self.mode)
            return bool(playlist and playlist.order)

    def _notify(self) -> None:
        callback = self.on_change
        if callback is None:
            return
        try:
            callback()
        except Exception as exc:
            log.debug("music change callback failed: %s", exc)

    # -- mode / playback -----------------------------------------------------
    def set_mode(self, mode: str) -> str:
        target = music_lib.normalise_mode(mode)
        if target == self.mode:
            if target != music_lib.MUSIC_MODE_OFF:
                self.start()
            return self.mode
        with self._lock:
            previous = self.mode
        self._stop_worker()
        with self._lock:
            if previous != music_lib.MUSIC_MODE_OFF:
                self.last_mode = previous
            self.mode = target
            self._set_current_locked()
        self._persist_mode()
        if (target in music_lib.MUSIC_GENRES
                and not self._library.get(target)):
            log.info("no %s recordings found in the shared music library", target)
        self._notify()
        if target != music_lib.MUSIC_MODE_OFF:
            self.start()
        return self.mode

    def set_enabled(self, on: bool) -> bool:
        if on:
            if self.mode == music_lib.MUSIC_MODE_OFF:
                return self.set_mode(self.last_mode) != music_lib.MUSIC_MODE_OFF
            self.start()
            return True
        if self.mode != music_lib.MUSIC_MODE_OFF:
            self.last_mode = self.mode
        self.set_mode(music_lib.MUSIC_MODE_OFF)
        return False

    def toggle(self) -> bool:
        return self.set_enabled(not self.enabled)

    def start(self) -> bool:
        """Start the selected source in the background."""
        if self.mode == music_lib.MUSIC_MODE_OFF:
            return False
        with self._lock:
            if (self.mode in music_lib.MUSIC_GENRES
                    and self._playlist(self.mode) is None):
                log.info("no %s recordings found in the shared music library",
                         self.mode)
                return False
            if self._thread is not None and self._thread.is_alive():
                return True
            self._session += 1
            session = self._session
            stop_event = threading.Event()
            self._stop_event = stop_event
            self._thread = threading.Thread(
                target=self._run, args=(session, self.mode, stop_event),
                daemon=True, name="music")
            thread = self._thread
        thread.start()
        return True

    def _stop_worker(self) -> None:
        with self._lock:
            self._session += 1
            stop_event = self._stop_event
            self._stop_event = None
            abort = self._track_abort
            self._track_abort = None
            backend = self._backend
            self._backend = None
            thread = self._thread
            self._thread = None
            self.playing = False
        if stop_event is not None:
            stop_event.set()
        if abort is not None:
            abort.set()
        if backend is not None:
            try:
                backend.stop()
            except Exception:
                pass
        if thread is not None and thread.is_alive():
            log.debug("stopping music worker session")

    def stop(self) -> None:
        self._stop_worker()
        self._notify()

    def next_track(self) -> bool:
        with self._lock:
            if self.mode not in music_lib.MUSIC_GENRES:
                return False
            playlist = self._playlist(self.mode)
            if playlist is None:
                return False
            self._current = playlist.advance()
            abort = self._track_abort
            if abort is not None:
                abort.set()
            alive = self._thread is not None and self._thread.is_alive()
        self._notify()
        if not alive:
            self.start()
        return self._current is not None

    # -- worker --------------------------------------------------------------
    def _run(self, session: int, mode: str,
             stop_event: threading.Event) -> None:
        try:
            backend = self._player_factory(self.volume)
        except Exception as exc:
            log.debug("could not create music backend: %s", exc)
            backend = None
        if backend is None:
            log.info("no music playback backend available; "
                     "the music stays silent")
            self._notify()
            return
        with self._lock:
            if self._session != session:
                try:
                    backend.close()
                except Exception:
                    pass
                return
            self._backend = backend
            self.playing = True
        log.info("music playback via %s", getattr(backend, "name", "player"))
        try:
            if mode == music_lib.MUSIC_MODE_IVORY:
                self._run_ivory(session, stop_event, backend)
            elif mode in music_lib.MUSIC_GENRES:
                self._run_playlist(session, mode, stop_event, backend)
        finally:
            try:
                backend.close()
            except Exception:
                pass
            with self._lock:
                if self._session == session:
                    self._backend = None
                    self.playing = False
                    self._track_abort = None
            self._notify()

    def _run_ivory(self, session: int, stop_event: threading.Event,
                   backend) -> None:
        try:
            if not os.path.exists(self.path):
                log.info("rendering the soundtrack %r (first run)…", MUSIC_TITLE)
                samples = render_music()
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                _write_wav_atomic(self.path, samples, rate=MUSIC_RATE)
        except Exception as exc:                      # never break the game
            log.warning("could not render the soundtrack: %s", exc)
            return
        while not stop_event.is_set():
            with self._lock:
                if (self._session != session
                        or self.mode != music_lib.MUSIC_MODE_IVORY):
                    return
                self._track_abort = threading.Event()
                abort = self._track_abort
            status = backend.play(self.path, stop_event, abort)
            if stop_event.is_set():
                return
            if status == "error":
                log.warning("could not play the synthesised soundtrack")
                return
            with self._lock:
                if (self._session != session
                        or self.mode != music_lib.MUSIC_MODE_IVORY):
                    return

    def _run_playlist(self, session: int, mode: str,
                      stop_event: threading.Event, backend) -> None:
        while not stop_event.is_set():
            with self._lock:
                if self._session != session or self.mode != mode:
                    return
                playlist = self._playlist(mode)
                if playlist is None:
                    log.info("no %s recordings found in the shared music library",
                             mode)
                    return
                track = playlist.current()
                if track is None:
                    return
                self._current = track
                self._track_abort = threading.Event()
                abort = self._track_abort
            status = backend.play(track.path, stop_event, abort)
            advanced = False
            with self._lock:
                if self._session != session or stop_event.is_set():
                    return
                if self.mode != mode:
                    return
                still_current = playlist.current() is track
                if status == "ended":
                    if still_current:
                        self._current = playlist.advance()
                        advanced = True
                elif status == "error":
                    log.warning("could not play %s; stopping the music",
                                track.name)
                    return
            if advanced:
                self._notify()


def _default_state_dir() -> str:
    # The account's home comes from the system account database, not from the
    # process environment, so the cue player's file paths never depend on
    # environment variables.
    home = pwd.getpwuid(os.getuid()).pw_dir
    return os.path.join(home, ".local", "state", APP_DIR_NAME)
