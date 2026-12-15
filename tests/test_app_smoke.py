"""Smoke-test the GTK layer's *logic* with a stubbed `gi` module.

Real GTK4 isn't installable in this sandbox, but ChessWindow's input handling,
hit-testing and move plumbing are plain Python.  We stub Gtk/Gdk/Gio/GLib so the
module imports and we can drive clicks exactly as the GUI would.

The stubs are installed with ``unittest.mock.patch.dict(sys.modules, ...)``
rather than by assigning into ``sys.modules`` directly: the swap is then
explicit, reversible (``_STUB_PATCH.stop()``) and leaves no module behind.
"""
import os
import sys
import tempfile
import types
import unittest.mock as mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class _Mock:
    """Permissive stand-in: any attribute is callable and returns another mock."""

    def __init__(self, *args, **kwargs):
        pass

    def __getattr__(self, name):
        return _Mock()

    def __call__(self, *args, **kwargs):
        return _Mock()


class _AppWindow(_Mock):
    pass


def _stub_modules():
    """Build the stub modules; callers install them via mock.patch.dict."""
    gi = types.ModuleType("gi")
    gi.require_version = lambda *a, **k: None
    repo = types.ModuleType("gi.repository")

    gtk = types.ModuleType("gi.repository.Gtk")
    gtk.ApplicationWindow = _AppWindow
    gtk.Application = _Mock
    gtk.DrawingArea = _Mock
    gtk.GestureClick = _Mock
    gtk.EventControllerMotion = _Mock
    gtk.EventControllerKey = _Mock
    gtk.CssProvider = _Mock
    gtk.StyleContext = _Mock
    gtk.STYLE_PROVIDER_PRIORITY_APPLICATION = 600

    gdk = types.ModuleType("gi.repository.Gdk")
    gdk.Display = _Mock
    gdk.keyval_name = lambda kv: {110: "n", 117: "u", 102: "f", 65307: "Escape"}.get(kv, "")

    gio = types.ModuleType("gi.repository.Gio")
    gio.ApplicationFlags = types.SimpleNamespace(FLAGS_NONE=0)

    glib = types.ModuleType("gi.repository.GLib")
    _jobs = []
    glib.timeout_add = lambda ms, fn: (glib._pending.append(fn), 1)[1]
    glib.source_remove = lambda tid: None
    glib.idle_add = lambda fn, *a: (glib._idle.append((fn, a)), True)[1]
    glib._pending = []
    glib._idle = []

    pango = types.ModuleType("gi.repository.Pango")
    pango.SCALE = 1024
    pango.Weight = types.SimpleNamespace(BOLD=700, NORMAL=400)
    pango.Style = types.SimpleNamespace(ITALIC=2, NORMAL=0)
    pangocairo = types.ModuleType("gi.repository.PangoCairo")

    # pycairo is only needed for the real paint path; stub it for the logic test
    cairo = types.ModuleType("cairo")
    cairo.LinearGradient = _Mock
    cairo.RadialGradient = _Mock
    cairo.LINE_JOIN_ROUND = 1
    cairo.LINE_CAP_ROUND = 1

    repo.Gtk, repo.Gdk, repo.Gio, repo.GLib = gtk, gdk, gio, glib
    repo.Pango, repo.PangoCairo = pango, pangocairo
    gi.repository = repo
    stubs = {
        "cairo": cairo,
        "gi": gi, "gi.repository": repo, "gi.repository.Gtk": gtk,
        "gi.repository.Gdk": gdk, "gi.repository.Gio": gio,
        "gi.repository.GLib": glib, "gi.repository.Pango": pango,
        "gi.repository.PangoCairo": pangocairo,
    }
    return repo, stubs


REPO, _STUB_MODULES = _stub_modules()
_STUB_PATCH = mock.patch.dict(sys.modules, _STUB_MODULES)
_STUB_PATCH.start()

from chess_app.app import ChessWindow, build_parser        # noqa: E402
from chess_app.chesslib import sq_index                     # noqa: E402
from chess_app.ui import layout                             # noqa: E402

fails = []


def check(name, cond, detail=""):
    print(("OK   " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))
    if not cond:
        fails.append(name)


