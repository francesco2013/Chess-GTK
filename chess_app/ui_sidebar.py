"""Sidebar + window composition.

Split into a *static* layer (wordmark, panel backgrounds, rules -- rasterised
once per window size) and a *dynamic* layer (status, move list, buttons) that is
repainted every frame.
"""
from __future__ import annotations

from .art import E, RR
import textwrap

from .canvas import Canvas
from .chesslib import FILES
from .i18n import tr
from .music_library import MUSIC_MODES
from .ui import (THEME, View, draw_board_overlays, draw_board_pieces,
                 draw_board_static, draw_piece, layout, panel, piece_placer,
                 square_rect, tracked)

DIFF_LABELS = (("casual", "Casual"), ("club", "Club"), ("master", "Master"),
               ("human", "2P"))

VALUE = {"P": 1, "N": 3, "B": 3, "R": 5, "Q": 9, "K": 0}
MODE_NAME = {"casual": "Casual", "club": "Club", "master": "Master"}


def _material(view: View, color: str) -> int:
    """Material advantage for `color`, in pawns (0 when behind)."""
    mine = theirs = 0
    for p in view.state.squares:
        if not p:
            continue
        v = VALUE[p.upper()]
        if p.isupper() == (color == "w"):
            mine += v
        else:
            theirs += v
    return max(0, mine - theirs)


def difficulty_label(language: str, key: str) -> str:
    if key not in ("casual", "club", "master", "human"):
        key = "club"
    return tr(language, f"difficulty.{key}")


def mode_chip(language: str, view: View) -> str:
    if view.mode == "human":
        return tr(language, "mode.two_players").upper()
    return difficulty_label(language, view.difficulty).upper()


def no_moves_note(view: View) -> str:
    """Caption for an empty move list.

    A position loaded from a FEN can have black to move, and a composed mate
    has no plies at all, so the old fixed "white to start" contradicted the
    turn card right above it.
    """
    language = getattr(view, "language", "en")
    if view.result:
        return tr(language, "moves.none_played")
    color = tr(language, "color.white" if view.state.turn == "w" else "color.black")
    return tr(language, "moves.none_yet_start", color=color.lower())


