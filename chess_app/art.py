"""Piece geometry + palette.

Every piece is described in a 100x100 unit box (y grows downward, base sits at
y ~= 96).  A piece is a list of Part objects drawn back-to-front.  The geometry
is renderer-agnostic: `canvas.py` interprets the command list with either a
Cairo or a Pillow backend, so the design verified in preview is what GTK4 paints.

Path commands (a tiny portable subset of SVG):
    ('M', x, y) ('L', x, y) ('C', x1, y1, x2, y2, x, y) ('Z',)
"""
from __future__ import annotations

from dataclasses import dataclass

# --------------------------------------------------------------------------- #
#  Palette
# --------------------------------------------------------------------------- #
PALETTES = {
    "white": {
        "body": [(0.00, "#FFFFFC"), (0.16, "#FBF3E0"), (0.42, "#EFE0BE"),
                 (0.66, "#D8C29A"), (0.84, "#B9A077"), (0.94, "#9C845B"),
                 (1.00, "#7E6947")],
        "edge": "#6E5B3E",
        "spec": "#FFFFFF",
        "sheen": 0.55,
        "slot_factor": 0.34,
        "slot_stroke": "#2A2018",
    },
    "black": {
        "body": [(0.00, "#9A9A9C"), (0.14, "#63636A"), (0.40, "#3C3C42"),
                 (0.66, "#26262B"), (0.84, "#161619"), (0.94, "#0C0C0E"),
                 (1.00, "#050506")],
        "edge": "#030304",
        "spec": "#E4E1DA",
        "sheen": 0.42,
        "slot_factor": 1.55,
        "slot_stroke": "#CFCBC2",
    },
}

# lighting box shared by every piece, so light always falls the same way
LIGHT_BOX = (14.0, 4.0, 86.0, 98.0)


# --------------------------------------------------------------------------- #
#  Path helpers
# --------------------------------------------------------------------------- #
K = 0.5522847498307936


def E(cx: float, cy: float, rx: float, ry: float) -> list:
    """Ellipse as four cubic beziers."""
    kx, ky = rx * K, ry * K
    return [
        ("M", cx - rx, cy),
        ("C", cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry),
        ("C", cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy),
        ("C", cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry),
        ("C", cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy),
        ("Z",),
    ]


def RR(x: float, y: float, w: float, h: float, r: float) -> list:
    """Rounded rectangle."""
    if r <= 0:
        return [("M", x, y), ("L", x + w, y), ("L", x + w, y + h),
                ("L", x, y + h), ("Z",)]
    kr = r * (1 - K)
    return [
        ("M", x + r, y),
        ("L", x + w - r, y),
        ("C", x + w - kr, y, x + w, y + kr, x + w, y + r),
        ("L", x + w, y + h - r),
        ("C", x + w, y + h - kr, x + w - kr, y + h, x + w - r, y + h),
        ("L", x + r, y + h),
        ("C", x + kr, y + h, x, y + h - kr, x, y + h - r),
        ("L", x, y + r),
        ("C", x, y + kr, x + kr, y, x + r, y),
        ("Z",),
    ]


def P(*pts: tuple, close: bool = True) -> list:
    cmds = [("M", *pts[0])] + [("L", *p) for p in pts[1:]]
    if close:
        cmds.append(("Z",))
    return cmds


# --------------------------------------------------------------------------- #
#  Part
# --------------------------------------------------------------------------- #
@dataclass
class Part:
    cmds: list
    paint: tuple = ("body",)               # see canvas.resolve_paint
    stroke: tuple | None = ("edge", 0.9)   # (colour-key-or-hex, width)
    alpha: float = 1.0

    def bbox(self) -> tuple[float, float, float, float]:
        xs, ys = [], []
        for c in self.cmds:
            vals = c[1:]
            xs.extend(vals[0::2])
            ys.extend(vals[1::2])
        return min(xs), min(ys), max(xs), max(ys)


def disc(cx: float, cy: float, rx: float, ry: float, bevel: float = 1.6) -> list[Part]:
    """A turned disc: dark rim ellipse with a lit ellipse sunk on top of it."""
    parts = [Part(E(cx, cy, rx, ry), paint=("dark",), stroke=("edge", 0.8))]
    if rx - bevel > 0.5 and ry - bevel * 0.5 > 0.5:
        parts.append(Part(E(cx, cy - bevel * 0.45, rx - bevel, ry - bevel * 0.5),
                          paint=("body_lit",), stroke=None))
    return parts


