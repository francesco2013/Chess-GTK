"""Cairo backend for the shared Canvas API — the backend GTK4 paints with.

Performance notes
-----------------
Everything here is built around three caches, because a chess board repaints on
every animation frame:

* ``layouts``  — Pango layouts keyed by (text, size, weight, family).  Creating a
  layout is expensive; reusing one is nearly free.  This alone was ~60% of the
  frame cost when every label was re-laid-out per frame.
* ``sprites``  — each piece is rasterised once per (letter, size, scale) into an
  ARGB32 surface, then blitted.  32 pieces x ~20 vector ops per frame becomes
  32 blits.
* ``surfaces`` — the static chrome (backdrop, board wood, coordinates, panel
  backgrounds) is rasterised once per (window size, orientation).

Cached surfaces carry a device scale, so HiDPI stays crisp.
"""
from __future__ import annotations

import math

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

from .canvas import Canvas, resolve_paint, rgb  # noqa: E402

FAMILIES = {
    "sans": "Cantarell, Inter, Ubuntu, DejaVu Sans, sans-serif",
    "serif": "Cormorant Garamond, Georgia, DejaVu Serif, serif",
    "mono": "DejaVu Sans Mono, monospace",
}

MAX_LAYOUTS = 3000
MAX_SPRITES = 400
MAX_SURFACES = 8


class PaintCache:
    """Per-window caches shared by every CairoCanvas of that window."""

    def __init__(self, pango_context=None):
        self.pango_context = pango_context
        self.layouts: dict = {}
        self.sprites: dict = {}
        self.surfaces: dict = {}

    def clear(self):
        self.layouts.clear()
        self.sprites.clear()
        self.surfaces.clear()

    def stats(self):
        return {"layouts": len(self.layouts), "sprites": len(self.sprites),
                "surfaces": len(self.surfaces)}


