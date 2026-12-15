"""Renderer-agnostic drawing canvas.

The whole UI (board, pieces, sidebar, text) is painted through this tiny
interface, so the exact same design code runs on two backends:

  * CairoCanvas  -> what GTK4 uses at runtime
  * PillowCanvas -> used offline to render real PNG screenshots for verification

Paint specs understood by both backends
---------------------------------------
('body',) ('body_lit',) ('dark',) ('slot',)   vertical body gradient, scaled
('sheen',) ('spec',) ('ao',) ('shadow',)      soft radial lighting overlays
('solid', '#rrggbb', alpha)                   flat colour
('lin', (x0,y0),(x1,y1), [(t,'#rrggbb',a)...]) explicit linear gradient
('rad', (cx,cy), r, [(t,'#rrggbb',a)...], focus)
Coordinates for gradients are normalised to `grad_box`.
"""
from __future__ import annotations

import math
from functools import lru_cache

from .art import LIGHT_BOX, PALETTES


# --------------------------------------------------------------------------- #
#  colour helpers
# --------------------------------------------------------------------------- #
def rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def with_alpha(color: str, alpha: float) -> tuple[int, int, int, int]:
    r, g, b = rgb(color)
    return r, g, b, int(max(0, min(1, alpha)) * 255)


def shade(color: str, factor: float) -> str:
    r, g, b = rgb(color)
    f = lambda v: max(0, min(255, int(round(v * factor))))
    return "#%02x%02x%02x" % (f(r), f(g), f(b))


def mix(c1: str, c2: str, t: float) -> str:
    a, b = rgb(c1), rgb(c2)
    return "#%02x%02x%02x" % tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


# --------------------------------------------------------------------------- #
#  geometry
# --------------------------------------------------------------------------- #
def flatten_subpaths(cmds: list, steps: int = 16, tf=None) -> list[list[tuple[float, float]]]:
    """Flatten a command list into one polyline per sub-path.

    Sub-paths must stay separate: joining them fabricates edges between disjoint
    shapes, which corrupts fills and clip masks.
    """
    paths: list[list[tuple[float, float]]] = []
    pts: list[tuple[float, float]] = []
    cx = cy = 0.0
    start = (0.0, 0.0)
    for c in cmds:
        op = c[0]
        if op == "M":
            if len(pts) > 2:
                paths.append(pts)
            cx, cy = c[1], c[2]
            start = (cx, cy)
            pts = [(cx, cy)]
        elif op == "L":
            cx, cy = c[1], c[2]
            pts.append((cx, cy))
        elif op == "C":
            x1, y1, x2, y2, x3, y3 = c[1:]
            for i in range(1, steps + 1):
                t = i / steps
                mt = 1 - t
                bx = (mt ** 3) * cx + 3 * (mt ** 2) * t * x1 + 3 * mt * (t ** 2) * x2 + (t ** 3) * x3
                by = (mt ** 3) * cy + 3 * (mt ** 2) * t * y1 + 3 * mt * (t ** 2) * y2 + (t ** 3) * y3
                pts.append((bx, by))
            cx, cy = x3, y3
        elif op == "Z":
            if pts:
                pts.append(start)
                paths.append(pts)
                pts = []
            cx, cy = start
    if len(pts) > 2:
        paths.append(pts)
    if tf is not None:
        paths = [[tf(x, y) for x, y in p] for p in paths]
    return paths


def flatten(cmds: list, steps: int = 16, tf=None) -> list[tuple[float, float]]:
    """Convenience: the first (usually only) sub-path."""
    subs = flatten_subpaths(cmds, steps, tf)
    return subs[0] if subs else []


# --------------------------------------------------------------------------- #
#  gradient specs
# --------------------------------------------------------------------------- #
BODY_DIR = ((0.24, 0.02), (0.76, 1.0))     # LIGHT_BOX-normalised


def _stops_for(spec_key: str, palette: str) -> list[tuple[float, str, float]]:
    pal = PALETTES[palette]
    factor = {"body": 1.0, "body_lit": 1.10, "dark": 0.72,
              "slot": pal.get("slot_factor", 0.34)}[spec_key]
    return [(t, shade(c, factor), 1.0) for t, c in pal["body"]]


