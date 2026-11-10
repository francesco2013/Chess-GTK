"""Tests for the generated desktop sound cues.

The synthesis is checked numerically — the sandbox has no audio device, so
"does it sound good" is a human judgement, but "is it a valid, non-clipping,
distinct, deterministic waveform" is not.
"""
import os
import shutil
import sys
import tempfile
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chess_app import sound as snd  # noqa: E402

fails = []


def check(name, cond, detail=""):
    print(("OK   " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))
    if not cond:
        fails.append(name)


def zero_crossing_rate(samples):
    crossings = 0
    prev = samples[0]
    for v in samples[1:]:
        if (v >= 0) != (prev >= 0):
            crossings += 1
        prev = v
    return crossings / max(1, len(samples))


def read_wav(path):
    with wave.open(path, "rb") as fh:
        frames = fh.readframes(fh.getnframes())
        params = (fh.getnchannels(), fh.getsampwidth(), fh.getframerate(),
                  fh.getnframes())
    from array import array
    data = array("h")
    data.frombytes(frames)
    return params, [v / 32768.0 for v in data]


tmp = tempfile.mkdtemp(prefix="chess-sound-test-")
try:
    s = snd.Sound(enabled=True, state_dir=tmp)
    s._player_argv = ["/bin/true"]          # pretend a player exists

    # ---- every cue renders to a valid mono 44.1 kHz 16-bit WAV --------------
    for kind in snd.CUES:
        path = s._ensure_cue(kind)
        params, samples = read_wav(path)
        channels, width, rate, frames = params
        expected = snd.DURATIONS[kind]
        ok = (channels == 1 and width == 2 and rate == 44100)
        check(f"{kind}: valid mono 16-bit WAV", ok, str(params))
        check(f"{kind}: length matches its cue",
              abs(frames / rate - expected) < 0.02, f"{frames / rate:.3f}s vs {expected:.2f}s")
        peak = max(abs(v) for v in samples)
        check(f"{kind}: audible but not clipped",
              0.05 < peak <= 0.981, f"peak {peak:.3f}")
        check(f"{kind}: no DC offset", abs(sum(samples) / len(samples)) < 0.02,
              f"mean {sum(samples) / len(samples):+.4f}")

    # ---- cues are distinguishable -----------------------------------------
    _, move = read_wav(s._ensure_cue("move"))
    _, capture = read_wav(s._ensure_cue("capture"))
    check("capture is darker than a normal move",
          zero_crossing_rate(capture) < zero_crossing_rate(move),
          f"{zero_crossing_rate(capture):.4f} < {zero_crossing_rate(move):.4f}")

    _, sel = read_wav(s._ensure_cue("select"))
    peak_move = max(abs(v) for v in move)
    peak_sel = max(abs(v) for v in sel)
    check("picking a piece up is quieter than moving it", peak_sel < peak_move,
          f"{peak_sel:.3f} < {peak_move:.3f}")

    # ---- deterministic: same bytes on every run ---------------------------
    again = snd.render_cue("move")
    original = snd.render_cue("move")
    check("synthesis is deterministic", list(again) == list(original))

    # ---- playback plumbing ------------------------------------------------
    check("play reports success when a player exists", s.play("move") is True)
    check("unknown cue is ignored", s.play("nope") is False)

    s.set_enabled(False)
    check("muted play returns False", s.play("move") is False)
    check("preference is persisted",
          __import__("json").load(open(s._prefs_path()))["sound"] is False)
    check("preference is readable back",
          snd.Sound.stored_preference(tmp) is False)
    s.set_enabled(True)
    check("unmute toggles back", s.enabled is True)

    # ---- no player installed: silent, not broken --------------------------
    real_which = snd.shutil.which
    snd.shutil.which = lambda name: None
    try:
        quiet = snd.Sound(enabled=True, state_dir=os.path.join(tmp, "noplayer"))
        check("missing player is detected", quiet.player is None)
        check("play is a no-op without a player", quiet.play("move") is False)
        check("still renders cues without a player",
              os.path.exists(quiet._ensure_cue("move")))
    finally:
        snd.shutil.which = real_which

    # ---- a broken state dir must not raise --------------------------------
    ro = snd.Sound(enabled=True, state_dir="/proc/definitely/not/writable")
    ro._player_argv = ["/bin/true"]
    try:
        result = ro.play("move")
        check("unwritable state dir degrades to silence", result is False)
    except Exception as exc:                        # pragma: no cover
        check("unwritable state dir degrades to silence", False, repr(exc))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\nFAILURES:", len(fails))
sys.exit(1 if fails else 0)