win = ChessWindow.__new__(ChessWindow)
Gtk = REPO.Gtk
Gtk.ApplicationWindow.__init__(win, application=None, title="test")
win.game = __import__("chess_app.controller", fromlist=["Game"]).Game(difficulty="casual")
win.layout = None
win._press_at = None
win._anim_start = 0.0
win._anim_timer = 0
win._think_token = 0
win._pulse_timer = 0
win._pulse_start = 0.0
win._cursor = "default"
win._cache = None
# A real Sound bound to a throwaway directory: the permissive GTK stub would
# otherwise answer `win.sound` with a fresh _Mock on every access.
from chess_app.sound import Sound                       # noqa: E402
win.sound = Sound(enabled=True, state_dir=tempfile.mkdtemp(prefix="chess-sound-smoke-"))


class _FakeMusic:
    """Records music actions; nothing is rendered or played in tests."""

    def __init__(self, sound):
        self.sound = sound
        self.enabled = True
        self.mode = "ivory"
        self.volume = 100
        self.starts = self.stops = 0
        self.nexts = 0
        self.mode_calls = []
        self.volume_calls = []
        self.on_change = None

    def start(self):
        self.starts += 1
        return True

    def stop(self):
        self.stops += 1

    def toggle(self):
        if self.mode == "off":
            self.mode = "ivory"
        else:
            self.mode = "off"
        self.enabled = self.mode != "off"
        return self.enabled

    def set_mode(self, mode):
        self.mode_calls.append(mode)
        self.mode = mode
        self.enabled = mode != "off"
        return self.mode

    def set_volume(self, value):
        self.volume = max(0, min(100, int(value)))
        self.volume_calls.append(self.volume)
        return self.volume

    def next_track(self):
        self.nexts += 1
        return self.mode in ("jazz", "classical")

    def now_playing(self):
        if self.mode == "off":
            return "Music off", ""
        if self.mode in ("jazz", "classical"):
            return "Test Track", "Composer · Performer"
        return "Ivory Avenue", "Synthesised in the app"

    def has_next(self):
        return self.mode in ("jazz", "classical")


win.music = _FakeMusic(win.sound)
win.game.view.music_on = win.music.enabled
win._press_x = 0.0
win._sync_music_state(redraw=False)
win._closing = False
win._frames = type("T", (), {"should_log": lambda self, force=False: False})()
win._draw_count = 0
win._last_size = None
win._install_css()
win.area = REPO.Gtk.DrawingArea()

# the real layout function, so hit-testing uses production geometry
win.layout = layout(1240, 860)
check("no theme switcher remains in the sidebar", "theme_chip" not in win.layout)
check("no theme option remains on the CLI",
      "--theme" not in build_parser().format_help())

# --- board clicks ---------------------------------------------------------- #
win._on_square(sq_index("e2"))
check("select via click", win.game.view.selected == sq_index("e2"),
      f"{len(win.game.view.legal)} targets")
check("all four e2 moves", sorted(m.uci() for m in win.game.view.legal)
      == ["e2e3", "e2e4"], str([m.uci() for m in win.game.view.legal]))
win._on_square(sq_index("e4"))
check("move played from click", win.game.sans == ["e4"], str(win.game.sans))
check("animation started", win.game.view.anim is not None)
check("anim timer armed", win._anim_timer == 1, str(win._anim_timer))

# --- animation tick completion promotes AI turn ---------------------------- #
win._anim_start = 0.0
win._anim_tick()                     # t >= 1 -> clears anim, calls _maybe_ai
check("anim cleared", win.game.view.anim is None)
check("check-pulse helper exists", hasattr(win, "_sync_pulse"))
check("engine thinking flagged", win.game.view.thinking is True)

# --- undo via button hit-test ---------------------------------------------- #
win.game.view.thinking = False
bx, by, bw, bh = win.layout["buttons"]["undo"]
check("undo hit-test", win._hit_button(bx + bw / 2, by + bh / 2) == "undo")
win._activate("undo")
check("undo via button", win.game.sans == [], str(win.game.sans))

# --- flip ------------------------------------------------------------------ #
win._activate("flip")
check("flip toggles orientation", win.game.view.orientation == "b")
win._activate("flip")
check("flip back", win.game.view.orientation == "w")

# --- difficulty segment hit-test ------------------------------------------- #
dx, dy, dw, dh = win.layout["diff"]
seg = dw / 4
check("diff hit casual", win._hit_button(dx + seg * 0.5, dy + dh / 2) == "diff:casual")
check("diff hit 2P", win._hit_button(dx + seg * 3.5, dy + dh / 2) == "diff:human")
win._activate("diff:human")
check("2P mode set", win.game.mode == "human")
win._activate("diff:master")
check("master difficulty set", win.game.difficulty == "master" and win.game.mode == "ai")

