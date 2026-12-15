"""The whole app surface: layout + painting, backend-agnostic.

`paint_app(canvas, w, h, view)` paints the complete window; `layout(w, h)` gives
the hit-test rectangles.  GTK4 calls both through CairoCanvas; the offline
preview calls them through PillowCanvas — same pixels, different backend.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .art import PALETTES, E, RR, piece_color_key, piece_parts
from .canvas import Canvas, mix, shade
from .chesslib import FILES, Move, State, sq_name
from .music_library import MUSIC_MODES

# --------------------------------------------------------------------------- #
#  Theme
# --------------------------------------------------------------------------- #
THEME = {
    "bg_top": "#1B1512",
    "bg_bot": "#0B0908",
    "panel": "#191411",
    "panel_top": "#211A16",
    "panel_bot": "#141010",
    "panel_edge": "#332821",
    "gold": "#C9A227",
    "gold_hi": "#EBCF82",
    "gold_soft": "#8B6F2E",
    "text": "#F0E8D9",
    "text_dim": "#A99B89",
    "text_faint": "#6E6357",
    "light_a": "#F7EBD1",
    "light_b": "#DCC79F",
    "dark_a": "#8C6243",
    "dark_b": "#5E3F28",
    "frame_a": "#33251C",
    "frame_b": "#120D0A",
    "red": "#C4533B",
    "green": "#7C9A5A",
}

PAD = 28
SQ_MIN = 44


# --------------------------------------------------------------------------- #
#  View model
# --------------------------------------------------------------------------- #
@dataclass
class View:
    state: State
    orientation: str = "w"
    selected: int | None = None
    legal: list = field(default_factory=list)      # legal Moves from `selected`
    last_move: tuple[int, int] | None = None
    check_sq: int | None = None
    hover_sq: int | None = None
    moves_san: list = field(default_factory=list)
    status: str = "White to move"
    subtitle: str = ""
    mode: str = "ai"                                # 'human' | 'ai'
    difficulty: str = "club"
    thinking: bool = False
    hover_button: str | None = None
    pressed_button: str | None = None
    anim: dict | None = None                        # {'letter','frm','to','t'}
    captured_white: list = field(default_factory=list)
    captured_black: list = field(default_factory=list)
    result: str | None = None
    promotion: dict | None = None
    eval_cp: int = 0                                # white-relative centipawns
    check_pulse: float = 1.0                        # 0..1 breathing animation
    result_headline: str = ""                       # e.g. "Checkmate" / "Draw"
    result_detail: str = ""                         # e.g. "White wins · 34 moves"
    in_check: bool = False                          # side to move is in check
    check_replies: int = 0                          # legal replies available
    check_all_king: bool = False                    # only king moves can answer
    hint: str = ""                                  # transient explanation
    sound_on: bool = True                           # speaker toggle state
    music_on: bool = True                           # soundtrack toggle state
    music_mode: str = "ivory"                       # off/jazz/classical/ivory
    music_title: str = "Ivory Avenue"
    music_byline: str = "Synthesised in the app"
    music_volume: int = 100
    music_has_next: bool = False
    music_panel: bool = False                       # open music dialog
    language: str = "en"                            # UI language code


# --------------------------------------------------------------------------- #
#  Layout
# --------------------------------------------------------------------------- #
def layout(w: int, h: int) -> dict:
    sidebar_w = max(296, min(392, int(w * 0.295)))
    gap = 30
    avail_h = h - 2 * PAD
    avail_w = w - 2 * PAD - sidebar_w - gap
    sq = int(min(avail_h, avail_w) // 8)
    sq = max(SQ_MIN, sq)
    board = sq * 8
    bx = PAD
    by = PAD + (avail_h - board) // 2
    frame = max(10, int(round(sq * 0.205)))
    L = {
        "w": w, "h": h, "sq": sq, "board": (bx, by, board, board),
        "frame": (bx - frame, by - frame, board + 2 * frame, board + 2 * frame),
        "frame_w": frame,
        "sidebar": (bx + board + gap, PAD, sidebar_w, h - 2 * PAD),
        "buttons": {},
    }
    sx, sy, sw, sh = L["sidebar"]

    y = sy + 4
    L["title"] = (sx, y, sw)
    y = sy + 60
    L["now_playing"] = (sx, y, sw, 24)
    y = sy + 88
    L["turn"] = (sx, y, sw, 74)
    y += 88
    L["players"] = (sx, y, sw, 116)
    y += 128
    btn_h = 40
    btn_gap = 9
    bottom = sy + sh
    diff_h = 34
    L["diff"] = (sx, bottom - diff_h, sw, diff_h)
    row_y = bottom - diff_h - 12 - btn_h
    L["btn_row"] = (sx, row_y, sw, btn_h)
    bw = (sw - 2 * btn_gap) / 3
    for i, (bid, label) in enumerate((("new", "New game"), ("undo", "Undo"), ("flip", "Flip"))):
        L["buttons"][bid] = (sx + i * (bw + btn_gap), row_y, bw, btn_h)
    L["moves"] = (sx, y, sw, row_y - 14 - y)
    # speaker and music toggles, in the title row
    L["sound_chip"] = (sx + sw - 26, sy + 6, 22, 22)
    L["music_chip"] = (sx + sw - 54, sy + 6, 22, 22)
    L["language_chip"] = (sx + sw - 82, sy + 6, 22, 22)
    L["music_modal"] = _music_modal_layout(w, h)
    return L


def _music_modal_layout(w: int, h: int) -> dict:
    """Geometry for the music chooser, shared by painting and hit-testing."""
    mw = min(470, max(340, w - 80))
    mh = 346
    mx = (w - mw) / 2
    my = (h - mh) / 2
    pad = 24
    inner = mw - 2 * pad
    gap = 6
    mode_w = (inner - gap * (len(MUSIC_MODES) - 1)) / len(MUSIC_MODES)
    modes = tuple(
        (key, (mx + pad + i * (mode_w + gap), my + 146, mode_w, 34))
        for i, (key, _label) in enumerate(MUSIC_MODES)
    )
    return {
        "rect": (mx, my, mw, mh),
        "modes": modes,
        "next": (mx + pad, my + 194, 140, 32),
        "volume_label": (mx + pad, my + 238, inner, 16),
        "volume_track": (mx + pad + 36, my + 263, inner - 72, 12),
        "volume_down": (mx + pad, my + 257, 28, 26),
        "volume_up": (mx + pad + inner - 28, my + 257, 28, 26),
        "credits": (mx + pad, my + 294, 156, 30),
        "close": (mx + mw - pad - 92, my + 294, 92, 30),
    }


def square_rect(L: dict, sq: int, orientation: str) -> tuple[float, float, float, float]:
    bx, by, board, _ = L["board"]
    s = L["sq"]
    f, r = sq & 7, sq >> 3
    if orientation == "w":
        col, row = f, r
    else:
        col, row = 7 - f, 7 - r
    return bx + col * s, by + row * s, s, s


def square_at(L: dict, x: float, y: float, orientation: str) -> int | None:
    bx, by, board, _ = L["board"]
    if not (bx <= x < bx + board and by <= y < by + board):
        return None
    col = int((x - bx) // L["sq"])
    row = int((y - by) // L["sq"])
    if orientation == "b":
        col, row = 7 - col, 7 - row
    return row * 8 + col


# --------------------------------------------------------------------------- #
#  Text helpers
# --------------------------------------------------------------------------- #
def tracked(cv: Canvas, x, y, s, size, color, tracking=0.0, anchor="lt",
            weight="normal", family="sans", alpha=1.0):
    """Letter-spaced text (cairo has no native tracking here, so draw per glyph)."""
    if not s:
        return 0.0
    widths = [cv.measure(ch, size, weight, family)[0] for ch in s]
    total = sum(widths) + tracking * (len(s) - 1)
    if anchor[0] == "m":
        x -= total / 2
    elif anchor[0] == "r":
        x -= total
    cx = x
    for ch, wd in zip(s, widths):
        if ch != " ":
            cv.text(cx, y, ch, size, color, anchor="l" + anchor[1], weight=weight,
                    family=family, alpha=alpha)
        cx += wd + tracking
    return total


def panel(cv: Canvas, rect, radius=14, top="#211A16", bottom="#141010",
          edge="#332821", alpha=1.0):
    x, y, w, h = rect
    cv.grad_box = (x, y, x + w, y + h)
    cv.rect(x, y, w, h, ("lin", (0, 0), (0.12, 1),
                         [(0.0, top, alpha), (1.0, bottom, alpha)]), radius=radius)
    cv.rect(x + 0.5, y + 0.5, w - 1, h - 1,
            ("solid", edge, 0.55 * alpha), radius=radius)
    cv.line(x + radius, y + 1.2, x + w - radius, y + 1.2, "#ffffff", 1.0, 0.05 * alpha)


# --------------------------------------------------------------------------- #
#  Pieces
# --------------------------------------------------------------------------- #
def _xf(cmds, tf):
    out = []
    for c in cmds:
        if c[0] == "Z":
            out.append(("Z",))
            continue
        vals = c[1:]
        pts = [tf(vals[i], vals[i + 1]) for i in range(0, len(vals), 2)]
        out.append((c[0],) + tuple(v for p in pts for v in p))
    return out


def _paint_shadow(cv: Canvas, x: float, y: float, size: float, lift: float, alpha: float):
    """Two soft ellipses: a wide ambient pool plus a tighter contact shadow.

    A piece in flight casts a larger, fainter shadow -- same light, more distance.
    """
    s = size / 100.0
    h = min(1.0, abs(lift) / (size * 0.45))
    sag = 1.0 - h
    grow = 1.0 + 0.35 * h

    def tf(px, py):
        return (x + px * s, y + py * s)

    cv.grad_box = (x, y, x + size, y + size)
    cv.fill(_xf(E(50, 97.4, 28.0 * grow, 7.4 * grow), tf), ("shadow",), alpha * sag * 0.34)
    cv.fill(_xf(E(50, 96.8, 19.5 * grow, 4.8 * grow), tf), ("shadow",), alpha * sag * 0.55)


def _paint_glow(cv: Canvas, x: float, y: float, size: float, lift: float, glow: float):
    s = size / 100.0

    def tf(px, py):
        return (x + px * s, y + py * s - lift)

    cv.grad_box = (x, y, x + size, y + size)
    cv.fill(_xf(E(50, 54, 44, 50), tf),
            ("rad", (0.5, 0.54), 0.50,
             [(0.0, THEME["gold_hi"], 0.26 * glow), (0.6, THEME["gold_hi"], 0.09 * glow),
              (1.0, THEME["gold_hi"], 0.0)], (0.5, 0.54)), 1.0)


def _paint_body(cv: Canvas, letter: str, x: float, y: float, size: float,
                lift: float, alpha: float):
    """Vector body: parts, seams, then lighting clipped to the silhouette."""
    s = size / 100.0
    pal_name = piece_color_key(letter)
    pal = PALETTES[pal_name]
    cv.palette = pal_name

    def tf(px, py):
        return (x + px * s, y + py * s - lift)

    union = []
    cv.grad_box = (x, y - lift, x + size, y - lift + size)
    for part in piece_parts(letter):
        cmds = _xf(part.cmds, tf)
        union.extend(cmds)
        if part.paint:
            cv.fill(cmds, part.paint, part.alpha * alpha)
        if part.stroke:
            key, wdt = part.stroke
            if key == "edge":
                color, a = pal["edge"], 0.80
            else:
                color, a = pal["slot_stroke"], 0.60
            cv.stroke(cmds, color, max(0.6, wdt * s), alpha=a * alpha)

    cv.push()
    cv.clip(union)
    box = [("M", x, y - lift), ("L", x + size, y - lift),
           ("L", x + size, y - lift + size), ("L", x, y - lift + size), ("Z",)]
    cv.fill(box, ("sheen",), alpha)
    cv.fill(box, ("spec",), alpha)
    cv.fill(box, ("ao",), alpha)
    cv.pop()


def _sprite_painter(letter: str, size: float, shadow: bool):
    def paint(cv2: Canvas, pad: float):
        if shadow:
            _paint_shadow(cv2, pad, pad, size, 0.0, 1.0)
        _paint_body(cv2, letter, pad, pad, size, 0.0, 1.0)
    return paint


def draw_piece(cv: Canvas, letter: str, x: float, y: float, size: float,
               lift: float = 0.0, alpha: float = 1.0, shadow: bool = True,
               glow: float = 0.0):
    """Paint a piece into a size x size box at (x, y); its base sits at 0.96*size.

    Static pieces take the raster fast path (one blit); lifting/animated pieces
    are drawn as vectors because their shadow tightens as they rise.
    """
    if alpha <= 0.004:
        return
    if glow > 0:
        _paint_glow(cv, x, y, size, lift, glow)
    if cv.sprites_enabled() and abs(lift) < 0.01:
        surf, pad = cv.piece_sprite(f"{letter}{'s' if shadow else 'n'}", size,
                                    _sprite_painter(letter, size, shadow))
        cv.blit(surf, x - pad, y - pad, alpha)
        return
    if shadow:
        _paint_shadow(cv, x, y, size, lift, alpha)
    _paint_body(cv, letter, x, y, size, lift, alpha)


def piece_placer(L: dict, sq: int, orientation: str, piece_h: float = 1.07):
    """Return (x, y, size) for a piece standing on square `sq`."""
    rx, ry, s, _ = square_rect(L, sq, orientation)
    size = s * piece_h
    x = rx + (s - size) / 2
    y = ry + s - 0.058 * s - 0.96 * size
    return x, y, size


# --------------------------------------------------------------------------- #
#  Board — static layer, then overlays, then pieces
# --------------------------------------------------------------------------- #
def draw_board_static(cv: Canvas, L: dict, view: View):
    """Frame, playing surface and coordinates: everything that never changes."""
    fx, fy, fw, fh = L["frame"]
    bx, by, board, _ = L["board"]
    sq = L["sq"]
    fw_px = L["frame_w"]

    # soft double drop shadow under the whole board
    cv.grad_box = (fx, fy, fx + fw, fy + fh)
    cv.fill(RR(fx - 6, fy - 4, fw + 12, fh + 16, 22), ("solid", "#000000", 0.34))
    cv.fill(RR(fx - 16, fy + 8, fw + 32, fh + 30, 32), ("solid", "#000000", 0.18))

    # wooden frame
    cv.fill(RR(fx, fy, fw, fh, 16),
            ("lin", (0.1, 0.0), (0.55, 1.0),
             [(0.0, THEME["frame_a"], 1.0), (0.42, "#261B14", 1.0),
              (1.0, THEME["frame_b"], 1.0)]))
    cv.stroke(RR(fx, fy, fw, fh, 16), THEME["gold_soft"], 1.1, alpha=0.42)
    # bevel: light along the top edge, shadow along the bottom
    cv.stroke([("M", fx + 14, fy + 2.0), ("L", fx + fw - 14, fy + 2.0)],
              "#FFEFD4", 1.6, alpha=0.13, closed=False)
    cv.stroke([("M", fx + 14, fy + fh - 2.0), ("L", fx + fw - 14, fy + fh - 2.0)],
              "#000000", 1.6, alpha=0.35, closed=False)

    # brass corner pins
    pin = max(2.4, fw_px * 0.105)
    for cxp, cyp in ((fx + fw_px * 0.46, fy + fw_px * 0.46),
                     (fx + fw - fw_px * 0.46, fy + fw_px * 0.46),
                     (fx + fw_px * 0.46, fy + fh - fw_px * 0.46),
                     (fx + fw - fw_px * 0.46, fy + fh - fw_px * 0.46)):
        cv.fill(E(cxp, cyp + pin * 0.28, pin, pin), ("solid", "#000000", 0.30))
        cv.fill(E(cxp, cyp, pin, pin),
                ("rad", (0.36, 0.30), 0.75,
                 [(0.0, "#F2DCA0", 0.95), (0.55, "#B9902F", 0.95),
                  (1.0, "#6B5220", 0.95)], (0.36, 0.30)))

    # playing surface: one consistent light across the whole board
    cv.grad_box = (bx, by, bx + board, by + board)
    cv.fill([("M", bx, by), ("L", bx + board, by), ("L", bx + board, by + board),
             ("L", bx, by + board), ("Z",)], ("solid", THEME["dark_b"], 1.0))
    light_paint = ("lin", (0.0, 0.0), (0.30, 1.0),
                   [(0.0, "#F8ECD3", 1.0), (0.55, "#EDDCB8", 1.0), (1.0, "#DFCBA4", 1.0)])
    dark_paint = ("lin", (0.0, 0.0), (0.30, 1.0),
                  [(0.0, "#96674A", 1.0), (0.55, "#7C5233", 1.0), (1.0, "#5B3E27", 1.0)])
    for r in range(8):
        for f in range(8):
            x, y = bx + f * sq, by + r * sq
            cv.fill([("M", x, y), ("L", x + sq, y), ("L", x + sq, y + sq),
                     ("L", x, y + sq), ("Z",)],
                    light_paint if (f + r) % 2 == 0 else dark_paint)

    # light pooling from the top-left corner, gentle vignette to the bottom-right
    cv.fill([("M", bx, by), ("L", bx + board, by), ("L", bx + board, by + board),
             ("L", bx, by + board), ("Z",)],
            ("rad", (0.14, 0.08), 1.32,
             [(0.0, "#FFF7E4", 0.085), (0.5, "#FFF7E4", 0.02),
              (1.0, "#000000", 0.055)], (0.14, 0.08)))

    # inner shadow where the board meets the frame
    cv.stroke(RR(bx - 1, by - 1, board + 2, board + 2, 2), "#000000", 3.2, alpha=0.28)

    # coordinates, in the frame margin
    cv.grad_box = (fx, fy, fx + fw, fy + fh)
    label = "#D8C7A6"
    for i in range(8):
        f = i if view.orientation == "w" else 7 - i
        tracked(cv, bx + i * sq + sq / 2, by + board + fw_px * 0.14, FILES[f],
                sq * 0.16, label, tracking=sq * 0.02, anchor="mt",
                weight="bold", alpha=0.62)
        ry = by + i * sq + sq / 2
        rank_no = 8 - i if view.orientation == "w" else i + 1
        tracked(cv, bx - fw_px * 0.44, ry + sq * 0.015, str(rank_no), sq * 0.16,
                label, anchor="rm", weight="bold", alpha=0.62)


def draw_board_overlays(cv: Canvas, L: dict, view: View):
    """Everything painted between the board surface and the pieces."""
    bx, by, board, _ = L["board"]
    sq = L["sq"]

    def cell(s_):
        return square_rect(L, s_, view.orientation)

    def fill_cell(s_, paint, alpha=1.0):
        x, y, w0, _ = cell(s_)
        cv.fill([("M", x, y), ("L", x + w0, y), ("L", x + w0, y + w0),
                 ("L", x, y + w0), ("Z",)], paint, alpha)
        return x, y, w0

    # last move: warm wash plus a hairline so it reads on both square colours
    if view.last_move:
        for s_ in view.last_move:
            x, y, w0 = fill_cell(s_, ("solid", THEME["gold_hi"], 0.18))
            cv.stroke(RR(x + 1.2, y + 1.2, w0 - 2.4, w0 - 2.4, 4),
                      THEME["gold_hi"], 1.3, alpha=0.42)

    # check: breathing red halo
    if view.check_sq is not None:
        x, y, w0 = cell(view.check_sq)[:3]
        pulse = getattr(view, "check_pulse", 1.0)
        k = 0.62 + 0.38 * pulse
        cv.grad_box = (x, y, x + w0, y + w0)
        cv.fill([("M", x, y), ("L", x + w0, y), ("L", x + w0, y + w0),
                 ("L", x, y + w0), ("Z",)],
                ("rad", (0.5, 0.48), 0.66,
                 [(0.0, THEME["red"], 0.60 * k), (0.52, THEME["red"], 0.28 * k),
                  (1.0, THEME["red"], 0.0)], (0.5, 0.48)))

    # hover tint (only when nothing is selected)
    if view.hover_sq is not None and view.selected is None:
        fill_cell(view.hover_sq, ("solid", "#FFFFFF", 0.05))

    # selection: wash, halo and crisp ring
    if view.selected is not None:
        x, y, w0 = fill_cell(view.selected, ("solid", THEME["gold_hi"], 0.15))
        cv.grad_box = (x, y, x + w0, y + w0)
        cv.fill([("M", x, y), ("L", x + w0, y), ("L", x + w0, y + w0),
                 ("L", x, y + w0), ("Z",)],
                ("rad", (0.5, 0.5), 0.58,
                 [(0.0, THEME["gold_hi"], 0.16), (0.7, THEME["gold_hi"], 0.05),
                  (1.0, THEME["gold_hi"], 0.0)], (0.5, 0.5)))
        cv.stroke(RR(x + 2.0, y + 2.0, w0 - 4.0, w0 - 4.0, 5),
                  "#FFF4D2", 1.4, alpha=0.55)
        cv.stroke(RR(x + 2.6, y + 2.6, w0 - 5.2, w0 - 5.2, 4.6),
                  THEME["gold_hi"], 2.2, alpha=0.85)

    # legal move markers
    for mv in view.legal or []:
        x, y, w0 = cell(mv.to)[:3]
        cxp, cyp = x + w0 / 2, y + w0 / 2
        target = view.state.at(mv.to)
        if target is not None or mv.ep:
            cv.stroke(E(cxp, cyp, w0 * 0.345, w0 * 0.345), "#1A120B", 5.0, alpha=0.28)
            cv.stroke(E(cxp, cyp, w0 * 0.345, w0 * 0.345), "#FFF3D4", 2.4, alpha=0.70)
        else:
            cv.fill(E(cxp, cyp, w0 * 0.105, w0 * 0.105), ("solid", "#1A120B", 0.26))
            cv.fill(E(cxp, cyp, w0 * 0.086, w0 * 0.086), ("solid", "#FFF8E6", 0.62))

    # promotion target gets a golden beacon
    promo = view.promotion
    if promo and promo.get("sq") is not None:
        x, y, w0 = cell(promo["sq"])[:3]
        cv.stroke(RR(x + 3, y + 3, w0 - 6, w0 - 6, 6), THEME["gold_hi"], 2.0, alpha=0.85)


def draw_board_pieces(cv: Canvas, L: dict, view: View):
    anim = view.anim
    moving = set()
    if anim:
        moving = {anim["frm"], anim["to"]}
        if anim.get("rook_frm") is not None:
            moving |= {anim["rook_frm"], anim["rook_to"]}
    hover = view.hover_sq
    can_move = (not view.result) and not view.thinking
    if view.mode == "ai":
        can_move = can_move and view.state.turn == "w"

    for s_ in range(64):
        p = view.state.at(s_)
        if p is None or s_ in moving:
            continue
        x, y, size = piece_placer(L, s_, view.orientation)
        glow = 1.0 if (can_move and hover == s_ and p.isupper() == (view.state.turn == "w")) else 0.0
        draw_piece(cv, p, x, y, size, glow=glow)

    if not anim:
        return
    t = anim["t"]
    ease = 1 - (1 - t) ** 3
    x0, y0, size = piece_placer(L, anim["frm"], view.orientation)
    x1, y1, _ = piece_placer(L, anim["to"], view.orientation)
    x, y = x0 + (x1 - x0) * ease, y0 + (y1 - y0) * ease
    lift = 16 * (1 - abs(2 * t - 1) ** 1.5) * (size / 100.0) * 2.6
    draw_piece(cv, anim["letter"], x, y, size, lift=lift)

    if anim.get("rook_frm") is not None:
        rx0, ry0, rsize = piece_placer(L, anim["rook_frm"], view.orientation)
        rx1, ry1, _ = piece_placer(L, anim["rook_to"], view.orientation)
        rx, ry = rx0 + (rx1 - rx0) * ease, ry0 + (ry1 - ry0) * ease
        rlift = 10 * (1 - abs(2 * t - 1) ** 1.5) * (rsize / 100.0) * 2.2
        draw_piece(cv, anim["rook_letter"], rx, ry, rsize, lift=rlift)


def draw_board(cv: Canvas, L: dict, view: View):
    """Convenience: the three board layers in order (no caching)."""
    draw_board_static(cv, L, view)
    draw_board_overlays(cv, L, view)
    draw_board_pieces(cv, L, view)
