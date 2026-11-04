"""Perft regression suite — the standard correctness proof for a chess engine."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from chess_app.chesslib import State, legal_moves, perft, san

CASES = [
    ("startpos", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
     {1: 20, 2: 400, 3: 8902, 4: 197281}),
    ("kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
     {1: 48, 2: 2039, 3: 97862}),
    ("pos3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
     {1: 14, 2: 191, 3: 2812, 4: 43238}),
    ("pos4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
     {1: 6, 2: 264, 3: 9467}),
    ("pos5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
     {1: 44, 2: 1486, 3: 62379}),
    ("pos6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
     {1: 46, 2: 2079}),
]

max_depth = int(sys.argv[1]) if len(sys.argv) > 1 else 4
fails = 0
for name, fen, expected in CASES:
    st = State.from_fen(fen)
    for depth, want in sorted(expected.items()):
        if depth > max_depth:
            continue
        t0 = time.time()
        got = perft(st, depth)
        dt = time.time() - t0
        if got != want:
            fails += 1
            print(f"FAIL {name:9s} perft({depth}) = {got} want {want}")
        else:
            print(f"OK   {name:9s} perft({depth}) = {got:>7d}  {dt:6.2f}s")

st = State.from_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
print("SAN e4 found:", any(san(st, m) == "e4" for m in legal_moves(st)))
st2 = State.from_fen("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
print("castling SAN:", sorted(san(st2, m) for m in legal_moves(st2) if m.castle))
print("FAILURES:", fails)
sys.exit(1 if fails else 0)