# --- taking over mid-search must drop the engine's move -------------------- #
# Clicking 2P while the engine is still thinking used to leave a search in
# flight; its move then landed on the board and moved a piece for the player
# who had just claimed that side.
win.game.new_game()
win._activate("diff:club")
win.game.click_square(sq_index("e2"))
win.game.click_square(sq_index("e4"))
pending = win.game.legal_from(sq_index("d7"))[0]     # a legal black reply
win.game.view.thinking = True                        # the search is running
win._activate("diff:human")
check("2P clears the thinking flag", win.game.view.thinking is False)
win._ai_done(pending, win._think_token, 0.3)          # the stale result arrives
check("engine move discarded in a two-player game", win.game.sans == ["e4"],
      str(win.game.sans))
check("the human keeps the engine's turn", win.game.state.turn == "b")

# --- new game -------------------------------------------------------------- #
win._activate("new")
check("new game resets", win.game.sans == [] and win.game.state.fullmove == 1)

# --- board hit-testing round-trip ------------------------------------------ #
cell = win.layout["sq"]
bx0, by0, _, _ = win.layout["board"]
hit = win._square_under(bx0 + cell * 0.5, by0 + cell * 0.5)
check("square_at top-left is a8", hit == sq_index("a8"), str(hit))
hit2 = win._square_under(bx0 + cell * 7.5, by0 + cell * 7.5)
check("square_at bottom-right is h1", hit2 == sq_index("h1"), str(hit2))

# --- clicks outside the board are ignored ---------------------------------- #
before = len(win.game.sans)
win._on_square(sq_index("d1"))
win._on_release(None, 1, 5, 5)        # top-left corner, outside everything
check("off-board click ignored", len(win.game.sans) == before)

# --- keyboard shortcuts ---------------------------------------------------- #
check("key f flips", win._on_key(None, 102, 0, 0) and win.game.view.orientation == "b")
check("key n resets", win._on_key(None, 110, 0, 0) is True)

# --- promotion overlay ----------------------------------------------------- #
from chess_app.chesslib import State
win.game.state = State.from_fen("8/4P3/8/8/8/8/6k1/K7 w - - 0 1")
win.game._sync()
win._on_square(sq_index("e7"))
win._on_square(sq_index("e8"))
check("promotion overlay shown", win.game.view.promotion is not None)
win.game.view.promotion["rects"] = {"Q": (10, 10, 40, 40), "R": (60, 10, 40, 40),
                                    "B": (110, 10, 40, 40), "N": (160, 10, 40, 40)}
check("promo hit-test", win._hit_button(180, 20) == "promo:N")
win._activate("promo:R")
check("rook promotion applied", win.game.sans == ["e8=R"], str(win.game.sans))
check("overlay dismissed", win.game.view.promotion is None)

# --- undo while the engine is thinking cancels cleanly --------------------- #
win.game.view.thinking = True
win.game.click_square(sq_index("d2")); win.game.click_square(sq_index("d4"))
win._activate("undo")
check("undo cancels thinking", win.game.view.thinking is False)
check("undo during think restores human turn", win.game.sans == [] and win.game.state.turn == "w")

# --- promotion modal is modal --------------------------------------------- #
win.game.view.promotion = {"sq": sq_index("e8"), "color": "w",
                           "options": ["Q", "R", "B", "N"],
                           "rects": {"Q": (10, 10, 40, 40)}}
bx, by, bw, bh = win.layout["buttons"]["new"]
check("sidebar blocked while promoting", win._hit_button(bx + 5, by + 5) is None)
check("modal still hittable", win._hit_button(20, 20) == "promo:Q")
win.game.view.promotion = None


# --- the GIL convoy: no repaints while the engine searches ----------------- #
class _Recorder:
    def __init__(self):
        self.draws = 0
        self.cursor = None

    def queue_draw(self):
        self.draws += 1

    def set_cursor_from_name(self, name):
        self.cursor = name


win.area = _Recorder()
win.game.view.thinking = True
win.game.view.hover_sq = -1
before = win.area.draws
win._on_motion(None, 500, 400)
check("hover does not repaint while thinking", win.area.draws == before,
      f"{win.area.draws - before} extra draws")

