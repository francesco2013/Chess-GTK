"""Tests for the generated desktop sound cues and jazz soundtrack.

The synthesis is checked numerically — the sandbox has no audio device, so
"does it sound good" is a human judgement, but "is it a valid, non-clipping,
distinct, deterministic waveform" is not.
"""
import os
import shutil
import sys
import tempfile
import time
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

    # ---- soundtrack synthesis ----------------------------------------------
    phrase = snd.render_music_phrase(duration=4.0)
    check("music phrase renders the requested duration",
          len(phrase) == int(4.0 * snd.MUSIC_RATE), str(len(phrase)))
    peak = max(abs(v) for v in phrase)
    check("music phrase is audible but not clipped",
          0.02 < peak <= 0.981, f"peak {peak:.3f}")
    mean = sum(phrase) / len(phrase)
    check("music phrase has no DC offset", abs(mean) < 0.02, f"mean {mean:+.4f}")
    check("music synthesis is deterministic",
          list(snd.render_music_phrase(duration=4.0)) == list(phrase))

    # ---- the soundtrack is a real, looping swing tune ----------------------
    check("soundtrack is Ivory Avenue",
          snd.MUSIC_TITLE == "Ivory Avenue", snd.MUSIC_TITLE)
    check("soundtrack is a 32-bar tune at 120 bpm",
          snd.MUSIC_BPM == 120 and snd.MUSIC_BARS == 32
          and abs(snd.MUSIC_PHRASE_DUR - 64.0) < 1e-9,
          f"{snd.MUSIC_BARS} bars, {snd.MUSIC_PHRASE_DUR:.1f}s")
    check("melody and comping cover every bar",
          len(snd.MUSIC_PROGRESSION) == 32 and len(snd.MUSIC_MELODY) == 32
          and len(snd.MUSIC_COMP_BARS) == 32)
    check("every chord in the form has a voicing",
          all(name in snd.MUSIC_CHORDS
              for bar in snd.MUSIC_PROGRESSION for name in bar))
    check("eighth notes are swung onto a triplet grid",
          abs(snd._swing(0.5) - 2.0 / 3.0) < 1e-9
          and snd._swing(1.0) == 1.0 and snd._swing(2.0) == 2.0)
    check("melody and comping stay inside their bars",
          all(position + length <= 4.0
              for bar in snd.MUSIC_MELODY for position, length, _ in bar)
          and all(position + length <= 4.0
                  for pattern in snd.MUSIC_COMP for position, length in pattern))
    check("every bar has four quarter-note bass notes",
          all(len(snd._bass_line(bar)) == 4 for bar in range(snd.MUSIC_BARS)))
    check("walking bass leads into every next root by a semitone",
          all(abs(snd._bass_line(bar)[-1][1]
                  - snd.MUSIC_CHORDS[
                      snd.MUSIC_PROGRESSION[(bar + 1) % snd.MUSIC_BARS][0]
                  ]["root"]) == 1
              for bar in range(snd.MUSIC_BARS)))
    check("rendered soundtrack headroom stays under clipping",
          abs(peak - snd.MUSIC_PEAK) < 0.01, f"peak {peak:.3f}")

    short = [0.5, 0.4, 0.3, 0.2, 0.1]
    xf = 2                                   # two samples of crossfade
    stitched = snd.assemble_loops(short, loops=3, xfade=xf / snd.MUSIC_RATE)
    expected_len = 3 * len(short) - 2 * xf
    check("loop assembly splices copies with a crossfade",
          len(stitched) == expected_len, f"{len(stitched)} vs {expected_len}")
    check("loop assembly never clips", max(abs(v) for v in stitched) <= 1.0 + 1e-9)

    wrapped = snd._fold_loop_tail(
        [0.0, 0.25, 0.5, 0.75, 0.125, 0.125], 4)
    check("ringing tails wrap onto the top of the next loop",
          wrapped == [0.125, 0.375, 0.5, 0.75], str(wrapped))

    real_cycle = snd.render_music_cycle
    snd.render_music_cycle = lambda *a, **k: [0.25] * 1000
    try:
        assembled = snd.render_music(loops=2, end_fade=0.01)
        check("soundtrack file repeats whole cycles",
              len(assembled) == 2000, str(len(assembled)))
        check("file edges fade but the internal loop join stays exact",
              assembled[0] == 0.0 and assembled[500] == 0.25
              and assembled[999] == 0.25 and assembled[1000] == 0.25
              and assembled[-1] < 0.01, f"{assembled[-1]:.4f}")
    finally:
        snd.render_music_cycle = real_cycle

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

    # ---- soundtrack player plumbing ----------------------------------------
    check("music defaults to on", snd.Music.stored_preference(tmp) is True)
    m = snd.Music(s, enabled=True)               # shares the sound state dir
    old_ambient = os.path.join(tmp, "sounds", "music.wav")
    os.makedirs(os.path.dirname(old_ambient), exist_ok=True)
    with open(old_ambient, "wb") as fh:
        fh.write(b"old ambient cache")
    check("new soundtrack uses a cache-busting filename",
          os.path.basename(m.path) == snd.MUSIC_FILE
          and snd.MUSIC_FILE != "music.wav", m.path)
    real_render, real_write = snd.render_music, snd.write_wav
    wrote = []
    snd.render_music = lambda *a, **k: [0.1] * 1000
    def fake_write(path, samples, rate=None):
        wrote.append((path, len(samples)))
        with open(path, "wb") as fh:             # enough for the atomic rename
            fh.write(b"RIFF")
    snd.write_wav = fake_write
    try:
        m.start()
        deadline = time.time() + 10
        while (not wrote or not os.path.exists(m.path)) and time.time() < deadline:
            time.sleep(0.02)
        check("soundtrack is rendered in the background", bool(wrote))
        check("soundtrack is handed to the writer once",
              len(wrote) == 1 and wrote[0][1] == 1000, str(wrote))
        check("rendered soundtrack appears at the versioned path",
              os.path.exists(m.path), m.path)
        check("old ambient cache is left untouched, not replayed",
              open(old_ambient, "rb").read() == b"old ambient cache")
        m.stop()
        m.stop()                                   # idempotent
        time.sleep(0.05)
    finally:
        snd.render_music, snd.write_wav = real_render, real_write
    check("disabling music returns False", m.set_enabled(False) is False)
    settings = __import__("json").load(open(s._prefs_path()))
    check("music preference merges with the sound one",
          settings.get("music") is False and "sound" in settings, str(settings))
    check("music preference is readable back",
          snd.Music.stored_preference(tmp) is False)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\nFAILURES:", len(fails))
sys.exit(1 if fails else 0)
