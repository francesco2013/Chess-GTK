"""Christmas Edition artwork for the desktop (Cairo/Pillow) build.

Everything here is painted through the neutral :class:`Canvas`, so the exact
same scene appears in GTK and in the offline previews.  The module holds the
festive layer only: the base piece silhouettes stay in ``art.py`` and the
layout/geometry stays in ``ui.py``.

Pieces get one or two hand-drawn accessories each — snowmen pawns, present
rooks, reindeer knights, tree bishops, angel queens and a Santa king.  The
board becomes frost-and-holly, the frame gets a wreath and warm fairy lights,
and the room outside becomes a snowy midnight village.
"""
from __future__ import annotations

import math

from .art import E, RR
from .themes import THEME

# ---------------------------------------------------------------- palette ---
RED = "#D33A35"
RED_DARK = "#8E1F24"
RED_LIGHT = "#F15B50"
GOLD = "#F2C14E"
GOLD_LIGHT = "#FFE7A3"
GOLD_DARK = "#9A6C18"
FUR = "#FFFCF4"
FUR_SHADE = "#D9E6EE"
GREEN = "#1F7048"
GREEN_DARK = "#124A31"
GREEN_LIGHT = "#3FA56C"
CARROT = "#F08A24"
CARROT_DARK = "#9E4F12"
COAL = "#1A1A20"
TWIG = "#8A5A32"
TWIG_LIGHT = "#B58253"
BERRY = "#D62D35"
BULBS = ("#FF4A3D", "#FFD166", "#54D18C", "#77BDFF")


# --------------------------------------------------------------- helpers ---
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


def _star(cx: float, cy: float, radius: float, inner: float = 0.44) -> list:
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = radius if i % 2 == 0 else radius * inner
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return [("M", *pts[0])] + [("L", *p) for p in pts[1:]] + [("Z",)]


def _snowflake(cx: float, cy: float, radius: float, arms: int = 6) -> list:
    """Six-armed flake as separate strokes (one command list per ray)."""
    out = []
    for i in range(arms):
        a = i * math.tau / arms
        ex, ey = cx + math.cos(a) * radius, cy + math.sin(a) * radius
        out.append([("M", cx, cy), ("L", ex, ey)])
        for f, side in ((0.55, 1), (0.55, -1)):
            bx, by = cx + math.cos(a) * radius * f, cy + math.sin(a) * radius * f
            ba = a + side * 0.75
            out.append([("M", bx, by),
                        ("L", bx + math.cos(ba) * radius * 0.34,
                         by + math.sin(ba) * radius * 0.34)])
    return out


def _bulb(cv, x: float, y: float, r: float, color: str, alpha: float = 1.0):
    cv.grad_box = (x - r * 4, y - r * 4, x + r * 4, y + r * 4)
    cv.fill(E(x, y, r * 4.0, r * 4.0),
            ("rad", (0.5, 0.5), 0.5,
             [(0.0, color, 0.42 * alpha), (0.45, color, 0.14 * alpha),
              (1.0, color, 0.0)], (0.5, 0.5)))
    cv.fill(E(x, y, r, r), ("rad", (0.36, 0.30), 0.72,
                           [(0.0, "#FFFFFF", 0.95), (0.35, color, 1.0),
                            (1.0, color, 0.88)], (0.36, 0.30)))


def _leaf(cv, cx, cy, rx, ry, fill=GREEN, alpha=1.0):
    cv.fill(E(cx, cy, rx, ry), ("solid", fill, alpha))
    cv.stroke(E(cx, cy, rx, ry), "#0C3926", max(0.7, rx * 0.09), alpha=0.65)


def _holly_sprig(cv, cx, cy, scale=1.0):
    """Three leaves + three berries, used on the frame and sidebar."""
    s = scale
    for dx, dy, rx, ry, ang in ((-10, 0, 9.0, 3.2, -32), (0, 3, 9.6, 3.4, 0),
                                (11, -1, 8.4, 3.1, 34)):
        path = []
        a = math.radians(ang)
        ca, sa = math.cos(a), math.sin(a)
        # leaf as a lens-like 4-point bezier, rotated about its centre
        local = [("M", -rx, 0), ("C", -rx * 0.5, -ry * 1.9, rx * 0.5, -ry * 1.9, rx, 0),
                 ("C", rx * 0.5, ry * 1.9, -rx * 0.5, ry * 1.9, -rx, 0), ("Z",)]
        for c in local:
            if c[0] == "Z":
                path.append(("Z",))
            else:
                vals = c[1:]
                pts = []
                ox, oy = cx + dx * s, cy + dy * s
                for i in range(0, len(vals), 2):
                    px = vals[i] * ca - vals[i + 1] * sa + ox
                    py = vals[i] * sa + vals[i + 1] * ca + oy
                    pts.extend((px, py))
                path.append((c[0],) + tuple(pts))
        cv.fill(path, ("solid", GREEN, 0.95))
        cv.stroke(path, "#0B2C1D", 0.8, alpha=0.65)
        # centre vein
        cv.line(cx + dx * s - ca * rx * 0.7, cy + dy * s - sa * rx * 0.7,
                cx + dx * s + ca * rx * 0.7, cy + dy * s + sa * rx * 0.7,
                "#0B2C1D", 0.7, 0.5)
    for bx, by in ((-3, 2), (4, 5), (2, 10)):
        cv.fill(E(cx + bx * s, cy + by * s, 3.0 * s, 3.0 * s),
                ("rad", (0.35, 0.3), 0.7,
                 [(0.0, "#FF7A72", 1.0), (0.55, BERRY, 1.0), (1.0, "#8F111A", 1.0)],
                 (0.35, 0.3)))
        cv.stroke(E(cx + bx * s, cy + by * s, 3.0 * s, 3.0 * s), "#5E0D12", 0.5, alpha=0.6)