win.game.view.thinking = False
win.game.view.hover_sq = -1
win._on_motion(None, 500, 400)
check("hover repaints again afterwards", win.area.draws > before)


# ---- sound wiring ---------------------------------------------------------
# The cue that a move deserves, and that the speaker chip actually toggles.
played = []
win.sound.play = lambda kind: (played.append(kind), True)[1]

win.game.view.result = None
win.game.view.in_check = False
win.game.last_move_info = {}
check("quiet cue for a normal move", win._cue_for_last_move() == "move")
win.game.last_move_info = {"capture": True}
check("capture has its own cue", win._cue_for_last_move() == "capture")
win.game.last_move_info = {"promo": "Q"}
check("promotion has its own cue", win._cue_for_last_move() == "promote")
win.game.last_move_info = {"castle": "K"}
check("castling has its own cue", win._cue_for_last_move() == "castle")
win.game.last_move_info = {"capture": True}
win.game.view.in_check = True
check("check takes precedence over capture", win._cue_for_last_move() == "check")
win.game.view.result = "checkmate"
win.game.result = ("w", "checkmate")
check("mate plays the win cue", win._cue_for_last_move() == "win")
win.game.result = (None, "stalemate")
check("draw plays the draw cue", win._cue_for_last_move() == "draw")
win.game.view.result = None
win.game.view.in_check = False

win.game.view.sound_on = True
win.sound.enabled = True
played.clear()
win._activate("sound")
check("speaker chip mutes", win.game.view.sound_on is False)
check("muting persists through the engine object", win.sound.enabled is False)
win._activate("sound")
check("speaker chip unmutes", win.game.view.sound_on is True)
check("unmuting is audible again", played == ["select"], str(played))

# the chip is inside the sidebar and hit-testable
chip = win.layout["sound_chip"] if win.layout else layout(1240, 860)["sound_chip"]
check("sound chip has a hit rect", len(chip) == 4 and chip[2] == 22)
check("sound chip is hit-tested",
      win._hit_button(chip[0] + chip[2] / 2, chip[1] + chip[3] / 2) == "sound")

# ---- soundtrack wiring ------------------------------------------------------
win._activate("music")
check("music chip turns the soundtrack off", win.game.view.music_on is False)
check("music toggle persists through the engine object", win.music.enabled is False)
win._activate("music")
check("music chip turns the soundtrack back on", win.game.view.music_on is True)

mchip = win.layout["music_chip"]
check("music chip has a hit rect", len(mchip) == 4 and mchip[2] == 22)
check("music chip is hit-tested",
      win._hit_button(mchip[0] + mchip[2] / 2, mchip[1] + mchip[3] / 2) == "music")
check("sound and music chips do not overlap",
      mchip[0] + mchip[2] <= chip[0] or chip[0] + chip[2] <= mchip[0]
      or mchip[1] + mchip[3] <= chip[1] or chip[1] + chip[3] <= mchip[1])

# ---- music choice, now playing, next and volume ---------------------------
nrect = win.layout["now_playing"]
check("now-playing strip has a hit rect", len(nrect) == 4 and nrect[3] == 24)
check("now-playing strip is hit-tested",
      win._hit_button(nrect[0] + 20, nrect[1] + nrect[3] / 2) == "now_playing")
win._activate("now_playing")
check("opening now-playing shows the music panel",
      win.game.view.music_panel is True)
modal = win.layout["music_modal"]
check("music panel offers four choices", len(modal["modes"]) == 4)
jazz = next(rect for key, rect in modal["modes"] if key == "jazz")
check("jazz choice has a hit area",
      win._hit_button(jazz[0] + jazz[2] / 2, jazz[1] + jazz[3] / 2)
      == "music_mode:jazz")
win._activate("music_mode:jazz")
check("choosing jazz switches the engine", win.music.mode == "jazz"
      and win.music.mode_calls[-1] == "jazz")
check("jazz choice is visible in the view",
      win.game.view.music_mode == "jazz" and win.game.view.music_on is True)
check("recorded track title and byline are shown",
      win.game.view.music_title == "Test Track"
      and win.game.view.music_byline == "Composer · Performer")
check("Next is available for a genre", win.game.view.music_has_next is True)
win._activate("music_next")
check("Next advances the playlist", win.music.nexts == 1)
before = win.music.volume
win._activate("vol_down")
check("volume down lowers the music volume", win.music.volume == before - 5,
      f"{before} -> {win.music.volume}")