# --------------------------------------------------------------------------- #
#  Pieces
# --------------------------------------------------------------------------- #
def _pawn() -> list[Part]:
    p: list[Part] = []
    p += disc(50, 92.0, 19.5, 5.6)
    p += disc(50, 85.0, 14.6, 4.0, bevel=1.2)
    p.append(Part([("M", 43.0, 84.0), ("C", 40.4, 76.0, 43.0, 68.4, 44.8, 62.6),
                   ("L", 55.2, 62.6), ("C", 57.0, 68.4, 59.6, 76.0, 57.0, 84.0), ("Z",)]))
    p += disc(50, 59.6, 10.2, 3.3, bevel=1.0)
    p.append(Part([("M", 46.2, 58.4), ("C", 46.2, 54.0, 46.8, 50.0, 47.6, 47.0),
                   ("L", 52.4, 47.0), ("C", 53.2, 50.0, 53.8, 54.0, 53.8, 58.4), ("Z",)],
                  stroke=None))
    p += disc(50, 45.4, 8.4, 2.5, bevel=0.8)
    p.append(Part(E(50, 33.4, 13.7, 13.7), stroke=("edge", 1.0)))
    return p


def _rook() -> list[Part]:
    p: list[Part] = []
    p += disc(50, 92.0, 21.0, 5.6)
    p += disc(50, 85.2, 16.4, 4.4, bevel=1.3)
    p.append(Part([("M", 38.0, 84.4), ("C", 38.6, 76.0, 40.0, 68.0, 40.6, 62.4),
                   ("L", 59.4, 62.4), ("C", 60.0, 68.0, 61.4, 76.0, 62.0, 84.4), ("Z",)]))
    p += disc(50, 62.0, 14.2, 3.6, bevel=1.2)
    p.append(Part(RR(34.2, 51.6, 31.6, 11.0, 2.4)))
    p.append(Part([("M", 34.6, 54.0), ("L", 34.6, 42.0), ("L", 43.0, 42.0),
                   ("L", 43.0, 49.2), ("L", 46.8, 49.2), ("L", 46.8, 42.0),
                   ("L", 53.2, 42.0), ("L", 53.2, 49.2), ("L", 57.0, 49.2),
                   ("L", 57.0, 42.0), ("L", 65.4, 42.0), ("L", 65.4, 54.0), ("Z",)],
                  stroke=("edge", 1.0)))
    return p


def _bishop() -> list[Part]:
    p: list[Part] = []
    p += disc(50, 92.0, 20.0, 5.6)
    p += disc(50, 85.2, 15.6, 4.2, bevel=1.2)
    p.append(Part([("M", 42.4, 84.4), ("C", 39.6, 76.0, 42.6, 68.0, 44.2, 62.0),
                   ("L", 55.8, 62.0), ("C", 57.4, 68.0, 60.4, 76.0, 57.6, 84.4), ("Z",)]))
    p += disc(50, 59.4, 11.4, 3.6, bevel=1.1)
    p += disc(50, 51.6, 7.4, 2.5, bevel=0.9)
    # mitre
    p.append(Part([("M", 50.0, 13.0), ("C", 61.0, 23.5, 64.6, 33.0, 61.4, 43.4),
                   ("C", 59.2, 50.4, 40.8, 50.4, 38.6, 43.4),
                   ("C", 35.4, 33.0, 39.0, 23.5, 50.0, 13.0), ("Z",)],
                  stroke=("edge", 1.0)))
    p.append(Part(E(50, 10.4, 4.4, 4.4), stroke=("edge", 0.9)))
    # the traditional bishop's cut
    p.append(Part([("M", 51.4, 20.4), ("L", 57.6, 29.6)], paint=("slot",),
                  stroke=("slot", 2.6)))
    return p


def _knight() -> list[Part]:
    """Horse head facing left: one carved silhouette + mane ridges."""
    p: list[Part] = []
    p += disc(50, 92.0, 21.0, 5.6)
    p += disc(50, 85.2, 16.6, 4.4, bevel=1.3)
    head = [
        ("M", 36.0, 88.4),
        ("C", 34.8, 78.0, 37.6, 68.6, 42.2, 62.0),   # chest / neck front
        ("C", 44.2, 57.2, 43.0, 51.4, 38.4, 48.0),   # throat
        ("C", 33.4, 45.0, 26.8, 44.2, 23.0, 42.6),   # jaw line to the muzzle
        ("C", 19.4, 41.2, 18.2, 37.8, 20.6, 35.2),   # muzzle tip
        ("C", 23.2, 32.6, 28.2, 34.2, 32.2, 32.6),   # top of muzzle
        ("C", 37.2, 30.6, 40.2, 26.8, 42.2, 21.6),   # bridge of the nose
        ("C", 44.2, 16.0, 46.0, 12.0, 48.4, 9.2),    # face up to the poll
        ("C", 49.6, 12.6, 50.6, 13.4, 51.8, 13.4),   # notch in front of the ear
        ("C", 53.2, 10.2, 54.8, 7.4, 56.8, 5.8),     # ear tip
        ("C", 58.6, 8.6, 59.4, 12.4, 60.2, 16.4),    # back of the ear
        ("C", 63.4, 19.8, 66.8, 24.6, 68.8, 30.4),   # crest
        ("C", 71.0, 37.6, 71.0, 46.4, 68.6, 55.4),   # back of the head
        ("C", 66.2, 64.4, 63.8, 74.4, 63.4, 88.4),   # mane down the neck
        ("Z",),
    ]
    p.append(Part(head, stroke=("edge", 1.1)))
    # mane: carved ridges hugging the back edge of the neck
    for x0, y0, x1, y1 in ((70.8, 39.4, 65.8, 47.0), (68.8, 49.4, 63.8, 57.0),
                           (66.6, 59.4, 61.8, 67.0)):
        p.append(Part([("M", x0, y0), ("C", x0 - 1.4, y0 + 2.6, x1 + 0.8, y1 - 2.2, x1, y1)],
                      paint=None, stroke=("slot", 1.6)))
    # eye, nostril, mouth
    p.append(Part(E(38.6, 29.4, 1.9, 2.3), paint=("slot",), stroke=None))
    p.append(Part(E(24.8, 38.6, 1.4, 1.0), paint=("slot",), stroke=None))
    p.append(Part([("M", 21.8, 41.0), ("C", 24.6, 41.6, 27.4, 42.0, 30.0, 42.8)],
                  paint=None, stroke=("slot", 1.1)))
    return p