# ------------------------------------------------------------ piece art ----
def paint_piece_accents(cv, letter: str, x: float, y: float, size: float,
                        lift: float, alpha: float):
    """Draw the Christmas costume for ``letter`` on top of the base piece."""
    s = size / 100.0

    def tf(px, py):
        return (x + px * s, y + py * s - lift)

    def fill(cmds, color, a=1.0):
        cv.fill(_xf(cmds, tf), ("solid", color, a * alpha), 1.0)

    def grad(cmds, color_a, color_b, a=1.0):
        cv.grad_box = (x, y - lift, x + size, y - lift + size)
        cv.fill(_xf(cmds, tf), ("lin", (0.1, 0.0), (0.6, 1.0),
                                [(0.0, color_a, a * alpha), (1.0, color_b, a * alpha)]), 1.0)

    def line(cmds, color, width, a=1.0):
        cv.stroke(_xf(cmds, tf), color, max(0.55, width * s), alpha=a * alpha, closed=False)

    upper = letter.upper()

    if upper == "P":
        # ---- snowman pawn: twig arms, coal buttons, scarf, face, Santa hat
        for side in (-1, 1):
            sx = 50 + side * 9.0
            ex = 50 + side * 26.0
            ey = 62.0 if side < 0 else 61.0
            for cmds, w in (
                ([("M", sx, 70.0), ("C", sx + side * 5.0, 68.2,
                                    ex - side * 8.0, ey + 2.4, ex, ey)], 2.0),
                ([("M", sx + side * 8.5, 68.0), ("L", sx + side * 13.5, 61.0)], 1.5),
                ([("M", sx + side * 9.0, 68.2), ("L", sx + side * 15.0, 72.6)], 1.4),
            ):
                line(cmds, "#5C3A1D", w + 1.2, 0.95)
                line(cmds, TWIG_LIGHT, w * 0.55, 0.95)
        for by in (61.3, 69.8, 78.2):
            fill(E(50, by, 1.85, 1.85), COAL)
            fill(E(49.3, by - 0.6, 0.55, 0.55), "#6F7079", 0.7)
        # scarf band and hanging tail
        grad([("M", 37.6, 45.5), ("C", 41.0, 47.0, 59.0, 47.0, 62.4, 45.5),
              ("L", 62.4, 50.6), ("C", 58.4, 52.6, 41.6, 52.6, 37.6, 50.6), ("Z",)],
             RED_LIGHT, RED, 1.0)
        grad([("M", 40.4, 49.4), ("L", 35.2, 66.0), ("L", 42.6, 64.9),
              ("L", 45.0, 50.2), ("Z",)], RED_LIGHT, RED, 1.0)
        line([("M", 36.4, 58.3), ("L", 43.0, 57.2)], FUR, 1.3, 0.9)
        line([("M", 35.6, 62.7), ("L", 42.6, 61.6)], FUR, 1.3, 0.9)
        line([("M", 38.6, 48.4), ("C", 43.0, 50.0, 57.0, 50.0, 61.4, 48.4)],
             "#FFC9C0", 0.8, 0.75)
        # coal eyes + carrot nose + smile
        for ex in (43.8, 56.2):
            fill(E(ex, 32.0, 1.95, 2.15), COAL)
            fill(E(ex - 0.55, 31.25, 0.62, 0.62), "#7C7D86", 0.85)
        nose = [("M", 50.0, 32.1), ("L", 62.2, 35.9), ("L", 50.2, 37.6), ("Z",)]
        fill(nose, CARROT_DARK)
        fill([("M", 50.0, 32.4), ("L", 61.2, 35.9), ("L", 50.2, 37.05), ("Z",)], CARROT)
        line([("M", 52.0, 33.5), ("L", 59.6, 35.6)], "#FFC27D", 0.9, 0.8)
        for mx, my in ((44.5, 40.1), (47.0, 42.0), (50.0, 42.7),
                       (53.0, 42.0), (55.5, 40.1)):
            fill(E(mx, my, 0.85, 0.85), COAL, 0.95)
        # Santa hat: cone, fluffy brim, pom-pom
        grad([("M", 35.8, 22.2), ("C", 39.0, 13.0, 52.8, 7.8, 66.6, 6.0),
              ("C", 61.8, 10.8, 61.2, 17.0, 64.8, 23.4), ("Z",)],
             RED_LIGHT, RED, 1.0)
        line([("M", 39.8, 18.6), ("C", 45.4, 12.2, 55.2, 9.4, 63.8, 8.0)],
             "#FF8C82", 1.1, 0.45)
        grad(E(50.0, 23.4, 18.8, 4.5), FUR, "#E4EEF4", 1.0)
        cv.grad_box = (x, y - lift, x + size, y - lift + size)
        for fx in (39.5, 47.0, 54.5, 60.5):
            fill(E(fx, 24.9, 1.1, 0.6), FUR_SHADE, 0.7)
        fill(E(67.6, 5.4, 4.7, 4.7), FUR)
        fill(E(66.5, 4.4, 2.4, 2.4), "#FFFFFF", 0.75)
        line([("M", 36.0, 24.5), ("C", 42.0, 25.4, 58.0, 25.4, 64.0, 24.5)],
             "#AFC7D6", 0.8, 0.65)
        fill(_star(50.0, 22.4, 2.1), GOLD_LIGHT, 0.95)

    elif upper == "R":
        # ---- gift-box rook: snow caps, wrap ribbons, big red bow
        for cx, cy, rx, ry in ((39.0, 43.0, 5.0, 2.6), (50.0, 42.2, 6.0, 2.9),
                               (61.0, 43.0, 5.0, 2.6), (45.0, 44.4, 3.4, 1.8),
                               (55.0, 44.4, 3.4, 1.8)):
            fill(E(cx, cy, rx, ry), FUR)
            fill(E(cx, cy + ry * 0.45, rx * 0.9, ry * 0.45), FUR_SHADE, 0.65)
        grad([("M", 44.9, 44.4), ("L", 55.1, 44.4), ("L", 55.1, 83.4),
              ("C", 52.0, 85.0, 48.0, 85.0, 44.9, 83.4), ("Z",)], RED_LIGHT, RED)
        for gx in (47.3, 52.7):
            line([("M", gx, 46.0), ("L", gx, 82.2)], GOLD_LIGHT, 0.8, 0.6)
        fill(RR(37.8, 66.5, 24.4, 5.6, 2.2), RED)
        line([("M", 41.0, 67.6), ("L", 59.0, 67.6)], GOLD_LIGHT, 0.75, 0.6)
        line([("M", 41.0, 70.8), ("L", 59.0, 70.8)], RED_DARK, 0.9, 0.65)
        # bow loops and tails above the tower
        for cx in (41.4, 58.6):
            grad(E(cx, 35.4, 8.8, 5.9), RED_LIGHT, RED)
            fill(E(cx, 35.4, 4.2, 2.7), "#A82127", 0.55)
            line([("M", cx, 35.4), ("C", cx + (cx - 50) * 0.18, 32.8,
                                      cx + (cx - 50) * 0.45, 32.2,
                                      cx + (cx - 50) * 0.62, 33.0)],
                 "#FFC1B8", 0.9, 0.7)
        fill([("M", 50, 37.2), ("L", 42.4, 46.8), ("L", 47.3, 46.4), ("Z",)],
             RED_DARK, 0.95)
        fill([("M", 50, 37.2), ("L", 57.6, 46.8), ("L", 52.7, 46.4), ("Z",)],
             RED_DARK, 0.95)
        fill(E(50, 36.9, 4.2, 4.7), "#A81F26")
        fill(E(49.0, 35.7, 1.5, 1.5), "#FF8278", 0.65)
        fill(E(50, 48.8, 1.5, 1.5), GOLD, 0.95)

    elif upper == "N":
        # ---- reindeer knight: branching antlers, bright nose, jingle bell
        for cmds, w in (
            ([("M", 50.6, 9.0), ("C", 47.0, 5.8, 44.8, 4.2, 42.2, 1.4)], 2.2),
            ([("M", 47.6, 6.0), ("C", 44.8, 5.2, 42.8, 5.0, 39.6, 5.4)], 1.6),
            ([("M", 49.0, 6.8), ("C", 48.1, 4.2, 46.6, 2.2, 44.2, 0.9)], 1.5),
            ([("M", 58.4, 8.2), ("C", 60.9, 5.4, 63.2, 3.2, 65.8, 1.0)], 2.2),
            ([("M", 61.4, 5.2), ("C", 63.6, 5.2, 65.6, 5.5, 68.1, 6.1)], 1.6),
            ([("M", 60.0, 6.2), ("C", 61.6, 3.7, 63.4, 2.3, 65.9, 1.9)], 1.5),
        ):
            line(cmds, "#5C3A1D", w + 1.3, 0.9)
            line(cmds, "#D2A367", w * 0.62, 1.0)
        # collar and brass bell
        line([("M", 42.4, 63.8), ("C", 45.0, 69.6, 55.4, 69.6, 60.8, 63.6)],
             "#5C1118", 4.2, 0.9)
        line([("M", 42.4, 63.8), ("C", 45.0, 69.6, 55.4, 69.6, 60.8, 63.6)],
             RED, 2.8, 1.0)
        fill(E(52.4, 70.7, 3.6, 3.6), "#8F6516")
        fill(E(52.4, 70.3, 3.1, 3.1), GOLD)
        fill(E(51.4, 69.0, 1.0, 1.0), GOLD_LIGHT, 0.9)
        line([("M", 52.4, 73.2), ("L", 52.4, 75.3)], GOLD_DARK, 0.9, 0.9)
        fill(E(52.4, 75.8, 1.1, 1.1), GOLD_LIGHT, 0.9)
        # Rudolph's nose right on the muzzle tip
        fill(E(20.0, 36.3, 3.7, 3.4), "#7C1016")
        fill(E(20.0, 36.0, 3.2, 2.9), "#F03936")
        fill(E(18.9, 35.0, 1.1, 1.0), "#FFD2CB", 0.9)
        line([("M", 41.0, 72.5), ("C", 44.5, 75.2, 50.0, 76.2, 54.0, 74.8)],
             GREEN_DARK, 1.0, 0.0)

    elif upper == "B":
        # ---- Christmas-tree bishop: green mitre, baubles, gold star
        grad([("M", 50.0, 13.2), ("C", 61.0, 23.5, 64.4, 33.0, 61.2, 43.3),
              ("C", 59.0, 50.2, 41.0, 50.2, 38.8, 43.3),
              ("C", 35.6, 33.0, 39.0, 23.5, 50.0, 13.2), ("Z",)],
             "#2F9A65", "#0F5738", 0.86)
        line([("M", 45.2, 20.2), ("C", 41.0, 28.0, 39.4, 38.0, 42.8, 45.0)],
             "#8BE0B0", 1.0, 0.35)
        line([("M", 40.0, 33.0), ("C", 44.6, 37.0, 55.4, 37.0, 60.0, 32.0)],
             GOLD_LIGHT, 1.35, 0.86)
        for cx, cy, col in ((43.2, 26.8, "#FF5B4D"), (56.8, 28.8, GOLD_LIGHT),
                            (49.8, 23.2, "#8FCBFF"), (47.1, 38.2, "#FF5B4D"),
                            (53.3, 43.3, GOLD_LIGHT), (57.2, 38.5, "#8FCBFF")):
            fill(E(cx, cy, 2.2, 2.2), "#5B0F14" if col != GOLD_LIGHT else "#8D6A1D", 0.85)
            fill(E(cx, cy, 1.8, 1.8), col)
            fill(E(cx - 0.6, cy - 0.7, 0.55, 0.55), "#FFFFFF", 0.8)
        fill(E(50.0, 9.4, 2.6, 2.6), "#8D6A1D")
        fill(E(50.0, 9.0, 2.1, 2.1), GOLD, 0.8)
        fill(_star(50.0, 4.7, 5.6), "#8E6114")
        fill(_star(50.0, 4.4, 4.8), GOLD)
        fill(_star(50.0, 4.0, 2.4), GOLD_LIGHT, 0.95)
        _leaf(cv, x + 50 * s, y + 45.2 * s - lift, 5.4 * s, 2.0 * s, GREEN_DARK)
        _leaf(cv, x + 56 * s, y + 45.6 * s - lift, 5.0 * s, 1.9 * s, GREEN)
        fill(E(x + 51.0 * s, y + 47.0 * s - lift, 1.4 * s, 1.4 * s), BERRY)
        fill(E(x + 53.4 * s, y + 47.4 * s - lift, 1.2 * s, 1.2 * s), BERRY)

    elif upper == "Q":
        # ---- Christmas angel queen: radiant halo and holly crown
        cv.grad_box = (x, y - lift, x + size, y - lift + size)
        for rr_, wdt, a in ((15.6, 2.5, 0.95), (15.6, 1.0, 0.45)):
            cv.stroke(_xf(E(50.0, 8.4, rr_, 4.3), tf), GOLD if a > 0.7 else GOLD_LIGHT,
                      wdt * s, alpha=a * alpha)
        for i in range(7):
            a = -math.pi * 0.92 + i * math.pi * 0.14
            hx, hy = 50.0 + math.cos(a) * 15.6, 8.4 + math.sin(a) * 4.3
            fill(E(hx, hy, 1.0, 1.0), GOLD_LIGHT, 0.9)
        # holly leaves and berries across the crown base
        _leaf(cv, x + 43.0 * s, y + 46.4 * s - lift, 5.6 * s, 2.1 * s, GREEN_DARK)
        _leaf(cv, x + 57.0 * s, y + 46.4 * s - lift, 5.6 * s, 2.1 * s, GREEN)
        _leaf(cv, x + 50.0 * s, y + 44.9 * s - lift, 4.6 * s, 1.8 * s, GREEN_DARK)
        for bx, by in ((47.0, 47.2), (50.2, 47.8), (53.4, 47.2)):
            fill(E(x + bx * s, y + by * s - lift, 1.5 * s, 1.5 * s), BERRY)
            fill(E(x + (bx - 0.4) * s, y + (by - 0.5) * s - lift, 0.5 * s, 0.5 * s),
                 "#FFAAA4", 0.8)
        # a warm ribbon at the waist and tiny stars in the crown
        line([("M", 34.8, 49.0), ("C", 40.0, 51.0, 60.0, 51.0, 65.2, 49.0)],
             RED_DARK, 2.2, 0.8)
        line([("M", 34.8, 49.0), ("C", 40.0, 51.0, 60.0, 51.0, 65.2, 49.0)],
             RED, 1.3, 0.9)
        for cx, cy, r in ((43.4, 28.2, 1.7), (50.0, 26.0, 2.1), (56.6, 28.2, 1.7)):
            fill(_star(cx, cy, r), GOLD_LIGHT, 0.9)

    elif upper == "K":
        # ---- Santa king: hat, fluffy brim, beard
        grad([("M", 35.0, 20.6), ("C", 37.8, 11.5, 52.2, 6.0, 68.2, 3.2),
              ("C", 63.2, 8.8, 63.0, 15.6, 65.0, 22.0), ("Z",)],
             RED_LIGHT, RED, 1.0)
        line([("M", 38.8, 17.3), ("C", 44.8, 10.6, 55.5, 7.7, 65.0, 5.3)],
             "#FF948A", 1.2, 0.42)
        # white fur brim over the crown
        grad(E(50.0, 20.2, 18.2, 4.2), FUR, "#E2EDF4", 1.0)
        for fx in (39.0, 46.8, 54.4, 61.2):
            fill(E(fx, 21.6, 1.1, 0.58), FUR_SHADE, 0.7)
        line([("M", 34.8, 22.2), ("C", 41.5, 23.5, 58.5, 23.5, 65.2, 22.2)],
             "#AFC7D6", 0.8, 0.65)
        fill(E(69.0, 2.6, 4.7, 4.7), FUR)
        fill(E(67.8, 1.5, 2.3, 2.3), "#FFFFFF", 0.8)
        # full Santa beard with a scalloped edge
        grad([("M", 36.4, 34.4), ("C", 34.4, 42.0, 35.6, 49.0, 39.4, 53.2),
              ("C", 41.4, 55.2, 44.2, 57.0, 46.2, 56.0),
              ("C", 48.0, 58.4, 52.0, 58.4, 53.8, 56.0),
              ("C", 55.8, 57.0, 58.6, 55.2, 60.6, 53.2),
              ("C", 64.4, 49.0, 65.6, 42.0, 63.6, 34.4),
              ("C", 59.0, 39.4, 41.0, 39.4, 36.4, 34.4), ("Z",)],
             FUR, "#DCE9F2", 1.0)
        for bx, by, bw in ((43.5, 48.0, 4.5), (50.0, 51.2, 5.2), (56.5, 48.0, 4.5)):
            line([("M", bx - bw, by), ("C", bx - bw * 0.4, by + 2.4,
                                        bx + bw * 0.4, by + 2.4, bx + bw, by)],
                 "#B9D2E0", 0.8, 0.65)
        # small holly sprig pinned to the hat
        _leaf(cv, x + 43.0 * s, y + 17.2 * s - lift, 4.6 * s, 1.8 * s, GREEN_DARK)
        _leaf(cv, x + 47.2 * s, y + 16.5 * s - lift, 4.6 * s, 1.8 * s, GREEN)
        fill(E(x + 45.2 * s, y + 18.7 * s - lift, 1.5 * s, 1.5 * s), BERRY)
        fill(E(x + 46.7 * s, y + 17.8 * s - lift, 1.2 * s, 1.2 * s), BERRY)