# --------------------------------------------------------------------------- #
#  Backdrop
# --------------------------------------------------------------------------- #
def draw_backdrop(cv: Canvas, w: int, h: int, L: dict) -> None:
    cv.grad_box = (0, 0, w, h)
    cv.fill([("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)],
            ("lin", (0.1, 0.0), (0.7, 1.0),
             [(0.0, THEME["bg_top"], 1.0), (0.5, "#131110", 1.0),
              (1.0, THEME["bg_bot"], 1.0)]))
    fx, fy, fw, fh = L["frame"]
    cx, cy = (fx + fw / 2) / w, (fy + fh / 2) / h
    cv.fill([("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)],
            ("rad", (cx, cy), 1.45,
             [(0.0, "#E8C070", 0.075), (0.5, "#E8C070", 0.028), (1.0, "#E8C070", 0.0)],
             (cx, cy)))
    # slight corner darkening so the window reads as a lit stage
    cv.fill([("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)],
            ("rad", (0.5, 0.5), 1.25,
             [(0.0, "#000000", 0.0), (0.62, "#000000", 0.0), (1.0, "#000000", 0.22)],
             (0.5, 0.5)))


# --------------------------------------------------------------------------- #
#  Static layer
# --------------------------------------------------------------------------- #
def draw_sidebar_static(cv: Canvas, L: dict, view: View) -> None:
    sx, sy, sw, sh = L["sidebar"]

    tracked(cv, sx + 2, sy + 2, "CHESS", 27, THEME["text"], tracking=5.5,
            anchor="lt", weight="bold", family="serif")
    tracked(cv, sx + 3, sy + 40, "OBSIDIAN  &  IVORY", 9.5, THEME["gold"],
            tracking=3.2, anchor="lt")
    # rule with a small gold lozenge
    cv.line(sx, sy + 54, sx + sw, sy + 54, THEME["gold_soft"], 1.0, 0.30)
    cv.line(sx, sy + 54.8, sx + sw, sy + 54.8, "#000000", 1.0, 0.40)
    lx, ly = sx + sw - 5, sy + 54
    cv.fill([("M", lx, ly - 3.4), ("L", lx + 3.4, ly), ("L", lx, ly + 3.4),
             ("L", lx - 3.4, ly), ("Z",)], ("solid", THEME["gold"], 0.75))

    # turn card panel
    tx, ty, tw, th = L["turn"]
    panel(cv, (tx, ty, tw, th), radius=14)

    # move list background + header rule
    mx, my, mw, mh = L["moves"]
    panel(cv, (mx - 8, my - 8, mw + 16, mh + 2), radius=12,
          top="#181310", bottom="#12100E", edge="#2A211B")

    # segmented control panel
    dx, dy, dw, dh = L["diff"]
    panel(cv, (dx, dy, dw, dh), radius=11, top="#171310", bottom="#100D0C")


def draw_chrome(cv: Canvas, w: int, h: int, L: dict, view: View) -> None:
    draw_backdrop(cv, w, h, L)
    draw_board_static(cv, L, view)
    draw_sidebar_static(cv, L, view)


# --------------------------------------------------------------------------- #
#  Widgets
# --------------------------------------------------------------------------- #
def _sound_chip(cv: Canvas, L: dict, view: View) -> None:
    """Speaker toggle: muted state is a struck-through cone."""
    rect = L.get("sound_chip")
    if not rect:
        return
    x, y, w, h = rect
    on = getattr(view, "sound_on", True)
    cx, cy = x + w / 2, y + h / 2
    rr = 6.0
    cv.rect(x, y, w, h, ("solid", "#000000", 0.30), radius=rr)
    cv.stroke([("M", x + rr, y), ("L", x + w - rr, y), ("L", x + w, y + rr),
               ("L", x + w, y + h - rr), ("L", x + w - rr, y + h),
               ("L", x + rr, y + h), ("L", x, y + h - rr), ("L", x, y + rr), ("Z",)],
              THEME["gold_soft"] if on else "#3A302A", 1.0, alpha=0.95 if on else 0.7)
    ink = THEME["gold_hi"] if on else THEME["text_faint"]
    cv.fill([("M", cx - 5.5, cy - 2.6), ("L", cx - 3.0, cy - 2.6),
             ("L", cx + 0.6, cy - 6.0), ("L", cx + 0.6, cy + 6.0),
             ("L", cx - 3.0, cy + 2.6), ("L", cx - 5.5, cy + 2.6), ("Z",)],
            ("solid", ink, 0.95))
    if on:
        cv.stroke([("M", cx + 3.4, cy - 3.2),
                   ("C", cx + 6.0, cy - 1.6, cx + 6.0, cy + 1.6, cx + 3.4, cy + 3.2)],
                  ink, 1.3, alpha=0.9, closed=False)
        cv.stroke([("M", cx + 5.8, cy - 5.8),
                   ("C", cx + 9.4, cy - 3.0, cx + 9.4, cy + 3.0, cx + 5.8, cy + 5.8)],
                  ink, 1.1, alpha=0.55, closed=False)
    else:
        cv.line(cx + 2.0, cy - 4.6, cx + 7.6, cy + 4.6, ink, 1.5, 0.95)


def _music_chip(cv: Canvas, L: dict, view: View) -> None:
    """Soundtrack toggle: a pair of eighth notes, struck through when off."""
    rect = L.get("music_chip")
    if not rect:
        return
    x, y, w, h = rect
    on = getattr(view, "music_on", True)
    cx, cy = x + w / 2, y + h / 2
    rr = 6.0
    cv.rect(x, y, w, h, ("solid", "#000000", 0.30), radius=rr)
    cv.stroke([("M", x + rr, y), ("L", x + w - rr, y), ("L", x + w, y + rr),
               ("L", x + w, y + h - rr), ("L", x + w - rr, y + h),
               ("L", x + rr, y + h), ("L", x, y + h - rr), ("L", x, y + rr), ("Z",)],
              THEME["gold_soft"] if on else "#3A302A", 1.0, alpha=0.95 if on else 0.7)
    ink = THEME["gold_hi"] if on else THEME["text_faint"]
    # two note heads (bezier circles) with stems joined by a beam
    r = 2.4
    k = 0.5523 * r
    for hx, hy in ((cx - 3.2, cy + 4.4), (cx + 3.4, cy + 3.2)):
        cv.fill([("M", hx - r, hy),
                 ("C", hx - r, hy - k, hx - k, hy - r, hx, hy - r),
                 ("C", hx + k, hy - r, hx + r, hy - k, hx + r, hy),
                 ("C", hx + r, hy + k, hx + k, hy + r, hx, hy + r),
                 ("C", hx - k, hy + r, hx - r, hy + k, hx - r, hy), ("Z",)],
                ("solid", ink, 0.95))
    cv.line(cx - 1.0, cy + 4.2, cx - 1.0, cy - 5.6, ink, 1.4, 0.95)
    cv.line(cx + 5.6, cy + 3.0, cx + 5.6, cy - 6.6, ink, 1.4, 0.95)
    cv.line(cx - 1.0, cy - 5.6, cx + 5.6, cy - 6.6, ink, 2.2, 0.95)
    if not on:
        cv.line(cx - 6.5, cy + 6.5, cx + 6.5, cy - 6.5, ink, 1.5, 0.95)


def _language_chip(cv: Canvas, L: dict, view: View) -> None:
    """Language toggle: shows the active language code (EN / IT)."""
    rect = L.get("language_chip")
    if not rect:
        return
    x, y, w, h = rect
    hover = view.hover_button == "language"
    code = str(getattr(view, "language", "en")).upper()
    rr = 6.0
    cv.rect(x, y, w, h, ("solid", "#000000", 0.30), radius=rr)
    cv.stroke([("M", x + rr, y), ("L", x + w - rr, y), ("L", x + w, y + rr),
               ("L", x + w, y + h - rr), ("L", x + w - rr, y + h),
               ("L", x + rr, y + h), ("L", x, y + h - rr), ("L", x, y + rr), ("Z",)],
              THEME["gold_hi"] if hover else THEME["gold_soft"], 1.0,
              alpha=1.0 if hover else 0.9)
    ink = THEME["gold_hi"] if hover else THEME["text_dim"]
    tracked(cv, x + w / 2, y + h / 2, code, 7.6, ink, tracking=0.5,
            anchor="mm", weight="bold")


def _ellipsize(cv: Canvas, text, size, max_width, weight="normal", family="sans"):
    """Trim a label to fit, ending it with an ellipsis when needed."""
    if not text:
        return ""
    if cv.measure(text, size, weight, family)[0] <= max_width:
        return text
    low, high = 0, len(text)
    while low < high:
        mid = (low + high + 1) // 2
        candidate = text[:mid].rstrip() + "…"
        if cv.measure(candidate, size, weight, family)[0] <= max_width:
            low = mid
        else:
            high = mid - 1
    return (text[:low].rstrip() + "…") if low else "…"


def _wrap_lines(cv: Canvas, text, size, max_width, max_lines,
                weight="normal", family="sans"):
    if not text:
        return []
    words = text.split()
    lines = []
    index = 0
    while index < len(words) and len(lines) < max_lines:
        line = ""
        while index < len(words):
            trial = (line + " " + words[index]).strip()
            if cv.measure(trial, size, weight, family)[0] <= max_width:
                line = trial
                index += 1
            else:
                break
        if line:
            lines.append(line)
        else:
            lines.append(_ellipsize(cv, words[index], size, max_width,
                                    weight=weight, family=family))
            index += 1
    if index < len(words) and lines:
        lines[-1] = _ellipsize(cv, lines[-1] + " …", size, max_width,
                               weight=weight, family=family)
    return lines


def _note_icon(cv: Canvas, cx, cy, ink, scale=1.0):
    """A small pair of beamed notes used by the now-playing strip."""
    r = 2.1 * scale
    k = 0.5523 * r
    for hx, hy in ((cx - 2.8 * scale, cy + 3.4 * scale),
                   (cx + 3.0 * scale, cy + 2.4 * scale)):
        cv.fill([("M", hx - r, hy),
                 ("C", hx - r, hy - k, hx - k, hy - r, hx, hy - r),
                 ("C", hx + k, hy - r, hx + r, hy - k, hx + r, hy),
                 ("C", hx + r, hy + k, hx + k, hy + r, hx, hy + r),
                 ("C", hx - k, hy + r, hx - r, hy + k, hx - r, hy), ("Z",)],
                ("solid", ink, 0.92))
    cv.line(cx - 0.9 * scale, cy + 3.2 * scale,
            cx - 0.9 * scale, cy - 4.8 * scale, ink, 1.25 * scale, 0.92)
    cv.line(cx + 4.9 * scale, cy + 2.2 * scale,
            cx + 4.9 * scale, cy - 5.8 * scale, ink, 1.25 * scale, 0.92)
    cv.line(cx - 0.9 * scale, cy - 4.8 * scale,
            cx + 4.9 * scale, cy - 5.8 * scale, ink, 1.9 * scale, 0.92)


def _draw_now_playing(cv: Canvas, L: dict, view: View) -> None:
    """Compact, clickable now-playing strip under the wordmark."""
    rect = L.get("now_playing")
    if not rect:
        return
    x, y, w, h = rect
    hover = view.hover_button == "now_playing"
    cv.rect(x, y, w, h, ("solid", "#000000", 0.26 if hover else 0.18), radius=8)
    if hover:
        cv.stroke(RR(x, y, w, h, 8), THEME["gold_soft"], 1.0, alpha=0.85)
    ink = THEME["gold_hi"] if hover else THEME["gold"]
    _note_icon(cv, x + 12, y + h / 2, ink, 0.72)
    title = _ellipsize(cv, view.music_title, 10.3, w - 40, weight="bold")
    byline = _ellipsize(cv, view.music_byline, 8.7, w - 40)
    cv.text(x + 24, y + 3, title, 10.3, THEME["text"], anchor="lt", weight="bold")
    if byline:
        cv.text(x + 24, y + 14, byline, 8.7, THEME["text_faint"], anchor="lt")
    cx, cy = x + w - 9, y + h / 2
    cv.stroke([("M", cx - 2.4, cy - 3.2), ("L", cx + 0.9, cy),
               ("L", cx - 2.4, cy + 3.2)], ink, 1.2, alpha=0.8, closed=False)


def _music_button(cv: Canvas, rect, label, enabled, hover=False, pressed=False):
    if enabled:
        _button(cv, rect, label, hover=hover, pressed=pressed)
        return
    x, y, w, h = rect
    panel(cv, (x, y, w, h), radius=11, top="#171311", bottom="#0F0C0B",
          edge=THEME["panel_edge"])
    cv.text(x + w / 2, y + h / 2, label, 12, THEME["text_faint"], anchor="mm")


def draw_music_panel(cv: Canvas, w: int, h: int, L: dict, view: View) -> None:
    modal = L.get("music_modal")
    if not modal:
        return
    mx, my, mw, mh = modal["rect"]
    pad = 24
    inner = mw - 2 * pad
    cv.fill([("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)],
            ("solid", "#000000", 0.55))
    cv.fill(RR(mx - 12, my - 12, mw + 24, mh + 24, 24), ("solid", "#000000", 0.35))
    panel(cv, (mx, my, mw, mh), radius=16, top="#241C18", bottom="#151111",
          edge="#4A3A2C")

    language = getattr(view, "language", "en")
    tracked(cv, mx + pad, my + 21, tr(language, "music.heading"), 11, THEME["gold_hi"],
            tracking=2.6, anchor="lt", weight="bold")
    title_lines = _wrap_lines(cv, view.music_title, 15.0, inner, 2, weight="bold")
    for i, line in enumerate(title_lines):
        cv.text(mx + pad, my + 46 + i * 18, line, 15.0, THEME["text"],
                anchor="lt", weight="bold")
    byline_lines = _wrap_lines(cv, view.music_byline, 10.5, inner, 2)
    for i, line in enumerate(byline_lines):
        cv.text(mx + pad, my + 88 + i * 13, line, 10.5, THEME["text_dim"],
                anchor="lt")
    cv.line(mx + pad, my + 120, mx + mw - pad, my + 120,
            THEME["gold_soft"], 1.0, 0.3)
    tracked(cv, mx + pad, my + 131, tr(language, "music.choose"), 8.5, THEME["text_faint"],
            tracking=1.8, anchor="lt", weight="bold")

    seg_x, seg_y, seg_w, seg_h = (mx + pad, my + 146, inner, 34)
    cv.rect(seg_x, seg_y, seg_w, seg_h, ("solid", "#000000", 0.30), radius=10)
    for key, rect in modal["modes"]:
        bx, by, bw, bh = rect
        selected = view.music_mode == key
        hover = view.hover_button == f"music_mode:{key}"
        if selected:
            cv.rect(bx + 2, by + 2, bw - 4, bh - 4,
                    ("solid", THEME["gold"], 0.18), radius=8)
            cv.stroke([("M", bx + 8, by + bh - 5),
                       ("L", bx + bw - 8, by + bh - 5)],
                      THEME["gold_hi"], 1.5, alpha=0.7, closed=False)
        elif hover:
            cv.rect(bx + 2, by + 2, bw - 4, bh - 4,
                    ("solid", "#FFFFFF", 0.05), radius=8)
        label = tr(language, f"music.mode.{key}") if key in dict(MUSIC_MODES) else key
        colour = (THEME["gold_hi"] if selected else
                  (THEME["text"] if hover else THEME["text_dim"]))
        cv.text(bx + bw / 2, by + bh / 2, label, 11.5, colour,
                anchor="mm", weight="bold" if selected else "normal")

    _music_button(cv, modal["next"], tr(language, "music.next"),
                  enabled=view.music_has_next,
                  hover=view.hover_button == "music_next",
                  pressed=view.pressed_button == "music_next")

    lx, ly, _lw, _lh = modal["volume_label"]
    tracked(cv, lx, ly, tr(language, "music.volume"), 8.5, THEME["text_faint"],
            tracking=1.8, anchor="lt", weight="bold")
    cv.text(mx + mw - pad, ly - 1, f"{int(view.music_volume)}%", 10.5,
            THEME["text_dim"], anchor="rt")
    tx, ty, tw, th = modal["volume_track"]
    cv.rect(tx, ty, tw, th, ("solid", "#000000", 0.38), radius=th / 2)
    filled = tw * max(0, min(100, view.music_volume)) / 100.0
    if filled > 0:
        cv.rect(tx, ty, filled, th, ("solid", THEME["gold"], 0.85),
                radius=th / 2)
    cv.stroke(RR(tx, ty, tw, th, th / 2), "#000000", 1.0, alpha=0.5)
    kx = tx + filled
    cv.fill([("M", kx, ty - 4), ("L", kx + 6, ty + th / 2), ("L", kx, ty + th + 4),
             ("L", kx - 6, ty + th / 2), ("Z",)], ("solid", THEME["gold_hi"], 0.95))
    _music_button(cv, modal["volume_down"], "−", enabled=True,
                  hover=view.hover_button == "vol_down",
                  pressed=view.pressed_button == "vol_down")
    _music_button(cv, modal["volume_up"], "+", enabled=True,
                  hover=view.hover_button == "vol_up",
                  pressed=view.pressed_button == "vol_up")
    _music_button(cv, modal["credits"], tr(language, "music.credits"), enabled=True,
                  hover=view.hover_button == "music_credits",
                  pressed=view.pressed_button == "music_credits")
    _music_button(cv, modal["close"], tr(language, "music.done"), enabled=True,
                  hover=view.hover_button == "music_close",
                  pressed=view.pressed_button == "music_close")


def _button(cv: Canvas, rect, label, hover=False, pressed=False):
    x, y, w, h = rect
    if pressed:
        top, bot = "#171311", "#0F0C0B"
    elif hover:
        top, bot = "#342823", "#1F1815"
    else:
        top, bot = "#2A2120", "#1A1413"
    panel(cv, (x, y, w, h), radius=11, top=top, bottom=bot,
          edge=THEME["gold_soft"] if hover else THEME["panel_edge"])
    if hover and not pressed:
        cv.grad_box = (x, y, x + w, y + h)
        cv.fill([("M", x, y), ("L", x + w, y), ("L", x + w, y + h), ("L", x, y + h), ("Z",)],
                ("rad", (0.5, 1.0), 0.9,
                 [(0.0, THEME["gold_hi"], 0.10), (1.0, THEME["gold_hi"], 0.0)],
                 (0.5, 1.0)))
        cv.stroke([("M", x + 12, y + h - 2), ("L", x + w - 12, y + h - 2)],
                  THEME["gold_hi"], 1.4, alpha=0.55, closed=False)
    cv.text(x + w / 2, y + h / 2 - (0.5 if not pressed else -0.5), label, 12,
            THEME["text"] if hover else THEME["text_dim"], anchor="mm")


def _eval_bar(cv: Canvas, rect, cp: int):
    """Slim advantage track (white left / black right) with a numeric readout."""
    x, y, w, h = rect
    cv.rect(x, y, w, h, ("solid", "#070605", 0.55), radius=h / 2)
    share = 1.0 / (1.0 + pow(10, -max(-900, min(900, cp)) / 400.0))   # logistic
    ww = max(h * 1.2, min(w - h * 1.2, w * share))
    if cp >= 0:
        cv.rect(x, y, ww, h, ("lin", (0, 0), (0, 1),
                              [(0.0, "#F2EAD8", 0.95), (1.0, "#C9B894", 0.95)]),
                radius=h / 2)
    else:
        cv.rect(x + ww, y, w - ww, h, ("lin", (0, 0), (0, 1),
                                       [(0.0, "#3A3A40", 0.95), (1.0, "#17171A", 0.95)]),
                radius=h / 2)
    cv.stroke(RR(x, y, w, h, h / 2), "#000000", 1.0, alpha=0.5)
    cv.line(x + w / 2, y - 1.0, x + w / 2, y + h + 1.0, THEME["gold"], 1.0, 0.5)


# --------------------------------------------------------------------------- #
#  Dynamic layer
# --------------------------------------------------------------------------- #
def draw_sidebar_dynamic(cv: Canvas, L: dict, view: View) -> None:
    sx, sy, sw, sh = L["sidebar"]
    cv.grad_box = (sx, sy, sx + sw, sy + sh)
    language = getattr(view, "language", "en")

    # ---- now playing ------------------------------------------------------ #
    _draw_now_playing(cv, L, view)

    # ---- turn card -------------------------------------------------------- #
    tx, ty, tw, th = L["turn"]
    mover = view.state.turn
    draw_piece(cv, "K" if mover == "w" else "k", tx + 12, ty + 11, 54,
               shadow=False)
    name = tr(language, "color.white" if mover == "w" else "color.black")
    chip = None
    CHECK_INK = "#ED7A5C"
    if view.result:
        headline = view.result_headline or tr(language, "turn.game_over")
        sub = view.result_detail or view.subtitle
        col = THEME["gold_hi"]
    elif view.thinking:
        headline = tr(language, "turn.thinking")
        sub = tr(language, "turn.searching")
        col = THEME["text_dim"]
        chip = mode_chip(language, view)
    elif getattr(view, "in_check", False):
        headline = tr(language, "status.in_check", color=name)
        replies = getattr(view, "check_replies", 0)
        if getattr(view, "check_all_king", False):
            advice = tr(language, "turn.check_advice_king")
        else:
            advice = tr(language, "turn.check_advice_any")
        sub = tr(language, "turn.check_replies", count=replies,
                 n=replies, advice=advice)
        col = CHECK_INK
        chip = mode_chip(language, view)
    else:
        headline = tr(language, "status.to_move", color=name)
        sub = view.subtitle or tr(language, "subtitle.move", n=view.state.fullmove)
        col = THEME["text"]
        chip = mode_chip(language, view)

    # a transient explanation replaces the subtitle, never the headline
    hint = getattr(view, "hint", "")
    if hint:
        sub = hint
        chip = None

    if headline:
        size = 16.5
        limit = tw - 90
        while size > 11.5 and cv.measure(headline, size, "bold", "sans")[0] > limit:
            size -= 0.5
        cv.text(tx + 76, ty + 20, headline, size, col, anchor="lt", weight="bold")
        sub_col = THEME["gold_hi"] if hint else THEME["text_faint"]
        for i, line in enumerate(textwrap.wrap(sub, 42)[:2]):
            cv.text(tx + 76, ty + 42 + i * 13, line, 10.8, sub_col, anchor="lt")
    if chip:
        cw = cv.measure(chip, 8.6, "bold", "sans")[0] + 14
        cv.rect(tx + tw - cw - 10, ty + 12, cw, 16, ("solid", THEME["gold"], 0.14), radius=8)
        tracked(cv, tx + tw - cw / 2 - 10, ty + 16.5, chip, 8.6, THEME["gold_hi"],
                tracking=1.2, anchor="mt", weight="bold")

    # ---- evaluation bar --------------------------------------------------- #
    cp = getattr(view, "eval_cp", 0)
    _eval_bar(cv, (tx, ty + th + 7, tw - 44, 6), cp)
    label = ("+" if cp >= 0 else "−") + f"{abs(cp) / 100.0:.1f}"
    if abs(cp) >= 9000:
        label = "#" if cp > 0 else "−#"
    cv.text(tx + tw, ty + th + 4.5, label, 9.5, THEME["text_faint"], anchor="rt")

    # ---- players ---------------------------------------------------------- #
    px, py, pw, ph = L["players"]
    rows = [("b", py), ("w", py + 58)]
    if view.orientation == "b":
        rows = [("w", py), ("b", py + 58)]
    adv = {c: _material(view, c) for c in ("w", "b")}
    for color, ry in rows:
        is_turn = (color == view.state.turn) and not view.result
        cv.rect(px, ry, pw, 50, ("solid", "#241C18", 0.85 if is_turn else 0.35), radius=10)
        if is_turn:
            cv.rect(px, ry, 2.6, 50, ("solid", THEME["gold"], 0.9), radius=1.3)
        label = tr(language, "color.white" if color == "w" else "color.black")
        cv.text(px + 14, ry + 15, label, 13,
                THEME["text"] if is_turn else THEME["text_dim"], anchor="lt", weight="bold")
        taken = view.captured_white if color == "w" else view.captured_black
        for i, letter in enumerate(taken[:8]):
            draw_piece(cv, letter, px + 60 + i * 15, ry + 14, 21,
                       shadow=False, alpha=0.9)
        if adv[color] > 0:
            cv.text(px + pw - 12, ry + 15, f"+{adv[color]}", 12, THEME["gold_hi"],
                    anchor="rt", weight="bold")

    # ---- move list -------------------------------------------------------- #
    mx, my, mw, mh = L["moves"]
    cv.text(mx + 2, my - 2, tr(language, "moves.heading"), 9.5, THEME["text_faint"],
            anchor="lt")
    moves = view.moves_san
    pairs = [(moves[i], moves[i + 1] if i + 1 < len(moves) else "")
             for i in range(0, len(moves), 2)]
    if pairs:
        chip = str(len(moves))
        cw2 = cv.measure(chip, 9, "bold", "sans")[0] + 12
        cv.rect(mx + mw - cw2, my - 5, cw2, 15, ("solid", "#000000", 0.35), radius=7)
        cv.text(mx + mw - cw2 / 2, my - 3.5, chip, 9, THEME["text_faint"],
                anchor="mt", weight="bold")

    list_y = my + 20
    row_h = 26
    rows_fit = max(1, int((mh - 24) // row_h))
    if not pairs:
        cv.text(mx + 2, list_y + 4, no_moves_note(view), 12,
                THEME["text_faint"], anchor="lt")
        hints = ((tr(language, "keyhint.new"), "N"),
                 (tr(language, "keyhint.undo"), "U"),
                 (tr(language, "keyhint.flip"), "F"))
        hy = list_y + 42
        for label, key in hints:
            cv.text(mx + 2, hy, label, 11, THEME["text_faint"], anchor="lt", alpha=0.75)
            kw = cv.measure(key, 9.5, "bold", "sans")[0] + 12
            cv.rect(mx + mw - kw - 2, hy - 2, kw, 15, ("solid", "#FFFFFF", 0.05), radius=5)
            cv.text(mx + mw - kw / 2 - 2, hy + 2, key, 9.5, THEME["text_faint"],
                    anchor="mt", weight="bold", alpha=0.9)
            hy += 22
    else:
        show = pairs[-rows_fit:]
        start_no = len(pairs) - len(show) + 1
        for i, (wmv, bmv) in enumerate(show):
            ry = list_y + i * row_h
            is_last = (i == len(show) - 1)
            if is_last:
                cv.rect(mx - 6, ry - 3, mw + 12, row_h - 1,
                        ("solid", THEME["gold_hi"], 0.10), radius=7)
                cv.rect(mx - 6, ry - 3, 2.4, row_h - 1,
                        ("solid", THEME["gold"], 0.85), radius=1.2)
            elif i % 2 == 0:
                cv.rect(mx - 6, ry - 3, mw + 12, row_h - 1,
                        ("solid", "#FFFFFF", 0.016), radius=7)
            cv.text(mx + 4, ry + 3, f"{start_no + i}.", 11.5, THEME["text_faint"], anchor="lt")
            cv.text(mx + 32, ry + 3, wmv, 12.4,
                    THEME["text"] if is_last else THEME["text_dim"], anchor="lt",
                    weight="bold" if is_last else "normal")
            if bmv:
                cv.text(mx + mw * 0.55, ry + 3, bmv, 12.4,
                        THEME["text"] if is_last else THEME["text_dim"], anchor="lt",
                        weight="bold" if is_last else "normal")

    # ---- buttons ---------------------------------------------------------- #
    for bid, label in (("new", tr(language, "button.new")),
                       ("undo", tr(language, "button.undo")),
                       ("flip", tr(language, "button.flip"))):
        _button(cv, L["buttons"][bid], label, hover=view.hover_button == bid,
                pressed=view.pressed_button == bid)

    # ---- sound toggle ------------------------------------------------------ #
    _sound_chip(cv, L, view)

    # ---- soundtrack toggle ------------------------------------------------- #
    _music_chip(cv, L, view)

    # ---- language toggle --------------------------------------------------- #
    _language_chip(cv, L, view)

    # ---- difficulty / mode segmented control ------------------------------ #
    dx, dy, dw, dh = L["diff"]
    seg_w = dw / len(DIFF_LABELS)
    is_human = view.mode == "human"
    for i, (key, _label) in enumerate(DIFF_LABELS):
        label = difficulty_label(language, key)
        rx = dx + i * seg_w
        sel = (key == "human" and is_human) or (
            key != "human" and not is_human and view.difficulty == key)
        if sel:
            cv.rect(rx + 3, dy + 3, seg_w - 6, dh - 6,
                    ("solid", THEME["gold"], 0.15), radius=8)
            cv.stroke([("M", rx + 10, dy + dh - 5), ("L", rx + seg_w - 10, dy + dh - 5)],
                      THEME["gold_hi"], 1.6, alpha=0.7, closed=False)
        hovered = view.hover_button == f"diff:{key}"
        tracked(cv, rx + seg_w / 2, dy + dh / 2 - 6, label.upper(), 9.6,
                THEME["gold_hi"] if sel else (THEME["text"] if hovered else THEME["text_faint"]),
                tracking=1.4, anchor="mt", weight="bold" if sel else "normal")


# --------------------------------------------------------------------------- #
#  Promotion modal
# --------------------------------------------------------------------------- #
def draw_promotion(cv: Canvas, L: dict, view: View) -> None:
    bx, by, board, _ = L["board"]
    cw, ch = 308, 116
    cx, cy = bx + board / 2 - cw / 2, by + board / 2 - ch / 2
    cv.fill([("M", bx, by), ("L", bx + board, by), ("L", bx + board, by + board),
             ("L", bx, by + board), ("Z",)], ("solid", "#0A0705", 0.58))
    cv.fill(RR(cx - 10, cy - 10, cw + 20, ch + 20, 22), ("solid", "#000000", 0.35))
    panel(cv, (cx, cy, cw, ch), radius=16, top="#241C18", bottom="#151111",
          edge="#4A3A2C")
    tracked(cv, cx + cw / 2, cy + 13,
            tr(getattr(view, "language", "en"), "promo.title"), 9, THEME["text_dim"],
            tracking=2.2, anchor="mt", weight="bold")
    rects = {}
    color = view.promotion["color"]
    size = 56
    for i, letter in enumerate("QRBN"):
        ox = cx + 22 + i * (size + 14)
        oy = cy + 34
        if view.hover_button == f"promo:{letter}":
            cv.rect(ox - 6, oy - 5, size + 12, size + 12,
                    ("solid", THEME["gold"], 0.16), radius=11)
            cv.stroke(RR(ox - 6, oy - 5, size + 12, size + 12, 11),
                      THEME["gold_hi"], 1.2, alpha=0.6)
        draw_piece(cv, letter if color == "w" else letter.lower(), ox, oy, size,
                   shadow=False)
        rects[letter] = (ox - 8, oy - 6, size + 16, size + 14)
    view.promotion["rects"] = rects


# --------------------------------------------------------------------------- #
#  Frame composition
# --------------------------------------------------------------------------- #
def paint_app(cv: Canvas, w: int, h: int, view: View) -> dict:
    L = layout(w, h)
    if cv.sprites_enabled():
        key = ("chrome", w, h, view.orientation)
        surf = cv.cached_surface(key, lambda c: draw_chrome(c, w, h, L, view), w, h)
        cv.blit(surf, 0, 0)
    else:
        draw_chrome(cv, w, h, L, view)
    draw_board_overlays(cv, L, view)
    draw_board_pieces(cv, L, view)
    draw_sidebar_dynamic(cv, L, view)
    if view.promotion:
        draw_promotion(cv, L, view)
    if view.music_panel:
        draw_music_panel(cv, w, h, L, view)
    return L