def resolve_paint(paint, palette: str):
    """Turn a paint spec into a backend-neutral gradient description."""
    kind = paint[0]
    if kind in ("body", "body_lit", "dark", "slot"):
        return ("lin", BODY_DIR[0], BODY_DIR[1], _stops_for(kind, palette))
    if kind == "sheen":
        pal = PALETTES[palette]
        return ("rad", (0.30, 0.06), 0.86,
                [(0.0, pal["spec"], pal["sheen"]), (0.30, pal["spec"], pal["sheen"] * 0.55),
                 (0.62, pal["spec"], pal["sheen"] * 0.16), (1.0, pal["spec"], 0.0)],
                (0.30, 0.06))
    if kind == "spec":
        pal = PALETTES[palette]
        return ("rad", (0.37, 0.14), 0.30,
                [(0.0, pal["spec"], pal["sheen"] * 1.15),
                 (0.40, pal["spec"], pal["sheen"] * 0.35), (1.0, pal["spec"], 0.0)],
                (0.37, 0.14))
    if kind == "ao":
        return ("rad", (0.74, 0.90), 0.72,
                [(0.0, "#000000", 0.34), (0.50, "#000000", 0.14), (1.0, "#000000", 0.0)],
                (0.74, 0.90))
    if kind == "shadow":
        return ("rad", (0.50, 0.952), 0.42,
                [(0.0, "#1A1108", 0.46), (0.45, "#1A1108", 0.22), (1.0, "#1A1108", 0.0)],
                (0.50, 0.952))
    if kind == "solid":
        return ("solid", paint[1], paint[2] if len(paint) > 2 else 1.0)
    if kind == "lin":
        return ("lin", paint[1], paint[2], paint[3])
    if kind == "rad":
        return ("rad", paint[1], paint[2], paint[3], paint[4] if len(paint) > 4 else paint[1])
    raise ValueError(f"unknown paint {paint!r}")


def freeze(obj):
    """Recursively convert lists to tuples so paint specs are hashable."""
    if isinstance(obj, (list, tuple)):
        return tuple(freeze(o) for o in obj)
    return obj


def _ramp_lut(stops, resolution: int = 256):
    stops = sorted(stops, key=lambda s: s[0])
    lut = []
    for i in range(resolution):
        t = i / (resolution - 1)
        lo, hi = stops[0], stops[-1]
        for j in range(len(stops) - 1):
            if stops[j][0] <= t <= stops[j + 1][0]:
                lo, hi = stops[j], stops[j + 1]
                break
        span = hi[0] - lo[0]
        f = 0.0 if span <= 1e-9 else (t - lo[0]) / span
        c1, c2 = rgb(lo[1]), rgb(hi[1])
        a = lo[2] + (hi[2] - lo[2]) * f
        lut.append(tuple(int(round(c1[k] + (c2[k] - c1[k]) * f)) for k in range(3)) + (a,))
    return lut


GRID = 128

# a piece sprite needs room for its contact shadow, which spills below the box
PIECE_PAD_FRAC = 0.15


@lru_cache(maxsize=512)
def _gradient_field(spec, palette: str):
    """(rgb bytes, alpha bytes) sampled on a GRID x GRID grid, 0..1 normalised."""
    g = resolve_paint(spec, palette)
    lut = _ramp_lut(g[3])
    lx0, ly0, lx1, ly1 = LIGHT_BOX
    lw, lh = lx1 - lx0, ly1 - ly0
    rgb_bytes = bytearray()
    alpha_bytes = bytearray()
    if g[0] == "lin":
        (ax, ay), (bx, by) = g[1], g[2]
        dx, dy = bx - ax, by - ay
        den = dx * dx + dy * dy
        for j in range(GRID):
            v = j / (GRID - 1)
            for i in range(GRID):
                u = i / (GRID - 1)
                t = ((u - ax) * dx + (v - ay) * dy) / den
                t = 0.0 if t < 0 else (1.0 if t > 1 else t)
                c = lut[int(t * 255)]
                rgb_bytes.extend(c[:3])
                alpha_bytes.append(int(max(0, min(1, c[3])) * 255))
    else:
        center, radius = g[1], g[2]
        focus = g[4] if len(g) > 4 else g[1]
        fx, fy = focus
        for j in range(GRID):
            v = j / (GRID - 1)
            for i in range(GRID):
                u = i / (GRID - 1)
                d = math.hypot((u - fx) * lw, (v - fy) * lh) / max(1e-6, radius * max(lw, lh))
                t = 0.0 if d < 0 else (1.0 if d > 1 else d)
                c = lut[int(t * 255)]
                rgb_bytes.extend(c[:3])
                alpha_bytes.append(int(max(0, min(1, c[3])) * 255))
    return bytes(rgb_bytes), bytes(alpha_bytes)