win._activate("vol_up")
check("volume up raises it again", win.music.volume == before)
vx, vy, vw, vh = modal["volume_track"]
win._press_x = vx + vw * 0.4
win._activate("vol_track")
check("clicking the volume bar picks that level",
      abs(win.music.volume - 40) <= 1, str(win.music.volume))
mx, my, mw, mh = modal["rect"]
check("the music card itself swallows clicks",
      win._hit_button(mx + 8, my + mh - 8) == "music_panel")
check("outside the music card is not a hit", win._hit_button(5, 5) is None)
win._on_press(None, 1, 5, 5)
win._on_release(None, 1, 5, 5)
check("clicking outside the music panel closes it",
      win.game.view.music_panel is False)
win._activate("now_playing")
win._activate("music_mode:off")
check("Off stops the music", win.music.mode == "off"
      and win.game.view.music_on is False)
win._activate("music_mode:ivory")
check("Ivory Avenue is available as a choice", win.music.mode == "ivory"
      and win.game.view.music_title == "Ivory Avenue")
check("Next is disabled outside the recorded genres",
      win.game.view.music_has_next is False)
win._activate("music_close")
check("Done closes the music panel", win.game.view.music_panel is False)

# ---- empty move list names the side that is actually to move ---------------
from chess_app.ui_sidebar import no_moves_note            # noqa: E402

win.game.new_game()
check("fresh game says white to start",
      no_moves_note(win.game.view) == "No moves yet — white to start.",
      no_moves_note(win.game.view))
from chess_app.chesslib import State as _State             # noqa: E402
win.game.load_fen("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")
check("black-to-move position says black to start",
      no_moves_note(win.game.view) == "No moves yet — black to start.",
      no_moves_note(win.game.view))
win.game.load_fen("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
check("finished position does not advertise a side to start",
      no_moves_note(win.game.view) == "No moves were played.", no_moves_note(win.game.view))

# ---- a loaded position with the engine on move starts the search -----------
# Nothing else ever starts it, so the board used to sit there dead: the human
# cannot move out of turn and no engine reply arrives.
Gtk.HeaderBar = _Mock
Gtk.Label = _Mock
GLib = REPO.GLib
GLib._idle.clear()
# The constructors below run the full __init__, which starts the soundtrack in
# the background: stub that out (no rendering in the test) and point the state
# dir at a temp folder so the preference read is clean.
_saved_xdg = os.environ.get("XDG_STATE_HOME")
os.environ["XDG_STATE_HOME"] = tempfile.mkdtemp(prefix="chess-smoke-state-")
from chess_app import sound as sound_mod                   # noqa: E402
music_starts = []


def _recording_start(self):
    music_starts.append(self)
    return True


sound_mod.Music.start = _recording_start
loaded = ChessWindow(app=None, opts={
    "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"})
check("loaded FEN keeps the engine on move", loaded.game.state.turn == "b")
kicks = [fn for fn, _ in GLib._idle
         if getattr(fn, "__func__", None) is ChessWindow._resume_engine]
check("engine kick queued after load", len(kicks) == 1, str(GLib._idle))
for _fn, _args in list(GLib._idle):
    _fn(*_args)
check("loaded FEN starts the engine", loaded.game.view.thinking is True)

GLib._idle.clear()
quiet = ChessWindow(app=None, opts={"fen": "8/8/8/8/8/8/8/K6k w - - 0 1"})
for _fn, _args in list(GLib._idle):
    _fn(*_args)
check("human-to-move FEN leaves the engine idle", quiet.game.view.thinking is False)
quiet.game.view.thinking = False
check("soundtrack starts on launch", len(music_starts) == 2
      and music_starts[0] is loaded.music and music_starts[1] is quiet.music,
      str(len(music_starts)))
check("soundtrack is on by default in a fresh state dir",
      loaded.game.view.music_on is True and quiet.game.view.music_on is True)
if _saved_xdg is None:
    os.environ.pop("XDG_STATE_HOME", None)
else:
    os.environ["XDG_STATE_HOME"] = _saved_xdg

_STUB_PATCH.stop()   # remove the stubs again; nothing is left behind

print("\nFAILURES:", len(fails))
sys.exit(1 if fails else 0)