class CairoCanvas(Canvas):
    def __init__(self, ctx, width: int, height: int, cache: PaintCache | None = None):
        self.ctx = ctx
        self.width = int(width)
        self.height = int(height)
        self.grad_box = (0.0, 0.0, float(self.width), float(self.height))
        self.palette = "white"
        self.cache = cache if cache is not None else PaintCache()
        m = ctx.get_matrix()
        self.scale = abs(m.xx) or 1.0

    # -- paths -------------------------------------------------------------- #
    def _path(self, cmds):
        ctx = self.ctx
        for c in cmds:
            op = c[0]
            if op == "M":
                ctx.move_to(c[1], c[2])
            elif op == "L":
                ctx.line_to(c[1], c[2])
            elif op == "C":
                ctx.curve_to(c[1], c[2], c[3], c[4], c[5], c[6])
            elif op == "Z":
                ctx.close_path()

    def _set_source(self, paint, alpha: float):
        ctx = self.ctx
        g = resolve_paint(paint, self.palette)
        if g[0] == "solid":
            r, gg, b = rgb(g[1])
            a = (g[2] if len(g) > 2 else 1.0) * alpha
            ctx.set_source_rgba(r / 255, gg / 255, b / 255, a)
            return
        gb = self.grad_box
        w, h = gb[2] - gb[0], gb[3] - gb[1]
        if g[0] == "lin":
            (ax, ay), (bx, by) = g[1], g[2]
            pat = cairo.LinearGradient(gb[0] + ax * w, gb[1] + ay * h,
                                       gb[0] + bx * w, gb[1] + by * h)
            stops = g[3]
        else:
            center, radius, stops = g[1], g[2], g[3]
            focus = g[4] if len(g) > 4 else center
            cx, cy = gb[0] + center[0] * w, gb[1] + center[1] * h
            fx, fy = gb[0] + focus[0] * w, gb[1] + focus[1] * h
            pat = cairo.RadialGradient(fx, fy, 0.0, cx, cy,
                                       max(0.01, radius * max(w, h)))
        for t, col, a in stops:
            r, gg, b = rgb(col)
            pat.add_color_stop_rgba(t, r / 255, gg / 255, b / 255, a * alpha)
        ctx.set_source(pat)

    # -- canvas ops --------------------------------------------------------- #
    def fill(self, cmds, paint, alpha: float = 1.0):
        if alpha <= 0.002:
            return
        ctx = self.ctx
        ctx.new_path()
        self._path(cmds)
        self._set_source(paint, alpha)
        ctx.fill()

    def stroke(self, cmds, color, width: float, alpha: float = 1.0, closed: bool = True):
        if alpha <= 0.002 or width <= 0:
            return
        ctx = self.ctx
        ctx.new_path()
        self._path(cmds)
        r, g, b = rgb(color)
        ctx.set_source_rgba(r / 255, g / 255, b / 255, alpha)
        ctx.set_line_width(width)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()

    def push(self):
        self.ctx.save()

    def pop(self):
        self.ctx.restore()

    def clip(self, cmds):
        ctx = self.ctx
        ctx.new_path()
        self._path(cmds)
        ctx.clip()

    # -- text --------------------------------------------------------------- #
    def _layout(self, s, size, weight, family, italic=False):
        key = (s, round(size, 2), weight, family, italic)
        lay = self.cache.layouts.get(key)
        if lay is not None:
            return lay
        if self.cache.pango_context is not None:
            lay = Pango.Layout.new(self.cache.pango_context)
        else:
            lay = PangoCairo.create_layout(self.ctx)
        desc = Pango.FontDescription()
        desc.set_family(FAMILIES.get(family, FAMILIES["sans"]))
        desc.set_absolute_size(size * Pango.SCALE)
        desc.set_weight(Pango.Weight.BOLD if weight == "bold" else Pango.Weight.NORMAL)
        if italic:
            desc.set_style(Pango.Style.ITALIC)
        lay.set_font_description(desc)
        lay.set_text(s, -1)
        if len(self.cache.layouts) > MAX_LAYOUTS:
            self.cache.layouts.clear()
        self.cache.layouts[key] = lay
        return lay

    def text(self, x, y, s, size, color, anchor="lt", weight="normal",
             family="sans", alpha=1.0, italic=False):
        if not s or alpha <= 0.002:
            return
        ctx = self.ctx
        lay = self._layout(s, size, weight, family, italic)
        logical = lay.get_extents()[1]
        w, h = logical.width / 1024.0, logical.height / 1024.0
        dx = -w / 2 if anchor[0] == "m" else (-w if anchor[0] == "r" else 0.0)
        dy = -h / 2 if anchor[1] == "m" else (-h if anchor[1] == "b" else 0.0)
        r, g, b = rgb(color)
        ctx.set_source_rgba(r / 255, g / 255, b / 255, alpha)
        ctx.move_to(x + dx - logical.x, y + dy - logical.y)
        PangoCairo.show_layout(ctx, lay)

    def measure(self, s, size, weight="normal", family="sans") -> tuple[float, float]:
        lay = self._layout(s or " ", size, weight, family)
        logical = lay.get_extents()[1]
        return logical.width / 1024.0, logical.height / 1024.0

    # -- caches ------------------------------------------------------------- #
    def sprites_enabled(self) -> bool:
        return True

    def _new_surface(self, w: float, h: float):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32,
                                  max(1, int(math.ceil(w * self.scale))),
                                  max(1, int(math.ceil(h * self.scale))))
        surf.set_device_scale(self.scale, self.scale)
        ctx = cairo.Context(surf)
        ctx.set_source_rgba(0, 0, 0, 0)
        ctx.paint()
        return surf

    def cached_surface(self, key, painter, w: float, h: float):
        """Rasterise `painter(canvas)` once and return the surface."""
        if len(self.cache.surfaces) > MAX_SURFACES:
            self.cache.surfaces.clear()
        ck = (key, round(self.scale, 3))
        surf = self.cache.surfaces.get(ck)
        if surf is None:
            surf = self._new_surface(w, h)
            painter(CairoCanvas(cairo.Context(surf), w, h, cache=self.cache))
            self.cache.surfaces[ck] = surf
        return surf

    def piece_sprite(self, letter: str, size: float, painter):
        """Rasterise a piece (shadow + body) once; returns (surface, pad)."""
        from .canvas import PIECE_PAD_FRAC
        if len(self.cache.sprites) > MAX_SPRITES:
            self.cache.sprites.clear()          # e.g. after a long resize drag
        pad = size * PIECE_PAD_FRAC
        dim = size + 2 * pad
        ck = ("piece", letter, round(size, 2), round(self.scale, 3))
        surf = self.cache.sprites.get(ck)
        if surf is None:
            surf = self._new_surface(dim, dim)
            painter(CairoCanvas(cairo.Context(surf), dim, dim, cache=self.cache), pad)
            self.cache.sprites[ck] = surf
        return surf, pad

    def blit(self, surf, x: float, y: float, alpha: float = 1.0):
        if alpha <= 0.002:
            return
        ctx = self.ctx
        ctx.save()
        ctx.set_source_surface(surf, x, y)
        if alpha >= 0.999:
            ctx.paint()
        else:
            ctx.paint_with_alpha(alpha)
        ctx.restore()
