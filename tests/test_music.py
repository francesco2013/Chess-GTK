"""Tests for the recorded-music library, shuffle, settings and Music engine."""
import json
import os
import random
import shutil
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chess_app import music_library as lib  # noqa: E402
from chess_app import sound as snd  # noqa: E402

fails = []


def check(name, cond, detail=""):
    print(("OK   " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))
    if not cond:
        fails.append(name)


def wait_until(cond, timeout=3.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if cond():
            return True
        time.sleep(0.01)
    return bool(cond())


class FakeBackend:
    name = "fake"
    live_volume = True

    def __init__(self, volume):
        self.volume = volume
        self.play_calls = []
        self.finished = threading.Event()
        self.stop_called = False

    def play(self, path, stop_event, abort_event=None):
        self.play_calls.append(path)
        while True:
            if stop_event.is_set() or (abort_event is not None and abort_event.is_set()):
                return "stopped"
            if self.finished.is_set():
                self.finished.clear()
                return "ended"
            time.sleep(0.01)

    def stop(self):
        self.stop_called = True

    def set_volume(self, percent):
        self.volume = percent

    def close(self):
        pass


def write_settings(path: Path, data) -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / "settings.json").write_text(json.dumps(data), encoding="utf-8")


tmp = Path(tempfile.mkdtemp(prefix="chess-music-test-"))
try:
    # ---- the shared library is scanned, sorted and filtered ----------------
    expected = {
        "jazz/maple-leaf-rag.ogg", "jazz/stardust.ogg",
        "jazz/sweet-georgia-brown.ogg", "jazz/tiger-rag.ogg",
        "jazz/when-the-saints-go-marching-in.ogg",
        "classical/beethoven-symphony-5-allegro-con-brio.ogg",
        "classical/eine-kleine-nachtmusik-allegro.ogg", "classical/fur-elise.ogg",
        "classical/pachelbel-canon-in-d.ogg",
        "classical/vivaldi-spring-allegro.ogg",
    }
    shared = lib.scan_library()
    check("the shared library has jazz and classical tracks",
          len(shared["jazz"]) >= 5 and len(shared["classical"]) >= 5,
          f"{len(shared['jazz'])} jazz, {len(shared['classical'])} classical")
    check("every supplied recording is found",
          expected <= {track.key for group in shared.values() for track in group})
    for genre, tracks in shared.items():
        check(f"{genre} tracks are sorted by filename",
              [track.name for track in tracks]
              == sorted(track.name for track in tracks))
        check(f"{genre} lists only audio files",
              all(track.name.lower().endswith(lib.AUDIO_EXTENSIONS)
                  for track in tracks))
        check(f"{genre} metadata comes from CREDITS.txt",
              all(track.title for track in tracks))
    tiger = next(track for track in shared["jazz"]
                 if track.name == "tiger-rag.ogg")
    check("a known recording has a composer and performer",
          bool(tiger.composer and tiger.performer))

    root = tmp / "library"
    (root / "jazz").mkdir(parents=True)
    (root / "classical").mkdir()
    (root / "jazz" / "sub").mkdir()
    for name in ("a.OGG", "b.ogg", "notes.txt", "sub"):
        if name != "sub":
            (root / "jazz" / name).write_bytes(b"")
    for name in ("c.flac", "d.mp3", "e.oga", "f.wav"):
        (root / "classical" / name).write_bytes(b"")
    (root / "CREDITS.txt").write_text(
        "Files\n=====\n\n"
        "File: jazz/a.OGG\nTitle: Alpha\nComposer: Composer A\n"
        "Performer: Performer A\n\n"
        "File: jazz/b.ogg\nTitle: Beta\n\n"
        "File: classical/c.flac\nTitle: Gamma\nComposer: Composer C\n"
        "Performer: Performer C\n",
        encoding="utf-8")
    scanned = lib.scan_library(root)
    check("the jazz folder lists only audio files in sorted order",
          [track.name for track in scanned["jazz"]] == ["a.OGG", "b.ogg"],
          str([track.name for track in scanned["jazz"]]))
    check("the classical folder accepts ogg, oga, mp3 and flac",
          [track.name for track in scanned["classical"]]
          == ["c.flac", "d.mp3", "e.oga"],
          str([track.name for track in scanned["classical"]]))
    check("credits fill in title, composer and performer",
          scanned["jazz"][0].title == "Alpha"
          and scanned["jazz"][0].composer == "Composer A"
          and scanned["jazz"][0].performer == "Performer A"
          and scanned["jazz"][0].byline == "Composer A · Performer A")
    (root / "jazz" / "z.ogg").write_bytes(b"")
    check("adding a file later needs no code change",
          [track.name for track in lib.scan_library(root)["jazz"]]
          == ["a.OGG", "b.ogg", "z.ogg"])
    check("a missing library folder is just empty",
          lib.scan_library(tmp / "not-there")
          == {genre: () for genre in lib.MUSIC_GENRES})
    check("missing credits are ignored",
          lib.parse_credits(tmp / "no-credits.txt") == {})
    payload = lib.library_payload(root)
    check("the browser manifest uses relative media URLs",
          payload["jazz"][0]["url"] == "assets/music/jazz/a.OGG"
          and not payload["jazz"][0]["url"].startswith("/")
          and payload["credits_url"] == "assets/music/CREDITS.txt")

    # ---- shuffle without immediate repeats ---------------------------------
    playlist_tracks = [
        types.SimpleNamespace(key=f"jazz/{i}.ogg", name=f"{i}.ogg")
        for i in range(5)
    ]
    playlist = lib.Playlist(playlist_tracks, rng=random.Random(7))
    sequence = [playlist.current().key]
    for _ in range(249):
        sequence.append(playlist.advance().key)
    check("shuffle never repeats the previous track immediately",
          all(a != b for a, b in zip(sequence, sequence[1:])))
    check("each shuffle pass is a permutation of the genre",
          all(len(set(sequence[i:i + 5])) == 5 for i in range(0, 250, 5)))
    single = lib.Playlist([playlist_tracks[0]], rng=random.Random(1))
    check("a one-track genre repeats safely",
          single.advance().key == playlist_tracks[0].key)

    # ---- settings migration and persistence --------------------------------
    legacy_off = tmp / "legacy-off"
    write_settings(legacy_off, {"music": False, "sound": True})
    check("legacy music=false reads as Off",
          snd.Music.stored_mode(str(legacy_off)) == "off"
          and snd.Music.stored_preference(str(legacy_off)) is False)
    legacy_sound = types.SimpleNamespace(state_dir=str(legacy_off))
    migrated = snd.Music(legacy_sound, library={}, player_factory=lambda v: None)
    migrated_settings = json.loads((legacy_off / "settings.json").read_text())
    check("opening Music migrates the old key",
          migrated_settings.get("music_choice") == "off"
          and migrated_settings.get("music") is False
          and migrated.mode == "off" and migrated.volume == 100,
          str(migrated_settings))

    legacy_on = tmp / "legacy-on"
    write_settings(legacy_on, {"music": True})
    check("legacy music=true reads as Ivory Avenue",
          snd.Music.stored_mode(str(legacy_on)) == "ivory")
    migrated2 = snd.Music(types.SimpleNamespace(state_dir=str(legacy_on)),
                          library={})
    check("legacy on migrates to Ivory Avenue",
          migrated2.mode == "ivory"
          and json.loads((legacy_on / "settings.json").read_text())
          .get("music_choice") == "ivory")

    precedence = tmp / "precedence"
    write_settings(precedence, {"music": False, "music_choice": "jazz"})
    check("a stored new choice wins over the legacy flag",
          snd.Music.stored_mode(str(precedence)) == "jazz")
    check("a missing setting defaults to Ivory Avenue and 100%",
          snd.Music.stored_mode(str(tmp / "fresh")) == "ivory"
          and snd.Music.stored_volume(str(tmp / "fresh")) == 100)
    volume_dir = tmp / "volume"
    write_settings(volume_dir, {"music_volume": 42})
    check("music_volume is read back",
          snd.Music.stored_volume(str(volume_dir)) == 42)
    write_settings(volume_dir, {"music_volume": 250})
    check("volume is clamped to its range",
          snd.Music.stored_volume(str(volume_dir)) == 100)
    write_settings(volume_dir, {"music_volume": "not-a-number"})
    check("bad volume values fall back safely",
          snd.Music.stored_volume(str(volume_dir)) == 100)

    save_dir = tmp / "save"
    write_settings(save_dir, {"sound": False})
    saver = snd.Music(types.SimpleNamespace(state_dir=str(save_dir)),
                      mode="ivory", volume=60, library={},
                      player_factory=lambda v: None)
    saver.set_volume(37)
    saver.set_mode("off")
    saved = json.loads((save_dir / "settings.json").read_text())
    check("choice and volume persist without clobbering the cue setting",
          saved.get("music_choice") == "off" and saved.get("music") is False
          and saved.get("music_volume") == 37 and saved.get("sound") is False,
          str(saved))

    # ---- backend selection and argv-only fallbacks -------------------------
    real_load, real_which = lib._load_gst, lib.shutil.which
    try:
        lib._load_gst = lambda: None
        lib.shutil.which = lambda name: None
        check("no backend means silence, not a crash",
              lib.create_backend(70) is None)
        lib.shutil.which = lambda name: (
            "/fake/gst-play-1.0" if name == "gst-play-1.0" else
            ("/fake/ffplay" if name == "ffplay" else None))
        gst_play = lib.create_backend(70)
        args = gst_play._argv("/tmp/track.ogg")
        check("gst-play-1.0 is a fallback",
              gst_play.name == "gst-play-1.0" and isinstance(args, list)
              and args[0] == "/fake/gst-play-1.0"
              and "--volume" in args and args[-1] == "/tmp/track.ogg")
        lib.shutil.which = lambda name: "/fake/ffplay" if name == "ffplay" else None
        ffplay = lib.create_backend(70)
        args = ffplay._argv("/tmp/track.ogg")
        check("ffplay is the last fallback",
              ffplay.name == "ffplay" and isinstance(args, list)
              and "-nodisp" in args and "-volume" in args
              and args[-1] == "/tmp/track.ogg")
    finally:
        lib._load_gst, lib.shutil.which = real_load, real_which

    # ---- Music engine: auto-advance, Next, volume --------------------------
    engine_dir = tmp / "engine"
    engine_sound = types.SimpleNamespace(state_dir=str(engine_dir))
    library = lib.scan_library()
    backends = []
    notices = []

    def factory(volume):
        backend = FakeBackend(volume)
        backends.append(backend)
        return backend

    engine = snd.Music(
        engine_sound, mode="jazz", volume=70, library=library,
        player_factory=factory, rng=random.Random(5),
        on_change=lambda: notices.append(True))
    thread = None
    try:
        check("the engine starts its worker", engine.start() is True)
        check("the first track reaches the backend",
              wait_until(lambda: bool(backends) and bool(backends[-1].play_calls)))
        first = engine.current_track.key
        backend = backends[-1]
        backend.finished.set()
        check("end of a track advances to the next one",
              wait_until(lambda: engine.current_track.key != first
                         and len(backend.play_calls) >= 2),
              engine.current_track.key)
        second = engine.current_track.key
        engine.next_track()
        third = engine.current_track.key
        check("Next skips to another track",
              third != second
              and wait_until(lambda: len(backend.play_calls) >= 3),
              f"{second} -> {third}")
        engine.set_volume(25)
        check("volume reaches the live backend",
              wait_until(lambda: backend.volume == 25), str(backend.volume))
        check("music volume is remembered",
              snd.Music.stored_volume(str(engine_dir)) == 25)
        check("track changes notify the UI", len(notices) >= 2)
        thread = engine._thread
        engine.set_mode("off")
        check("Off stops the worker and persists the choice",
              snd.Music.stored_mode(str(engine_dir)) == "off"
              and engine.mode == "off"
              and wait_until(lambda: thread is not None and not thread.is_alive()))
    finally:
        engine.stop()
        if thread is not None:
            thread.join(timeout=2.0)

    silent_backends = []
    silent = snd.Music(
        types.SimpleNamespace(state_dir=str(tmp / "silent")),
        mode="jazz", volume=50, library=library,
        player_factory=lambda volume: None, rng=random.Random(3))
    thread = None
    try:
        silent.start()
        thread = silent._thread
        check("a missing player leaves the game running",
              wait_until(lambda: thread is not None and not thread.is_alive())
              and silent.playing is False)
    finally:
        silent.stop()
        if thread is not None:
            thread.join(timeout=2.0)

    empty = snd.Music(
        types.SimpleNamespace(state_dir=str(tmp / "empty")),
        mode="classical", volume=50,
        library={"jazz": (), "classical": ()},
        player_factory=factory)
    check("a missing genre folder starts no worker", empty.start() is False)
    check("no tracks produce a clear now-playing fallback",
          empty.now_playing()[0] == "No classical tracks found",
          str(empty.now_playing()))

    # ---- Ivory Avenue still renders and loops with the chosen backend -------
    ivory_dir = tmp / "ivory"
    wrote = []
    real_render, real_write = snd.render_music, snd._write_wav_atomic

    def fake_write(path, samples, rate=None):
        wrote.append((path, len(samples)))
        Path(path).write_bytes(b"RIFF")

    snd.render_music = lambda *a, **k: [0.0] * 128
    snd._write_wav_atomic = fake_write
    ivory_backends = []

    def ivory_factory(volume):
        backend = FakeBackend(volume)
        ivory_backends.append(backend)
        return backend

    ivory = snd.Music(
        types.SimpleNamespace(state_dir=str(ivory_dir)),
        mode="ivory", volume=80, library={},
        player_factory=ivory_factory)
    thread = None
    try:
        ivory.start()
        thread = ivory._thread
        check("Ivory Avenue renders once in the background",
              wait_until(lambda: bool(wrote) and os.path.exists(ivory.path)))
        check("rendered soundtrack uses its versioned cache name",
              os.path.basename(ivory.path) == snd.MUSIC_FILE
              and wrote and wrote[0][1] == 128, str(wrote))
        check("the rendered tune is handed to the backend",
              wait_until(lambda: bool(ivory_backends)
                         and bool(ivory_backends[-1].play_calls)))
    finally:
        ivory.stop()
        if thread is not None:
            thread.join(timeout=2.0)
        snd.render_music, snd._write_wav_atomic = real_render, real_write
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\nFAILURES:", len(fails))
sys.exit(1 if fails else 0)
