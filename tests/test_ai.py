"""Engine behaviour tests: tactics, timing, self-play sanity."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from chess_app.ai import choose_move, evaluate
from chess_app.chesslib import State, apply_move, legal_moves, san

fails = []


def check(name, cond, detail=""):
    print(("OK   " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))
    if not cond:
        fails.append(name)


st = State.from_fen("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1")
mv = choose_move(st, "club")
check("mate in 1 found", mv is not None and san(st, mv) == "Re8#",
      f"played {san(st, mv) if mv else None}")

st = State.from_fen("rnb1kbnr/pppp1ppp/8/8/4q3/3P4/PPP1PPPP/RNBQKBNR w KQkq - 0 1")
mv = choose_move(st, "club")
check("captures free queen", mv is not None and mv.captured in ("q", "Q"),
      f"played {san(st, mv) if mv else None}")

st = State.from_fen("8/4P3/8/8/8/8/8/K6k w - - 0 1")
mv = choose_move(st, "club")
check("promotes the pawn", mv is not None and mv.promo == "Q",
      f"played {san(st, mv) if mv else None}")

# self-play: the engine must always answer with a legal move.  A short random
# game can legitimately end in mate before ply 12, so that is not a failure.
st = State.from_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
moves, worst, illegal, starved = 0, 0.0, 0, 0
while moves < 12:
    legal = legal_moves(st)
    t1 = time.time()
    mv = choose_move(st, "casual")
    worst = max(worst, time.time() - t1)
    if mv is None:
        if legal:
            starved += 1
        break
    if mv not in legal:
        illegal += 1
        break
    st = apply_move(st, mv)
    moves += 1
check("self-play produced 6+ plies", moves >= 6, f"{moves} plies")
check("engine never returned an illegal move", illegal == 0)
check("engine never starved a live position", starved == 0)
check("move latency under budget", worst < 3.0, f"worst {worst:.2f}s")

st_w = State.from_fen("rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
st_b = State.from_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNB1KBNR w KQkq - 0 1")
check("material eval direction", evaluate(st_w) > evaluate(st_b),
      f"{evaluate(st_w)} > {evaluate(st_b)}")

print("FAILURES:", len(fails))
sys.exit(1 if fails else 0)