# ------------------------------------------------------------- board art ----
def decorate_board(cv, L: dict) -> None:
    """Tiny frost stars and snowflakes in the corners of each square."""
    bx, by, board, _ = L["board"]
    sq = L["sq"]
    for r in range(8):
        for f in range(8):
            x, y = bx + f * sq, by + r * sq
            dark = (f + r) % 2 == 1
            if dark:
                flake = _snowflake(x + sq * 0.17, y + sq * 0.18, sq * 0.095)
                for arm in flake:
                    cv.stroke(arm, "#D6F2E6", max(0.55, sq * 0.014), alpha=0.20,
                              closed=False)
            else:
                for i in range(6):
                    a = -math.pi / 2 + i * math.pi / 3
                    cx = x + sq * 0.84 + math.cos(a) * sq * 0.08
                    cy = y + sq * 0.18 + math.sin(a) * sq * 0.08
                    cv.stroke([("M", cx, cy), ("L", cx + math.cos(a) * sq * 0.05,
                                               cy + math.sin(a) * sq * 0.05)],
                              "#C7A44B", max(0.5, sq * 0.011), alpha=0.28,
                              closed=False)


def decorate_frame(cv, L: dict) -> None:
    """Snow, a fir wreath and warm fairy lights on the board frame."""
    fx, fy, fw, fh = L["frame"]
    fwp = L["frame_w"]

    # a soft cap of snow along the top rail
    for i in range(11):
        t = (i + 0.5) / 11
        x = fx + fw * t
        rx = fwp * (0.42 + 0.10 * math.sin(i * 1.7))
        cy = fy + fwp * (0.17 + 0.05 * math.cos(i * 2.1))
        cv.fill(E(x, cy, rx, fwp * 0.26), ("solid", "#FFFFFF", 0.92))
        cv.fill(E(x, cy + fwp * 0.14, rx * 0.88, fwp * 0.15),
                ("solid", "#BBD7E7", 0.55))

    # the wreath sits at the centre of the top rail, slightly proud of the
    # frame but kept below the window edge (there are only ~18 px above it)
    wx, wy = fx + fw / 2, fy + fwp * 0.25
    wr = max(9.0, fwp * 0.72)
    if fwp >= 11:
        cv.stroke(E(wx, wy, wr, wr), "#0B3021", wr * 0.42, alpha=0.95)
        cv.stroke(E(wx, wy, wr, wr), GREEN, wr * 0.32, alpha=0.95)
        cv.stroke(E(wx - wr * 0.05, wy - wr * 0.06, wr * 0.93, wr * 0.93),
                  "#4AA870", wr * 0.13, alpha=0.40)
        # little berries and snow dust around the ring
        for i in range(11):
            a = i * math.tau / 11 + 0.3
            bx = wx + math.cos(a) * wr
            by = wy + math.sin(a) * wr
            cv.fill(E(bx, by, wr * 0.11, wr * 0.11), ("solid", BERRY, 0.95))
            cv.fill(E(bx - wr * 0.035, by - wr * 0.04, wr * 0.04, wr * 0.04),
                    ("solid", "#FFB0AA", 0.85))
            if i % 3 == 0:
                cv.fill(E(wx + math.cos(a + 0.32) * wr, wy + math.sin(a + 0.32) * wr,
                          wr * 0.22, wr * 0.10), ("solid", FUR, 0.9))
        # red bow at the top of the wreath
        for sgn in (-1, 1):
            cv.fill(E(wx + sgn * wr * 0.42, wy - wr * 1.02, wr * 0.34, wr * 0.22),
                    ("solid", RED, 0.98))
            cv.stroke(E(wx + sgn * wr * 0.42, wy - wr * 1.02, wr * 0.34, wr * 0.22),
                      RED_DARK, max(0.6, wr * 0.04), alpha=0.8)
        cv.fill(E(wx, wy - wr * 1.02, wr * 0.16, wr * 0.17),
                ("solid", RED_DARK, 0.98))
        for sgn in (-1, 1):
            cv.fill([("M", wx, wy - wr * 0.88),
                     ("L", wx + sgn * wr * 0.38, wy - wr * 0.32),
                     ("L", wx + sgn * wr * 0.17, wy - wr * 0.38), ("Z",)],
                    ("solid", RED, 0.94))

    # fairy lights strung across the top rail
    n = 13
    x0, x1 = fx + fwp * 1.1, fx + fw - fwp * 1.1
    y = fy + fwp * 0.58
    wire = []
    for i in range(n + 1):
        t = i / n
        wx_ = x0 + (x1 - x0) * t
        wy_ = y + math.sin(math.pi * t) * fwp * 0.16
        wire.append((wx_, wy_))
    for i in range(n):
        cv.stroke([("M", wire[i][0], wire[i][1]), ("L", wire[i + 1][0], wire[i + 1][1])],
                  "#0A2016", max(0.8, fwp * 0.055), alpha=0.95, closed=False)
    for i in range(n):
        t = (i + 0.5) / n
        bx = x0 + (x1 - x0) * t
        by = y + math.sin(math.pi * t) * fwp * 0.16 + fwp * 0.15
        _bulb(cv, bx, by, max(1.8, fwp * 0.19), BULBS[i % len(BULBS)], 0.95)

    # holly sprigs tucked into the two top corners
    _holly_sprig(cv, fx + fwp * 0.72, fy + fwp * 0.62, max(0.38, fwp / 52.0))
    _holly_sprig(cv, fx + fw - fwp * 0.72, fy + fwp * 0.62, max(0.38, fwp / 52.0))