# --------------------------------------------------------------------------- #
#  Canvas interface
# --------------------------------------------------------------------------- #
class Canvas:
    width: int
    height: int
    grad_box: tuple = (0.0, 0.0, 1.0, 1.0)
    palette: str = "white"

    def fill(self, cmds, paint, alpha: float = 1.0):
        raise NotImplementedError

    def stroke(self, cmds, color: str, width: float, alpha: float = 1.0,
               closed: bool = True):
        raise NotImplementedError

    def text(self, x, y, s, size, color, anchor="lt", weight="normal",
             family="sans", alpha=1.0, italic=False):
        raise NotImplementedError

    def measure(self, s, size, weight="normal", family="sans") -> tuple[float, float]:
        raise NotImplementedError

    def push(self):
        raise NotImplementedError

    def pop(self):
        raise NotImplementedError

    def clip(self, cmds):
        raise NotImplementedError

    # -- optional raster caches (Cairo uses them, Pillow does not) ---------- #
    def sprites_enabled(self) -> bool:
        return False

    # -- convenience ------------------------------------------------------- #
    def rect(self, x, y, w, h, paint, radius=0.0, alpha=1.0):
        from .art import RR
        self.fill(RR(x, y, w, h, radius), paint, alpha)

    def line(self, x0, y0, x1, y1, color, width=1.0, alpha=1.0):
        self.stroke([("M", x0, y0), ("L", x1, y1)], color, width, alpha, closed=False)


