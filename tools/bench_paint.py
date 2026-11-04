"""Measure paint cost with the real Cairo backend (no display needed)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cairo

from chess_app.cairo_backend import CairoCanvas, PaintCache
from chess_app.chesslib import State, legal_moves, sq_index
from chess_app.ui import View
from chess_app.ui_sidebar import paint_app

W, H = 1240, 860


def view_at(fen, extra=None):
    st = State.from_fen(fen)
    v = View(state=st)
    v.moves_san = ["e4", "c5", "Nf3", "d6", "d4", "cxd4", "Nxd4", "Nf6", "Nc3", "a6",
                   "Be3", "e6", "f4", "Be7", "Qf3", "Qc7", "Bd3", "Nc6", "O-O", "O-O"]
    v.last_move = (sq_index("a7"), sq_index("c6"))
    v.captured_white = ["p", "p", "n"]
    if extra:
        extra(v, st)
    return v


def bench(view, n=40, label=""):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    cache = PaintCache()                      # one cache per window, like the app
    for _ in range(3):
        paint_app(CairoCanvas(cr, W, H, cache=cache), W, H, view)
    t0 = time.perf_counter()
    for _ in range(n):
        paint_app(CairoCanvas(cr, W, H, cache=cache), W, H, view)
        surf.flush()
    dt = (time.perf_counter() - t0) / n * 1000.0
    print(f"{label:26s} {dt:7.2f} ms/frame   ({1000/dt:5.1f} fps)")
    return dt


def with_selection(v, st):
    v.selected = sq_index("d3")
    v.legal = [m for m in legal_moves(st) if m.frm == sq_index("d3")]


def with_anim(v, st):
    v.anim = {"letter": "N", "frm": sq_index("f3"), "to": sq_index("e5"), "t": 0.45}


start = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
mid = "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2Q1RK1 w - c6 0 8"

if __name__ == "__main__":
    print(f"window {W}x{H}, 32 pieces")
    bench(view_at(start), label="opening (static)")
    bench(view_at(mid, with_selection), label="midgame + selection")
    bench(view_at(mid, with_anim), label="midgame + animation")
    print()
    print("=> a 60 fps budget is 16.7 ms/frame")
    bench(view_at(mid, with_selection), n=200, label="midgame (200 frames)")