def _queen() -> list[Part]:
    p: list[Part] = []
    p += disc(50, 92.0, 21.6, 5.8)
    p += disc(50, 85.2, 17.0, 4.6, bevel=1.3)
    p.append(Part([("M", 37.0, 84.4), ("C", 34.0, 74.0, 38.4, 66.0, 41.6, 60.0),
                   ("L", 58.4, 60.0), ("C", 61.6, 66.0, 66.0, 74.0, 63.0, 84.4), ("Z",)]))
    p += disc(50, 57.4, 13.6, 4.2, bevel=1.2)
    p.append(Part(RR(34.6, 46.4, 30.8, 10.4, 2.2)))
    crown = [("M", 34.0, 48.0), ("L", 36.6, 29.0), ("L", 40.0, 41.4),
             ("L", 43.4, 25.6), ("L", 47.0, 41.4), ("L", 50.0, 23.4),
             ("L", 53.0, 41.4), ("L", 56.6, 25.6), ("L", 60.0, 41.4),
             ("L", 63.4, 29.0), ("L", 66.0, 48.0), ("Z",)]
    p.append(Part(crown, stroke=("edge", 1.0)))
    for cx, cy in ((36.6, 27.2), (43.4, 23.8), (50.0, 21.6), (56.6, 23.8), (63.4, 27.2)):
        p.append(Part(E(cx, cy, 3.5, 3.5), stroke=("edge", 0.9)))
    return p


def _king() -> list[Part]:
    p: list[Part] = []
    p += disc(50, 92.0, 21.6, 5.8)
    p += disc(50, 85.2, 17.0, 4.6, bevel=1.3)
    p.append(Part([("M", 37.4, 84.4), ("C", 35.0, 74.0, 39.0, 66.0, 42.0, 60.0),
                   ("L", 58.0, 60.0), ("C", 61.0, 66.0, 65.0, 74.0, 62.6, 84.4), ("Z",)]))
    p += disc(50, 57.4, 13.0, 4.0, bevel=1.1)
    p.append(Part([("M", 36.4, 52.4), ("C", 36.4, 40.4, 41.0, 32.4, 50.0, 32.4),
                   ("C", 59.0, 32.4, 63.6, 40.4, 63.6, 52.4), ("Z",)]))
    p.append(Part(RR(34.6, 48.4, 30.8, 9.6, 2.2)))
    p.append(Part(RR(47.0, 15.0, 6.0, 22.0, 1.6), stroke=("edge", 0.9)))
    p.append(Part(RR(41.6, 21.0, 16.8, 6.0, 1.6), stroke=("edge", 0.9)))
    return p


BUILDERS = {
    "P": _pawn, "R": _rook, "B": _bishop, "N": _knight, "Q": _queen, "K": _king,
}

_CACHE: dict = {}


def piece_parts(letter: str) -> list[Part]:
    key = letter.upper()
    if key not in _CACHE:
        _CACHE[key] = BUILDERS[key]()
    return _CACHE[key]


def piece_bbox(letter: str) -> tuple[float, float, float, float]:
    xs0, ys0, xs1, ys1 = [], [], [], []
    for part in piece_parts(letter):
        b = part.bbox()
        xs0.append(b[0]); ys0.append(b[1]); xs1.append(b[2]); ys1.append(b[3])
    return min(xs0), min(ys0), max(xs1), max(ys1)


def piece_color_key(letter: str) -> str:
    return "white" if letter.isupper() else "black"