# --------------------------------------------------------------------------- #
#  Pillow backend (offline previews / verification)
# --------------------------------------------------------------------------- #
class PillowCanvas(Canvas):
    def __init__(self, width: int, height: int, scale: int = 2, background="#00000000"):
        from PIL import Image
        self.scale = scale
        self.width, self.height = width, height
        bg = with_alpha(background, 1.0) if len(background) == 7 else (0, 0, 0, 0)
        self.img = Image.new("RGBA", (width * scale, height * scale), bg)
        self._stack: list = []
        self.grad_box = (0.0, 0.0, float(width), float(height))
        self.palette = "white"
        self._font_sans = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        self._font_sans_b = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        self._font_serif = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
        self._font_serif_b = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"

    # -- helpers ----------------------------------------------------------- #
    def _font(self, size, weight, family, italic=False):
        from PIL import ImageFont
        if family == "serif":
            path = self._font_serif_b if weight == "bold" else self._font_serif
        else:
            path = self._font_sans_b if weight == "bold" else self._font_sans
        try:
            return ImageFont.truetype(path, int(round(size * self.scale)))
        except Exception:
            return ImageFont.load_default()

    def _gradient_crop(self, paint, box):
        from PIL import Image
        spec = freeze(paint)
        pal = getattr(self, "palette", "white")
        rgb_b, a_b = _gradient_field(spec, pal)
        g_rgb = Image.frombytes("RGB", (GRID, GRID), rgb_b)
        g_a = Image.frombytes("L", (GRID, GRID), a_b)
        pb = self.grad_box
        u0 = (box[0] / self.scale - pb[0]) / max(1e-6, pb[2] - pb[0])
        u1 = (box[2] / self.scale - pb[0]) / max(1e-6, pb[2] - pb[0])
        v0 = (box[1] / self.scale - pb[1]) / max(1e-6, pb[3] - pb[1])
        v1 = (box[3] / self.scale - pb[1]) / max(1e-6, pb[3] - pb[1])
        u0, u1 = max(0.0, min(1.0, u0)), max(0.0, min(1.0, u1))
        v0, v1 = max(0.0, min(1.0, v0)), max(0.0, min(1.0, v1))
        left = int(round(u0 * (GRID - 1)))
        top = int(round(v0 * (GRID - 1)))
        right = max(left + 1, int(round(u1 * (GRID - 1))))
        bottom = max(top + 1, int(round(v1 * (GRID - 1))))
        g_rgb = g_rgb.crop((left, top, right, bottom))
        g_a = g_a.crop((left, top, right, bottom))
        tw, th = max(1, box[2] - box[0]), max(1, box[3] - box[1])
        return (g_rgb.resize((tw, th), Image.BILINEAR),
                g_a.resize((tw, th), Image.BILINEAR), tw, th)

    # -- drawing ----------------------------------------------------------- #
    def fill(self, cmds, paint, alpha: float = 1.0):
        from PIL import Image, ImageChops, ImageDraw
        S = self.scale
        subs = [[(x * S, y * S) for x, y in sub]
                for sub in flatten_subpaths(cmds, steps=18)]
        subs = [s for s in subs if len(s) >= 3]
        if not subs:
            return
        allpts = [p for sub in subs for p in sub]
        xs = [p[0] for p in allpts]
        ys = [p[1] for p in allpts]
        bx0, by0 = max(0, int(math.floor(min(xs))) - 1), max(0, int(math.floor(min(ys))) - 1)
        bx1 = min(self.img.width, int(math.ceil(max(xs))) + 1)
        by1 = min(self.img.height, int(math.ceil(max(ys))) + 1)
        if bx1 <= bx0 or by1 <= by0:
            return

        mask = Image.new("L", (bx1 - bx0, by1 - by0), 0)
        md = ImageDraw.Draw(mask)
        for sub in subs:
            md.polygon([(x - bx0, y - by0) for x, y in sub], fill=255)

        kind = paint[0]
        if kind == "solid":
            # a flat colour's alpha must gate coverage exactly like a gradient's
            ca = max(0.0, min(1.0, (paint[2] if len(paint) > 2 else 1.0) * alpha))
            layer = Image.new("RGBA", (bx1 - bx0, by1 - by0), with_alpha(paint[1], ca))
        else:
            g_rgb, g_a, tw, th = self._gradient_crop(paint, (bx0, by0, bx1, by1))
            layer = g_rgb.convert("RGBA")
            a = g_a if alpha >= 1.0 else g_a.point(lambda v: int(v * alpha))
            layer.putalpha(a)

        # The shape mask and the paint's own alpha both gate the source alpha.
        # Alpha-composite the source over the destination (rather than pasting
        # it) so a soft gradient over an opaque area stays opaque; pasting an
        # RGBA layer directly would overwrite the destination's alpha channel.
        if layer.size != mask.size:
            layer = layer.resize(mask.size, Image.BILINEAR)
        coverage = ImageChops.multiply(layer.getchannel("A"), mask)
        if self._stack and self._stack[-1] is not None:
            coverage = ImageChops.multiply(
                coverage, self._stack[-1].crop((bx0, by0, bx1, by1)))
        layer.putalpha(coverage)
        base = self.img
        region = base.crop((bx0, by0, bx1, by1))
        base.paste(Image.alpha_composite(region, layer), (bx0, by0))

    def stroke(self, cmds, color, width, alpha=1.0, closed=True):
        from PIL import Image, ImageDraw
        S = self.scale
        subs = [[(x * S, y * S) for x, y in sub]
                for sub in flatten_subpaths(cmds, steps=18)]
        subs = [s for s in subs if len(s) >= 2]
        if not subs:
            return
        if closed:
            subs = [s + [s[0]] for s in subs]
        pts = [p for s in subs for p in s]
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        pad = int(width * S) + 3
        bx0, by0 = max(0, int(min(xs)) - pad), max(0, int(min(ys)) - pad)
        bx1, by1 = min(self.img.width, int(max(xs)) + pad), min(self.img.height, int(max(ys)) + pad)
        if bx1 <= bx0 or by1 <= by0:
            return
        layer = Image.new("RGBA", (bx1 - bx0, by1 - by0), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for sub in subs:
            d.line([(x - bx0, y - by0) for x, y in sub], fill=with_alpha(color, alpha),
                   width=max(1, int(round(width * S))), joint="curve")
        base = self.img
        region = base.crop((bx0, by0, bx1, by1))
        region.alpha_composite(layer)
        base.paste(region, (bx0, by0))

    def text(self, x, y, s, size, color, anchor="lt", weight="normal",
             family="sans", alpha=1.0, italic=False):
        if not s:
            return
        from PIL import Image, ImageDraw
        S = self.scale
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((x * S, y * S), s, font=self._font(size, weight, family, italic),
                                   fill=with_alpha(color, alpha), anchor=anchor)
        self.img.alpha_composite(layer)

    def measure(self, s, size, weight="normal", family="sans") -> tuple[float, float]:
        b = self._font(size, weight, family).getbbox(s or " ")
        return (b[2] - b[0]) / self.scale, (b[3] - b[1]) / self.scale

    def push(self):
        self._stack.append(self._stack[-1].copy() if self._stack and self._stack[-1] else None)

    def pop(self):
        if self._stack:
            self._stack.pop()

    def clip(self, cmds):
        from PIL import Image, ImageChops, ImageDraw
        S = self.scale
        subs = [[(x * S, y * S) for x, y in sub]
                for sub in flatten_subpaths(cmds, steps=18)]
        new = Image.new("L", self.img.size, 0)
        nd = ImageDraw.Draw(new)
        for sub in subs:
            if len(sub) >= 3:
                nd.polygon(sub, fill=255)
        if self._stack and self._stack[-1] is not None:
            new = ImageChops.multiply(new, self._stack[-1])
        self._stack[-1] = new

    def save(self, path):
        self.img.save(path)
