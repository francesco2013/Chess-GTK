"""GTK4 application shell: window, drawing area, input, animation, AI dispatch.

Every input event, state change and error is written to a rotating debug log
(see chess_app/debug_log.py) so a user can attach one file to a bug report.
"""
from __future__ import annotations

import argparse
import logging
import math
import os
import sys
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from . import __version__, debug_log  # noqa: E402
from .cairo_backend import CairoCanvas, PaintCache  # noqa: E402
from .chesslib import sq_name  # noqa: E402
from .controller import Game  # noqa: E402
from .ui import layout, square_at  # noqa: E402
from .sound import Music, Sound  # noqa: E402
from .themes import THEME, current_theme, other_theme, set_theme  # noqa: E402
from .ui_sidebar import DIFF_LABELS, paint_app  # noqa: E402

APP_ID = "io.github.obsidianivory.Chess"
ANIM_MS = 190
PULSE_MS = 45
PULSE_PERIOD = 2.4

log = logging.getLogger("chessapp")
TRACE = debug_log.TRACE


def theme_css() -> str:
    """Window chrome follows the active palette (set once / on a theme swap)."""
    return f"""
window, .background {{ background-color: {THEME["bg_bot"]}; color: {THEME["text"]}; }}
headerbar {{
  min-height: 34px;
  background-image: none;
  background-color: {THEME["frame_b"]};
  border: none;
  box-shadow: none;
  border-bottom: 1px solid {THEME["panel_edge"]};
}}
headerbar .title {{
  color: {THEME["text_dim"]}; font-size: 11px; font-weight: 600; letter-spacing: 2.5px;
}}
headerbar button {{ background: none; box-shadow: none; color: {THEME["text_faint"]}; }}
headerbar button:hover {{ background: {THEME["panel"]}; color: {THEME["gold_hi"]}; }}
"""


class ChessWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, opts=None):
        opts = opts or {}
        # The Christmas Edition is the default for this build; --theme classic
        # restores the original obsidian-and-walnut look, and the sidebar chip
        # (or T) swaps between them live.
        set_theme(opts.get("theme") or "christmas")
        super().__init__(application=app, title=THEME["window_title"])
        self.set_default_size(1240, 860)
        self.set_size_request(940, 660)

        self.game = Game(difficulty=opts.get("difficulty") or "club")

        # Sound is generated on first use and played out-of-band; a machine with
        # no audio player simply stays silent (see chess_app/sound.py).
        sound_on = Sound.stored_preference() and not opts.get("mute")
        self.sound = Sound(enabled=sound_on)
        self.game.view.sound_on = self.sound.enabled
        if self.sound.player:
            log.info("audio: cues played via %s (sound %s)",
                     self.sound.player, "on" if sound_on else "muted")
        # The soundtrack is its own preference; --mute silences both. It is
        # rendered in the background and looped out-of-band, like the cues.
        music_on = Music.stored_preference() and not opts.get("mute")
        self.music = Music(self.sound, enabled=music_on)
        self.game.view.music_on = self.music.enabled
        if self.music.enabled:
            self.music.start()
        self._layout_cache: dict | None = None
        self._anim_start = 0.0
        self._anim_timer = 0
        self._pulse_timer = 0
        self._pulse_start = 0.0
        self._snow_timer = 0
        self._think_token = 0
        self._hint_timer = 0
        self._cursor = "default"
        self._last_size: tuple[int, int] | None = None
        self._frames = debug_log.FrameThrottle(every=30)
        self._draw_count = 0
        self._closing = False

        self.area = Gtk.DrawingArea()
        self.area.set_hexpand(True)
        self.area.set_vexpand(True)
        self.area.set_draw_func(self._on_draw)
        self.area.set_focusable(True)
        self.set_child(self.area)

        self._cache = PaintCache(self.area.get_pango_context())

        click = Gtk.GestureClick()
        click.connect("pressed", self._on_press)
        click.connect("released", self._on_release)
        self.area.add_controller(click)

        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_motion)
        motion.connect("leave", self._on_leave)
        self.area.add_controller(motion)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)

        self.set_titlebar(self._build_headerbar())
        self._install_css()
        self.connect("close-request", self._on_close)

        if opts.get("fen"):
            try:
                self.game.load_fen(opts["fen"])
            except Exception as exc:
                log.error("bad --fen %r: %s", opts["fen"], exc)
                print(f"bad --fen: {exc}", file=sys.stderr)
        if opts.get("flip"):
            self.game.flip()
        if opts.get("mode") == "human":
            self.game.set_difficulty("human")
        self._sync_pulse()
        self._sync_snow()
        if opts.get("fen"):
            # A loaded position can be the engine's move.  Nothing else ever
            # starts that search, so without this the board just sits there:
            # the human cannot move (it is not their turn) and no engine move
            # arrives — indistinguishable from a frozen app.
            GLib.idle_add(self._resume_engine)

        log.info("window created (requested 1240x860) state: turn=%s fen=%s",
                 self.game.state.turn, self.game.state.to_fen())

        seq = os.environ.get("CHESS_AUTOPLAY", "")
        if seq:
            tokens = [t for t in seq.split(",") if t]
            log.info("autoplay script: %s", tokens)
            self._autoplay(tokens, 0)

    # -- chrome ------------------------------------------------------------ #
    def _build_headerbar(self) -> Gtk.HeaderBar:
        hb = Gtk.HeaderBar()
        hb.set_show_title_buttons(True)
        title = Gtk.Label(label=THEME["window_title"])
        title.add_css_class("title")
        hb.set_title_widget(title)
        self._title_label = title
        return hb

    def _install_css(self):
        try:
            provider = getattr(self, "_css_provider", None)
            if provider is None:
                provider = Gtk.CssProvider()
                self._css_provider = provider
                display = Gdk.Display.get_default()
                Gtk.StyleContext.add_provider_for_display(
                    display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            provider.load_from_data(theme_css().encode("utf-8"), -1)
            log.debug("css installed")
        except Exception as exc:                      # styling is cosmetic only
            log.warning("css failed: %s", exc)
            print(f"css warning: {exc}", file=sys.stderr)

    def _on_close(self, *_):
        if self._closing:
            return False
        self._closing = True
        log.info("window closing (draws=%d cache=%s)", self._draw_count,
                 self._cache.stats() if hasattr(self._cache, "stats") else "?")
        self._cancel_anim()
        self.music.stop()
        if self._hint_timer:
            GLib.source_remove(self._hint_timer)
            self._hint_timer = 0
        if self._pulse_timer:
            GLib.source_remove(self._pulse_timer)
            self._pulse_timer = 0
        self._stop_snow()
        self._cache.clear()
        log.info("window closed")
        return False

    # -- painting ---------------------------------------------------------- #
    def _on_draw(self, area, cr, width, height):
        t0 = time.perf_counter()
        self._draw_count += 1
        try:
            cv = CairoCanvas(cr, int(width), int(height), cache=self._cache)
            self.layout = paint_app(cv, int(width), int(height), self.game.view)
        except Exception:
            log.exception("paint failed at %dx%d (draw #%d)", int(width), int(height),
                          self._draw_count)
            raise
        dt = (time.perf_counter() - t0) * 1000.0
        if self._last_size != (int(width), int(height)):
            self._last_size = (int(width), int(height))
            L = self.layout or {}
            log.info("draw area %dx%d  square=%s  board=%s  sidebar=%s",
                     int(width), int(height), L.get("sq"), L.get("board"),
                     L.get("sidebar"))
        if self._draw_count == 1:
            log.info("first frame %.1f ms (rasterising caches)", dt)
        elif dt > 33.0:
            if self.game.view.thinking:
                # the search thread holds the GIL in bursts; one dropped frame
                log.debug("frame %.1f ms while the engine is searching (draw #%d)",
                          dt, self._draw_count)
            else:
                log.warning("slow frame %.1f ms (draw #%d)", dt, self._draw_count)
        elif log.isEnabledFor(TRACE) and self._frames.should_log():
            log.log(TRACE, "frame #%d %.1f ms", self._draw_count, dt)

    def _redraw(self):
        self.area.queue_draw()

    # -- hit testing -------------------------------------------------------- #
    def _hit_button(self, x: float, y: float) -> str | None:
        L = self.layout
        if not L:
            return None
        promo = self.game.view.promotion
        if promo:
            for letter, (px, py, pw, ph) in (promo.get("rects") or {}).items():
                if px <= x <= px + pw and py <= y <= py + ph:
                    return f"promo:{letter}"
            return None                     # modal: nothing else is hittable
        chip = L.get("sound_chip")
        if chip:
            cx, cy, cw, ch = chip
            if cx <= x <= cx + cw and cy <= y <= cy + ch:
                return "sound"
        chip = L.get("music_chip")
        if chip:
            cx, cy, cw, ch = chip
            if cx <= x <= cx + cw and cy <= y <= cy + ch:
                return "music"
        chip = L.get("theme_chip")
        if chip:
            cx, cy, cw, ch = chip
            if cx <= x <= cx + cw and cy <= y <= cy + ch:
                return "theme"
        for bid, (bx, by, bw, bh) in L.get("buttons", {}).items():
            if bx <= x <= bx + bw and by <= y <= by + bh:
                return bid
        dx, dy, dw, dh = L["diff"]
        if dx <= x <= dx + dw and dy <= y <= dy + dh:
            idx = int((x - dx) // (dw / len(DIFF_LABELS)))
            idx = max(0, min(len(DIFF_LABELS) - 1, idx))
            return f"diff:{DIFF_LABELS[idx][0]}"
        return None

    def _square_under(self, x: float, y: float) -> int | None:
        if not self.layout:
            return None
        return square_at(self.layout, x, y, self.game.view.orientation)

    def _set_cursor(self, name: str):
        if name != self._cursor:
            self._cursor = name
            log.log(TRACE, "cursor → %s", name)
            self.area.set_cursor_from_name(name)

    def _wants_pointer(self, x: float, y: float) -> bool:
        if self._hit_button(x, y):
            return True
        sq = self._square_under(x, y)
        if sq is None:
            return False
        v = self.game.view
        if v.selected is not None and any(m.to == sq for m in v.legal):
            return True
        piece = v.state.at(sq)
        if piece is None:
            return False
        return piece.isupper() == (v.state.turn == "w") and not v.thinking

    # -- input -------------------------------------------------------------- #
    def _on_press(self, gesture, n_press, x, y):
        hit = self._hit_button(x, y)
        sq = None if hit else self._square_under(x, y)
        log.debug("press  x=%.0f y=%.0f → button=%s square=%s",
                  x, y, hit, sq_name(sq) if sq is not None else "-")
        if hit:
            self.game.view.pressed_button = hit
            self._redraw()

    def _on_release(self, gesture, n_press, x, y):
        v = self.game.view
        pressed = v.pressed_button
        v.pressed_button = None
        hit = self._hit_button(x, y)
        sq = None if hit else self._square_under(x, y)
        log.debug("release x=%.0f y=%.0f → button=%s square=%s (pressed=%s)",
                  x, y, hit, sq_name(sq) if sq is not None else "-", pressed)
        if pressed and hit == pressed:
            self._activate(hit)
            return
        if v.promotion:                 # modal: clicks outside it are swallowed
            log.debug("release ignored: promotion modal is open")
            self._redraw()
            return
        if hit:
            self._redraw()
            return
        if sq is None:
            log.debug("release outside the board")
            self._redraw()
            return
        self._on_square(sq)

    def _activate(self, bid: str):
        v = self.game.view
        log.info("action: %s", bid)
        if bid == "new":
            self._cancel_anim()
            self.game.new_game()
            v.promotion = None
            self._sync_pulse()
            self._redraw()
        elif bid == "undo":
            self._cancel_anim()
            self.game.undo()
            self.sound.play("undo")
            v.promotion = None
            self._sync_pulse()
            self._redraw()
            self._maybe_ai()
        elif bid == "flip":
            self.game.flip()
            self._redraw()
        elif bid == "sound":
            v.sound_on = self.sound.toggle()
            log.info("sound %s", "on" if v.sound_on else "muted")
            if v.sound_on:
                self.sound.play("select")
            self._redraw()
        elif bid == "music":
            v.music_on = self.music.toggle()
            log.info("music %s", "on" if v.music_on else "off")
            self._redraw()
        elif bid == "theme":
            new = set_theme(other_theme(current_theme()))
            cache = getattr(self, "_cache", None)
            if cache is not None:
                cache.clear()
            self._install_css()
            self._sync_theme_chrome()
            self._sync_snow()
            log.info("theme %s", new)
            self._redraw()
        elif bid.startswith("diff:"):
            self.game.set_difficulty(bid.split(":", 1)[1])
            if self.game.view.thinking and self.game.mode == "human":
                # The running search belongs to an engine turn that no longer
                # exists: in a two-player game nobody may move for the other
                # side, so a late result must not land on the board.
                log.info("2P selected: discarding the in-flight engine search")
                self._cancel_anim()
            self._redraw()
            self._maybe_ai()
        elif bid.startswith("promo:"):
            letter = bid.split(":", 1)[1]
            v.promotion = None
            self.game.play_promotion(letter)
            self._after_move()
        else:
            log.warning("unknown action %r", bid)
            self._redraw()

    def _on_square(self, sq: int):
        v = self.game.view
        if v.thinking:
            log.debug("click %s ignored: engine is thinking", sq_name(sq))
            return
        try:
            action = self.game.click_square(sq)
        except Exception:
            log.exception("click_square(%s) raised", sq_name(sq))
            raise
        kind = action.get("kind")
        log.debug("click  %s → %s %s", sq_name(sq), kind,
                  "" if kind != "promote" else action.get("options"))
        if kind == "promote":
            v.promotion = {"sq": action["sq"], "color": action["color"],
                           "options": action["options"], "rects": {}}
            log.info("promotion modal opened on %s for %s",
                     sq_name(action["sq"]), action["color"])
            self._redraw()
            return
        if kind == "moved":
            self._after_move()
            return
        if kind == "select":
            self.sound.play("select")
        elif kind == "deselect" and v.hint:
            self.sound.play("reject")
        self._flash_hint()
        self._redraw()

    def _on_motion(self, motion, x, y):
        v = self.game.view
        changed = False
        hit = self._hit_button(x, y)
        if hit != v.hover_button:
            v.hover_button = hit
            changed = True
        sq = None if hit else self._square_under(x, y)
        if sq != v.hover_sq:
            v.hover_sq = sq
            changed = True
        self._set_cursor("pointer" if self._wants_pointer(x, y) else "default")
        if changed:
            log.log(TRACE, "hover  button=%s square=%s", v.hover_button,
                    sq_name(sq) if sq is not None else "-")
            # While the engine searches, a repaint costs hundreds of ms because
            # the two threads fight over the GIL.  Nothing visual is pending
            # (no animation, no selection change), so skip the frame and let
            # the position update once the move arrives.
            if not v.thinking:
                self._redraw()
        elif log.isEnabledFor(TRACE):
            log.log(TRACE, "motion x=%.0f y=%.0f", x, y)

    def _on_leave(self, motion):
        v = self.game.view
        self._set_cursor("default")
        if v.hover_sq is not None or v.hover_button is not None:
            log.debug("pointer left the window")
            v.hover_sq = None
            v.hover_button = None
            self._redraw()

    def _on_key(self, controller, keyval, keycode, state):
        name = Gdk.keyval_name(keyval) or ""
        v = self.game.view
        mods = []
        try:
            if state & Gdk.ModifierType.CONTROL_MASK:
                mods.append("ctrl")
            if state & Gdk.ModifierType.SHIFT_MASK:
                mods.append("shift")
            if state & Gdk.ModifierType.ALT_MASK:
                mods.append("alt")
        except Exception:
            pass
        log.debug("key    %s%s", "+".join(mods + [name]) if mods else name, "")
        if name == "Escape":
            if v.promotion:
                log.info("promotion cancelled with Escape")
                v.promotion = None
            v.selected = None
            v.legal = []
            self._redraw()
            return True
        if name in ("n", "N"):
            self._activate("new")
            return True
        if name in ("u", "U"):
            self._activate("undo")
            return True
        if name in ("m", "M"):
            self._activate("sound")
            return True
        if name in ("f", "F"):
            self._activate("flip")
            return True
        if name in ("t", "T"):
            self._activate("theme")
            return True
        return False

    # -- scripted input (QA) ------------------------------------------------ #
    def _autoplay(self, tokens, i):
        if i >= len(tokens):
            return False
        tok = tokens[i]
        log.info("autoplay step %d/%d: %s", i + 1, len(tokens), tok)
        if tok.startswith("promo:"):
            self._activate(tok)
        else:
            from .chesslib import sq_index
            try:
                self._on_square(sq_index(tok))
            except Exception as exc:
                log.error("autoplay %r failed: %s", tok, exc)
        GLib.timeout_add(420, lambda: self._autoplay(tokens, i + 1))
        return False

    # -- move plumbing ------------------------------------------------------ #
    def _cue_for_last_move(self) -> str:
        info = getattr(self.game, "last_move_info", None) or {}
        v = self.game.view
        if v.result:
            return "win" if self.game.result and self.game.result[1] == "checkmate" else "draw"
        if info.get("promo"):
            return "promote"
        if v.in_check:
            return "check"
        if info.get("castle"):
            return "castle"
        if info.get("capture"):
            return "capture"
        return "move"

    def _after_move(self) -> None:
        self.sound.play(self._cue_for_last_move())
        pending = self.game.pending_anim
        self._sync_pulse()
        if pending:
            self.game.pending_anim = None
            letter, frm, to, rook = pending
            self._start_anim(letter, frm, to, rook)
        else:
            self._redraw()

    def _start_anim(self, letter: str, frm: int, to: int, rook=None):
        self._cancel_anim(keep_thinking=True)
        anim = {"letter": letter, "frm": frm, "to": to, "t": 0.0}
        if rook:
            anim["rook_letter"], anim["rook_frm"], anim["rook_to"] = rook
        self.game.view.anim = anim
        self._anim_start = time.monotonic()
        self._anim_timer = GLib.timeout_add(16, self._anim_tick)
        log.debug("animate %s %s→%s%s (%.0f ms)", letter, sq_name(frm), sq_name(to),
                  " +rook" if rook else "", ANIM_MS)

    def _anim_tick(self) -> bool:
        v = self.game.view
        if not v.anim:
            self._anim_timer = 0
            return False
        t = (time.monotonic() - self._anim_start) * 1000.0 / ANIM_MS
        if t >= 1.0:
            v.anim = None
            self._anim_timer = 0
            log.log(TRACE, "animation finished")
            self._redraw()
            self._maybe_ai()
            return False
        v.anim["t"] = t
        self._redraw()
        return True

    def _cancel_anim(self, keep_thinking: bool = False):
        if self._anim_timer:
            log.log(TRACE, "animation cancelled")
            GLib.source_remove(self._anim_timer)
            self._anim_timer = 0
        self.game.view.anim = None
        if not keep_thinking:
            self._think_token += 1
            self.game.view.thinking = False

    def _flash_hint(self, seconds: float = 4.0):
        """Clear view.hint after a few seconds so it stays an explanation."""
        if not self.game.view.hint:
            return
        if self._hint_timer:
            GLib.source_remove(self._hint_timer)
        log.debug("hint: %s", self.game.view.hint)
        self._hint_timer = GLib.timeout_add(int(seconds * 1000), self._clear_hint)

    def _clear_hint(self) -> bool:
        self._hint_timer = 0
        if self.game.view.hint:
            self.game.view.hint = ""
            self._redraw()
        return False

    # -- Christmas snowfall / theme chrome ---------------------------------- #
    def _sync_theme_chrome(self):
        """Reflect the active theme in the window title and header bar."""
        try:
            self.set_title(THEME["window_title"])
        except Exception:
            pass
        label = getattr(self, "_title_label", None)
        if label is not None:
            try:
                label.set_label(THEME["window_title"])
            except Exception:
                pass

    def _sync_snow(self):
        want = bool(THEME.get("is_christmas")) and not getattr(self, "_closing", False)
        if want and not getattr(self, "_snow_timer", 0):
            self._snow_timer = GLib.timeout_add(110, self._snow_tick)
        elif not want:
            self._stop_snow()

    def _stop_snow(self):
        timer = getattr(self, "_snow_timer", 0)
        if timer:
            try:
                GLib.source_remove(timer)
            except Exception:
                pass
            self._snow_timer = 0

    def _snow_tick(self):
        if not THEME.get("is_christmas") or getattr(self, "_closing", False):
            self._snow_timer = 0
            return False
        v = self.game.view
        v.snow_phase = (getattr(v, "snow_phase", 0.0) + 1.0) % 100000.0
        # While the engine holds the GIL in bursts a repaint is expensive and
        # the position is about to change anyway; let the snow rest for a beat.
        if not v.thinking:
            self._redraw()
        return True

    # -- check pulse -------------------------------------------------------- #
    def _sync_pulse(self):
        want = self.game.view.check_sq is not None
        if want and not self._pulse_timer:
            log.debug("check pulse: start (%s in check)", sq_name(self.game.view.check_sq))
            self._pulse_start = time.monotonic()
            self._pulse_timer = GLib.timeout_add(PULSE_MS, self._pulse_tick)
        elif not want and self._pulse_timer:
            log.debug("check pulse: stop")
            GLib.source_remove(self._pulse_timer)
            self._pulse_timer = 0
            self.game.view.check_pulse = 1.0

    def _pulse_tick(self) -> bool:
        v = self.game.view
        if v.check_sq is None:
            self._pulse_timer = 0
            v.check_pulse = 1.0
            self._redraw()
            return False
        if v.result:                        # mated: hold a steady glow, stop ticking
            log.debug("check pulse: game over, holding glow")
            v.check_pulse = 1.0
            self._pulse_timer = 0
            self._redraw()
            return False
        phase = ((time.monotonic() - self._pulse_start) % PULSE_PERIOD) / PULSE_PERIOD
        v.check_pulse = 0.5 - 0.5 * math.cos(2 * math.pi * phase)
        if not v.thinking:
            self._redraw()
        return True

    # -- engine ------------------------------------------------------------- #
    def _resume_engine(self) -> bool:
        """Start the search for a position that was loaded with the engine on
        move (``--fen``/``?fen=``); a pending GLib idle callback returns False."""
        if self.game.ai_to_move():
            log.info("engine: loaded position is the engine's move — starting search")
            self._maybe_ai()
        return False

    def _maybe_ai(self):
        v = self.game.view
        if getattr(self, "_closing", False):
            return
        if v.thinking:
            log.debug("engine: already thinking, not starting another search")
            return
        if not self.game.ai_to_move():
            self._redraw()
            return
        v.thinking = True
        self._redraw()
        self._think_token += 1
        token = self._think_token
        level = self.game.difficulty
        fen = self.game.state.to_fen()
        log.info("engine: start (level=%s) fen=%s", level, fen)
        started = time.perf_counter()

        def work():
            try:
                mv = self.game.ai_move()
            except Exception:
                log.exception("engine thread raised")
                mv = None
            GLib.idle_add(self._ai_done, mv, token, time.perf_counter() - started)

        threading.Thread(target=work, daemon=True, name="engine").start()

    def _ai_done(self, mv, token: int, elapsed: float) -> bool:
        if token != self._think_token:
            log.info("engine: discarded stale result (%s) after %.0f ms",
                     mv.uci() if mv else None, elapsed * 1000)
            return False
        self.game.view.thinking = False
        if mv is not None and not self.game.ai_to_move():
            # Belt and braces: a result that was already in flight when the
            # user took over the other side must never move a piece for them.
            log.info("engine: discarded %s — the engine no longer holds the turn",
                     mv.uci())
            self._redraw()
            return False
        if mv is not None:
            log.info("engine: play %s after %.0f ms", mv.uci(), elapsed * 1000)
            try:
                self.game.play(mv)
            except Exception:
                log.exception("applying engine move %s failed", mv.uci())
                self._redraw()
                return False
            self._after_move()
        else:
            log.warning("engine: no move returned (game over or error)")
            self._redraw()
        return False


class ChessApp(Gtk.Application):
    def __init__(self, opts=None):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.opts = opts or {}

    def do_activate(self):
        win = self.get_active_window()
        if win is None:
            win = ChessWindow(self, self.opts)
            log.info("application activated")
        win.present()

    def do_shutdown(self):
        log.info("application shutdown")
        Gtk.Application.do_shutdown(self)


def cairo_bridge_error() -> str | None:
    """PyGObject's cairo bridge lives in python3-gi-cairo.

    Without it GTK hands the draw callback a cairo.Context that Python cannot
    marshal, so the window comes up blank and the traceback is cryptic.  Detect
    it up front and say what to install.
    """
    try:
        gi.require_foreign("cairo")
        return None
    except Exception:
        return ("\nChess needs PyGObject's cairo support, which is not installed.\n"
                "  The window would open blank otherwise.\n\n"
                "  Ubuntu / Debian : sudo apt install python3-gi-cairo\n"
                "  Fedora          : sudo dnf install python3-gobject\n"
                "  Arch            : sudo pacman -S python-gobject\n\n"
                "  Then start Chess again.\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chess",
        description="Chess — Christmas Edition (Classic with --theme classic)",
        epilog="Shortcuts: N new game · U undo · F flip · M mute · T theme · Esc deselect")
    parser.add_argument("--fen", help="start from a FEN position")
    parser.add_argument("--difficulty", choices=("casual", "club", "master"),
                        help="engine strength")
    parser.add_argument("--mode", choices=("ai", "human"),
                        help="opponent or two players")
    parser.add_argument("--mute", action="store_true",
                        help="start with sound effects and the soundtrack off "
                             "(M toggles the effects; the Music chip toggles the score)")
    parser.add_argument("--flip", action="store_true", help="start with black at the bottom")
    parser.add_argument("--theme", choices=("christmas", "classic"), default="christmas",
                        help="visual theme (default: christmas; classic is the original set)")
    parser.add_argument("--debug", action="store_true",
                        help="verbose logging (default): every click, move and error")
    parser.add_argument("--trace", action="store_true",
                        help="even more: adds mouse motion and per-frame draw logs")
    parser.add_argument("--log-file", metavar="PATH",
                        help="write the debug log here (default: ~/.local/state/"
                             "chess-obsidian-ivory/debug.log)")
    parser.add_argument("--no-log", action="store_true", help="do not write a log file")
    parser.add_argument("--quiet", action="store_true", help="no console log output")
    parser.add_argument("--version", action="version", version=f"Chess {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args, rest = parser.parse_known_args(list(sys.argv[1:] if argv is None else argv))

    level = "trace" if args.trace else os.environ.get("CHESS_LOG", "debug")
    debug_log.setup(level=level,
                    path=False if args.no_log else args.log_file,
                    console=not args.quiet)
    log_file = debug_log.log_file_path(log)
    debug_log.log_environment(log, argv=sys.argv if argv is None else argv,
                              level=debug_log.parse_level(level), log_file=log_file)
    if log_file:
        print(f"debug log: {log_file}", file=sys.stderr)

    problem = cairo_bridge_error()
    if problem:
        log.critical("missing cairo bridge: %s", problem.strip().replace("\n", " | "))
        print(problem, file=sys.stderr)
        return 1

    opts = {"fen": args.fen, "difficulty": args.difficulty,
            "mode": args.mode, "flip": args.flip, "mute": args.mute,
            "theme": args.theme}
    log.info("starting %s (args=%s)", __version__, vars(args))
    try:
        code = ChessApp(opts).run([sys.argv[0], *rest])
    except Exception:
        log.exception("fatal error in main loop")
        raise
    log.info("exit code %s", code)
    return code
