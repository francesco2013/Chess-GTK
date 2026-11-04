"""Offline preview: paint the full window with the Pillow backend -> PNG."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chess_app.canvas import PillowCanvas
from chess_app.chesslib import State, legal_moves, sq_index
from chess_app.ui import View
from chess_app.ui_sidebar import paint_app


def start_view() -> View:
    v = View(state=State.from_fen(
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"))
    v.status = "White to move"
    v.subtitle = "Move 1"
    return v


def middlegame_view() -> View:
    st = State.from_fen("r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2Q1RK1 w - c6 0 8")
    v = View(state=st)
    v.moves_san = ["e4", "c5", "Nf3", "d6", "d4", "cxd4", "Nxd4", "Nf6", "Nc3", "a6",
                   "Be3", "e6", "f4", "Be7", "Qf3", "Qc7", "Bd3", "Nc6", "O-O", "O-O",
                   "Kh1", "Bd7", "a4", "Rac8"]
    v.last_move = (sq_index("a7"), sq_index("c6"))
    v.selected = sq_index("d3")
    v.legal = [m for m in legal_moves(st) if m.frm == sq_index("d3")]
    v.hover_sq = None
    v.captured_white = ["p", "p", "n"]
    v.captured_black = ["P"]
    v.status = "White to move"
    v.subtitle = "Move 13 · check"
    v.eval_cp = 55
    return v


def mate_view() -> View:
    # Scholar's mate: 1.e4 e5 2.Bc4 Nc6 3.Qh5 Nf6?? 4.Qxf7#
    st = State.from_fen("r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4")
    v = View(state=st)
    v.moves_san = ["e4", "e5", "Bc4", "Nc6", "Qh5", "Nf6", "Qxf7#"]
    v.last_move = (sq_index("h5"), sq_index("f7"))
    v.check_sq = sq_index("e8")
    v.status = "Checkmate — White wins"
    v.subtitle = "7 moves"
    v.result = "checkmate"
    v.captured_white = ["p"]          # white took the f7 pawn
    v.eval_cp = 9500
    v.captured_black = []
    return v


def flipped_view() -> View:
    st = State.from_fen(
        "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 6 5")
    v = View(state=st, orientation="b")
    v.moves_san = ["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "Nc3", "Nf6"]
    v.last_move = (sq_index("g8"), sq_index("f6"))
    v.status = "White to move"
    v.subtitle = "Move 5"
    v.eval_cp = -35
    return v


def promotion_view() -> View:
    st = State.from_fen("8/4P3/8/8/8/8/6k1/K7 w - - 0 1")
    v = View(state=st)
    v.selected = sq_index("e7")
    v.legal = [m for m in legal_moves(st) if m.frm == sq_index("e7")]
    v.last_move = (sq_index("a1"), sq_index("e7"))
    v.promotion = {"sq": sq_index("e8"), "color": "w",
                   "options": ["Q", "R", "B", "N"], "rects": {}}
    v.status = "White to move"
    v.subtitle = "Move 1"
    v.eval_cp = 210
    return v


def animating_view() -> View:
    """A knight caught mid-flight (exercises the lifted-vector render path)."""
    v = middlegame_view()
    v.selected = None
    v.legal = []
    v.anim = {"letter": "N", "frm": sq_index("f3"), "to": sq_index("e5"), "t": 0.55}
    v.status = "White to move"
    return v


SCENES = {
    "start": start_view,
    "middlegame": middlegame_view,
    "checkmate": mate_view,
    "flipped": flipped_view,
    "promotion": promotion_view,
    "animating": animating_view,
}


def render(path: str, w: int = 1240, h: int = 860, view: View | None = None, scale: int = 2):
    view = view or middlegame_view()
    cv = PillowCanvas(w, h, scale=scale, background="#0B0908")
    paint_app(cv, w, h, view)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    cv.save(path)
    return path


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    todo = SCENES if which == "all" else {which: SCENES[which]}
    for name, factory in todo.items():
        p = render(f"preview/{name}.png", view=factory())
        print("wrote", p)
