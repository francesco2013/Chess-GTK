"""Sidebar + window composition.

Split into a *static* layer (wordmark, panel backgrounds, rules -- rasterised
once per window size) and a *dynamic* layer (status, move list, buttons) that is
repainted every frame.
"""
from __future__ import annotations

from .art import E, RR
import textwrap

from .canvas import Canvas
from .christmas import BERRY
from .chesslib import FILES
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


def no_moves_note(view: View) -> str:
    """Caption for an empty move list.

    A position loaded from a FEN can have black to move, and a composed mate
    has no plies at all, so the old fixed "white to start" contradicted the
    turn card right above it.
    """
    if view.result:
        return "No moves were played."
    return f"No moves yet — {'white' if view.state.turn == 'w' else 'black'} to start."


# --------------------------------------------------------------------------- #
#  Backdrop
# --------------------------------------------------------------------------- #
def draw_backdrop(cv: Canvas, w: int, h: int, L: dict) -> None:
    if THEME.get("is_christmas"):
        from .christmas import paint_backdrop
        paint_backdrop(cv, w, h, L)
        return
    cv.grad_box = (0, 0, w, h)
    cv.fill([("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)],
            ("lin", (0.1, 0.0), (0.7, 1.0),
             [(0.0, THEME["bg_top"], 1.0), (0.5, THEME["backdrop_mid"], 1.0),
              (1.0, THEME["bg_bot"], 1.0)]))
    fx, fy, fw, fh = L["frame"]
    cx, cy = (fx + fw / 2) / w, (fy + fh / 2) / h
    cv.fill([("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)],
            ("rad", (cx, cy), 1.45,
             [(0.0, THEME["backdrop_glow"], 0.075), (0.5, THEME["backdrop_glow"], 0.028),
              (1.0, THEME["backdrop_glow"], 0.0)], (cx, cy)))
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
    tracked(cv, sx + 3, sy + 40, THEME["tagline"], 9.5, THEME["gold"],
            tracking=3.2, anchor="lt")
    # rule with a small gold lozenge
    cv.line(sx, sy + 54, sx + sw, sy + 54, THEME["gold_soft"], 1.0, 0.30)
    cv.line(sx, sy + 54.8, sx + sw, sy + 54.8, "#000000", 1.0, 0.40)
    lx, ly = sx + sw - 5, sy + 54
    cv.fill([("M", lx, ly - 3.4), ("L", lx + 3.4, ly), ("L", lx, ly + 3.4),
             ("L", lx - 3.4, ly), ("Z",)], ("solid", THEME["gold"], 0.75))

    # turn card panel
    tx, ty, tw, th = L["turn"]
    panel(cv, (tx, ty, tw, th), radius=14, top=THEME["panel_top"],
          bottom=THEME["panel_bot"], edge=THEME["panel_edge"])

    # move list background + header rule
    mx, my, mw, mh = L["moves"]
    panel(cv, (mx - 8, my - 8, mw + 16, mh + 2), radius=12,
          top=THEME["move_panel_top"], bottom=THEME["move_panel_bot"],
          edge=THEME["move_panel_edge"])

    # segmented control panel
    dx, dy, dw, dh = L["diff"]
    panel(cv, (dx, dy, dw, dh), radius=11, top=THEME["diff_panel_top"],
          bottom=THEME["diff_panel_bot"])
    if THEME.get("is_christmas"):
        from .christmas import draw_sidebar_decor
        draw_sidebar_decor(cv, L)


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
              THEME["gold_soft"] if on else THEME["chip_off"], 1.0, alpha=0.95 if on else 0.7)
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
              THEME["gold_soft"] if on else THEME["chip_off"], 1.0, alpha=0.95 if on else 0.7)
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


def _theme_chip(cv: Canvas, L: dict, view: View) -> None:
    """Theme toggle: a little tree for Christmas, a gold lozenge for Classic."""
    rect = L.get("theme_chip")
    if not rect:
        return
    x, y, w, h = rect
    xmas = bool(THEME.get("is_christmas"))
    hover = view.hover_button == "theme"
    cx, cy = x + w / 2, y + h / 2
    cv.rect(x, y, w, h, ("solid", "#000000", 0.30), radius=6)
    edge = THEME["gold_hi"] if hover else (THEME["gold_soft"] if xmas else THEME["chip_off"])
    cv.stroke([("M", x + 6, y), ("L", x + w - 6, y), ("L", x + w, y + 6),
               ("L", x + w, y + h - 6), ("L", x + w - 6, y + h),
               ("L", x + 6, y + h), ("L", x, y + h - 6), ("L", x, y + 6), ("Z",)],
              edge, 1.0, alpha=0.98 if xmas or hover else 0.7)
    if xmas:
        # three frosted fir tiers with a gold star
        for i, (yy, half, col) in enumerate(((cy - 1.0, 6.0, "#2C8A59"),
                                             (cy + 2.2, 4.7, "#35A06A"),
                                             (cy + 5.6, 3.4, "#43B97C"))):
            cv.fill([("M", cx, yy - 4.4), ("L", cx + half, yy + 1.8),
                     ("L", cx - half, yy + 1.8), ("Z",)], ("solid", col, 0.98))
            cv.fill([("M", cx, yy - 4.4), ("L", cx + half, yy + 1.8),
                     ("L", cx + half * 0.18, yy + 0.8), ("Z",)], ("solid", "#D5F3E5", 0.5))
        cv.fill(RR(cx - 1.2, cy + 6.4, 2.4, 3.0, 0.7), ("solid", "#7A4D25", 0.95))
        for sx_, sy_ in ((cx - 3.2, cy + 2.2), (cx + 2.4, cy + 4.8)):
            cv.fill(E(sx_, sy_, 0.8, 0.8), ("solid", BERRY, 0.95))
        cv.fill([("M", cx, cy - 8.0), ("L", cx + 1.3, cy - 5.8),
                 ("L", cx + 3.5, cy - 5.5), ("L", cx + 1.8, cy - 4.0),
                 ("L", cx + 2.3, cy - 1.8), ("L", cx, cy - 3.0),
                 ("L", cx - 2.3, cy - 1.8), ("L", cx - 1.8, cy - 4.0),
                 ("L", cx - 3.5, cy - 5.5), ("L", cx - 1.3, cy - 5.8), ("Z",)],
                ("solid", THEME["gold_hi"], 0.98))
    else:
        # the old ivory/obsidian lozenge
        cv.fill([("M", cx, cy - 6.4), ("L", cx + 5.8, cy), ("L", cx, cy + 6.4),
                 ("L", cx - 5.8, cy), ("Z",)], ("solid", "#EBCF82", 0.85))
        cv.fill([("M", cx, cy - 6.4), ("L", cx + 5.8, cy), ("L", cx, cy + 6.4), ("Z",)],
                ("solid", "#1B1512", 0.92))
        cv.stroke([("M", cx, cy - 6.4), ("L", cx + 5.8, cy), ("L", cx, cy + 6.4),
                   ("L", cx - 5.8, cy), ("Z",)], "#8B6F2E", 0.7, alpha=0.8)


def _button(cv: Canvas, rect, label, hover=False, pressed=False):
    x, y, w, h = rect
    if pressed:
        top, bot = THEME["button_press_top"], THEME["button_press_bot"]
    elif hover:
        top, bot = THEME["button_hover_top"], THEME["button_hover_bot"]
    else:
        top, bot = THEME["button_top"], THEME["button_bot"]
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
    cv.rect(x, y, w, h, ("solid", THEME["panel"], 0.70), radius=h / 2)
    share = 1.0 / (1.0 + pow(10, -max(-900, min(900, cp)) / 400.0))   # logistic
    ww = max(h * 1.2, min(w - h * 1.2, w * share))
    if cp >= 0:
        cv.rect(x, y, ww, h, ("lin", (0, 0), (0, 1),
                              [(0.0, THEME["eval_white_top"], 0.95),
                               (1.0, THEME["eval_white_bot"], 0.95)]),
                radius=h / 2)
    else:
        cv.rect(x + ww, y, w - ww, h, ("lin", (0, 0), (0, 1),
                                       [(0.0, THEME["eval_dark_top"], 0.95),
                                        (1.0, THEME["eval_dark_bot"], 0.95)]),
                radius=h / 2)
    cv.stroke(RR(x, y, w, h, h / 2), "#000000", 1.0, alpha=0.5)
    cv.line(x + w / 2, y - 1.0, x + w / 2, y + h + 1.0, THEME["gold"], 1.0, 0.5)


# --------------------------------------------------------------------------- #
#  Dynamic layer
# --------------------------------------------------------------------------- #
def draw_sidebar_dynamic(cv: Canvas, L: dict, view: View) -> None:
    sx, sy, sw, sh = L["sidebar"]
    cv.grad_box = (sx, sy, sx + sw, sy + sh)

    # ---- turn card -------------------------------------------------------- #
    tx, ty, tw, th = L["turn"]
    mover = view.state.turn
    draw_piece(cv, "K" if mover == "w" else "k", tx + 12, ty + 11, 54,
               shadow=False)
    name = "White" if mover == "w" else "Black"
    chip = None
    CHECK_INK = THEME["check_ink"]
    if view.result:
        headline = view.result_headline or "Game over"
        sub = view.result_detail or view.subtitle
        col = THEME["gold_hi"]
    elif view.thinking:
        headline, sub, col = "Thinking", "searching…", THEME["text_dim"]
        chip = ("2 PLAYERS" if view.mode == "human"
                else MODE_NAME.get(view.difficulty, "Club").upper())
    elif getattr(view, "in_check", False):
        headline = f"{name} is in check"
        replies = getattr(view, "check_replies", 0)
        if getattr(view, "check_all_king", False):
            advice = "the king must move"
        else:
            advice = "move the king, block, or capture"
        sub = f"{replies} legal repl{'y' if replies == 1 else 'ies'} — {advice}"
        col = CHECK_INK
        chip = ("2 PLAYERS" if view.mode == "human"
                else MODE_NAME.get(view.difficulty, "Club").upper())
    else:
        headline = f"{name} to move"
        sub = view.subtitle or f"Move {view.state.fullmove}"
        col = THEME["text"]
        chip = ("2 PLAYERS" if view.mode == "human"
                else MODE_NAME.get(view.difficulty, "Club").upper())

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
        cv.rect(px, ry, pw, 50,
                ("solid", THEME["panel_row"], 0.92 if is_turn else 0.42), radius=10)
        if is_turn:
            cv.rect(px, ry, 2.6, 50, ("solid", THEME["gold"], 0.9), radius=1.3)
        label = "White" if color == "w" else "Black"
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
    cv.text(mx + 2, my - 2, "MOVES", 9.5, THEME["text_faint"], anchor="lt")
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
        hints = (("New game", "N"), ("Undo", "U"), ("Flip board", "F"))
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
    for bid, label in (("new", "New game"), ("undo", "Undo"), ("flip", "Flip")):
        _button(cv, L["buttons"][bid], label, hover=view.hover_button == bid,
                pressed=view.pressed_button == bid)

    # ---- sound toggle ------------------------------------------------------ #
    _sound_chip(cv, L, view)

    # ---- soundtrack toggle ------------------------------------------------- #
    _music_chip(cv, L, view)

    # ---- Christmas / Classic theme toggle ---------------------------------- #
    _theme_chip(cv, L, view)

    # ---- difficulty / mode segmented control ------------------------------ #
    dx, dy, dw, dh = L["diff"]
    seg_w = dw / len(DIFF_LABELS)
    is_human = view.mode == "human"
    for i, (key, label) in enumerate(DIFF_LABELS):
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
    panel(cv, (cx, cy, cw, ch), radius=16, top=THEME["promo_card_top"],
          bottom=THEME["promo_card_bot"], edge=THEME["promo_card_edge"])
    tracked(cv, cx + cw / 2, cy + 13, "PROMOTE TO", 9, THEME["text_dim"],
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
        key = ("chrome", w, h, view.orientation, THEME["key"])
        surf = cv.cached_surface(key, lambda c: draw_chrome(c, w, h, L, view), w, h)
        cv.blit(surf, 0, 0)
    else:
        draw_chrome(cv, w, h, L, view)
    draw_board_overlays(cv, L, view)
    draw_board_pieces(cv, L, view)
    draw_sidebar_dynamic(cv, L, view)
    if THEME.get("is_christmas"):
        from .christmas import draw_snowfall
        draw_snowfall(cv, w, h, getattr(view, "snow_phase", 0.0))
    if view.promotion:
        draw_promotion(cv, L, view)
    return L