# ---------------------------------------------------------- backdrop art ----
def _starfield(cv, w, h, count=130):
    for i in range(count):
        seed = (i * 2654435761 + 12345) & 0xFFFFFFFF
        x = (seed % 10007) / 10007.0 * w
        y = ((seed >> 13) % 10007) / 10007.0 * h * 0.80
        r = 0.55 + ((seed >> 7) % 9) / 10.0
        a = 0.16 + ((seed >> 21) % 55) / 100.0
        cv.fill(E(x, y, r, r), ("solid", "#FFF7E3", a))


def paint_backdrop(cv, w: int, h: int, L: dict) -> None:
    """A snowy midnight sky, moon, hills and a line of fir trees."""
    cv.grad_box = (0, 0, w, h)
    cv.fill([("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)],
            ("lin", (0.1, 0.0), (0.7, 1.0),
             [(0.0, THEME["bg_top"], 1.0), (0.48, THEME["backdrop_mid"], 1.0),
              (1.0, THEME["bg_bot"], 1.0)]))
    # cool aurora washes
    for cx, cy, rr, col, a in ((0.16, 0.10, 0.75, "#2D8A78", 0.16),
                               (0.82, 0.05, 0.68, "#3F6FB8", 0.13)):
        cv.fill([("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)],
                ("rad", (cx, cy), rr, [(0.0, col, a), (0.55, col, a * 0.25),
                                       (1.0, col, 0.0)], (cx, cy)))
    _starfield(cv, w, h)

    # the moon, tucked behind the top rail
    mx, my = w * 0.115, h * 0.115
    mr = min(w, h) * 0.062
    cv.fill(E(mx, my, mr * 3.6, mr * 3.6),
            ("rad", (0.5, 0.5), 0.5,
             [(0.0, "#FFF2C2", 0.20), (0.45, "#FFE8A8", 0.08), (1.0, "#FFE8A8", 0.0)],
             (0.5, 0.5)))
    cv.fill(E(mx, my, mr, mr), ("rad", (0.36, 0.30), 0.92,
                                [(0.0, "#FFF9DE", 1.0), (0.65, "#F8E8B7", 1.0),
                                 (1.0, "#D9C17F", 1.0)], (0.36, 0.30)))
    for dx, dy, rr in ((-0.33, -0.18, 0.20), (0.25, 0.30, 0.13), (0.05, -0.38, 0.11)):
        cv.fill(E(mx + dx * mr, my + dy * mr, rr * mr, rr * mr),
                ("solid", "#CDB071", 0.42))

    # distant snow hills
    cv.grad_box = (0, 0, w, h)
    cv.fill([("M", 0, h * 0.83), ("C", w * 0.22, h * 0.74, w * 0.36, h * 0.86,
                                   w * 0.55, h * 0.80),
             ("C", w * 0.74, h * 0.73, w * 0.86, h * 0.84, w, h * 0.78),
             ("L", w, h), ("L", 0, h), ("Z",)],
            ("lin", (0, 0), (0, 1),
             [(0.0, "#173650", 1.0), (1.0, "#0A1A2B", 1.0)]))
    cv.fill([("M", 0, h * 0.92), ("C", w * 0.20, h * 0.84, w * 0.42, h * 0.94,
                                   w * 0.64, h * 0.87),
             ("C", w * 0.80, h * 0.82, w * 0.92, h * 0.90, w, h * 0.86),
             ("L", w, h), ("L", 0, h), ("Z",)],
            ("lin", (0, 0), (0, 1),
             [(0.0, "#2A5874", 1.0), (1.0, "#0E2336", 1.0)]))
    # snow crests
    cv.stroke([("M", 0, h * 0.83), ("C", w * 0.22, h * 0.74, w * 0.36, h * 0.86,
                                     w * 0.55, h * 0.80),
               ("C", w * 0.74, h * 0.73, w * 0.86, h * 0.84, w, h * 0.78)],
              "#CDE5F4", 1.6, alpha=0.35, closed=False)
    cv.stroke([("M", 0, h * 0.92), ("C", w * 0.20, h * 0.84, w * 0.42, h * 0.94,
                                     w * 0.64, h * 0.87),
               ("C", w * 0.80, h * 0.82, w * 0.92, h * 0.90, w, h * 0.86)],
              "#E8F6FF", 1.6, alpha=0.45, closed=False)

    # a row of fir silhouettes along the lower edges
    for i, (t, tall, shade) in enumerate(((0.02, 0.17, "#06141F"), (0.055, 0.22, "#0A1E2B"),
                                          (0.94, 0.20, "#06141F"), (0.975, 0.15, "#0A1E2B"))):
        x = w * t
        base = h * (0.955 - 0.012 * (i % 2))
        hgt = h * tall
        wid = hgt * 0.34
        for tier in range(3):
            ty = base - hgt * (0.35 + tier * 0.20)
            tw = wid * (1.0 - tier * 0.22)
            cv.fill([("M", x, ty - hgt * 0.30), ("L", x + tw, ty), ("L", x - tw, ty), ("Z",)],
                    ("solid", shade, 1.0))
            cv.fill([("M", x, ty - hgt * 0.30), ("L", x + tw * 0.95, ty),
                     ("L", x + tw * 0.10, ty - hgt * 0.025), ("Z",)],
                    ("solid", "#DDEFFA", 0.22))
        cv.fill(RR(x - wid * 0.07, base - hgt * 0.16, wid * 0.14, hgt * 0.15, 1.5),
                ("solid", "#04101A", 1.0))

    # a little distant village glow on the right horizon
    cv.fill(E(w * 0.88, h * 0.80, w * 0.15, h * 0.075),
            ("rad", (0.5, 0.5), 0.5,
             [(0.0, "#FFC66B", 0.22), (0.5, "#FFB44E", 0.06), (1.0, "#FFB44E", 0.0)],
             (0.5, 0.5)))
    for i in range(5):
        hx = w * (0.815 + i * 0.025)
        hy = h * (0.815 + (i % 2) * 0.008)
        hw, hh = w * 0.012, h * 0.020
        cv.fill([("M", hx - hw, hy), ("L", hx + hw, hy), ("L", hx + hw, hy + hh),
                 ("L", hx - hw, hy + hh), ("Z",)], ("solid", "#0A1B29", 0.95))
        cv.fill([("M", hx - hw * 1.2, hy), ("L", hx, hy - hh * 0.8),
                 ("L", hx + hw * 1.2, hy), ("Z",)], ("solid", "#D9ECF7", 0.65))
        cv.fill(RR(hx - hw * 0.28, hy + hh * 0.35, hw * 0.50, hh * 0.34, 0.8),
                ("solid", "#FFC95E", 0.9))

    # gentle corner vignette
    cv.fill([("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)],
            ("rad", (0.5, 0.5), 1.28,
             [(0.0, "#000000", 0.0), (0.62, "#000000", 0.0), (1.0, "#000000", 0.30)],
             (0.5, 0.5)))


def draw_sidebar_decor(cv, L: dict) -> None:
    """Small wreath, snowflakes and stars around the sidebar chrome."""
    sx, sy, sw, sh = L["sidebar"]
    # a snowflake either side of the wordmark's rule
    for fx, fy, fr, a in ((sx + sw - 24, sy + 54, 8.0, 0.42),
                          (sx + sw - 58, sy + 29, 5.0, 0.28),
                          (sx + 168, sy + 20, 6.5, 0.22)):
        for arm in _snowflake(fx, fy, fr):
            cv.stroke(arm, "#D9F0FF", max(0.55, fr * 0.13), alpha=a, closed=False)
    # little holly sprig just past the wordmark
    _holly_sprig(cv, sx + 142, sy + 51, 0.50)
    # a gold star at the end of the rule
    cv.fill(_star(sx + sw - 4, sy + 24, 4.0), ("solid", GOLD_LIGHT, 0.75))
    # snow dust along the very bottom of the sidebar
    for i in range(9):
        x = sx + sw * (i + 0.5) / 9
        cv.fill(E(x, sy + sh - 15 - (i % 3) * 3, sw * 0.045, 2.0),
                ("solid", "#FFFFFF", 0.12))


# --------------------------------------------------------------- snowfall ----
def _flake(i: int) -> tuple[float, float, float, float, float, float, float]:
    seed = (i * 2246822519 + 0x9E3779B9) & 0xFFFFFFFF
    bx = (seed % 100000) / 100000.0
    by = ((seed >> 11) % 100000) / 100000.0
    size = 0.9 + ((seed >> 23) % 26) / 10.0
    speed = 0.22 + ((seed >> 5) % 32) / 36.0
    drift = 8.0 + ((seed >> 17) % 22)
    phase = ((seed >> 3) % 628) / 100.0
    alpha = 0.20 + ((seed >> 27) % 46) / 100.0
    return bx, by, size, speed, drift, phase, alpha


def draw_snowfall(cv, w: int, h: int, phase: float = 0.0, count: int = 64) -> None:
    """Soft foreground snow drifting down the whole window.

    ``phase`` advances by one on every snow timer tick.  Coordinates wrap, so
    the animation runs forever without allocating new state.
    """
    for i in range(count):
        bx, by, size, speed, drift, ph, alpha = _flake(i)
        y = ((by * (h + 30) + phase * speed * (0.65 + size * 0.22)) % (h + 30)) - 15
        x = bx * w + math.sin(phase * 0.018 * (0.5 + speed) + ph) * drift
        # a faint cold shadow gives the flakes depth on the pale board too
        if size > 2.4:
            cv.fill(E(x + 0.7, y + 0.8, size * 1.06, size * 1.06),
                    ("solid", "#1D3C52", alpha * 0.34))
        cv.fill(E(x, y, size, size), ("solid", "#FCFFFF", alpha))
        if size > 3.0 and i % 4 == 0:
            for arm in _snowflake(x, y, size * 1.3):
                cv.stroke(arm, "#FFFFFF", max(0.5, size * 0.22), alpha=alpha * 0.55,
                          closed=False)
