"""App-logic tests (no GTK): selection, play, undo, promotion, AI turn, mate."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from chess_app.chesslib import State, legal_moves, sq_index
from chess_app.controller import Game

fails = []


def check(name, cond, detail=""):
    print(("OK   " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))
    if not cond:
        fails.append(name)


# --- selecting shows only legal moves ------------------------------------- #
g = Game(difficulty="casual")
g.click_square(sq_index("e2"))
check("select pawn", g.view.selected == sq_index("e2"), f"{len(g.view.legal)} targets")
check("pawn has 2 targets", len(g.view.legal) == 2)

# --- making a move -------------------------------------------------------- #
res = g.click_square(sq_index("e4"))
check("move applied", res["kind"] == "moved")
check("SAN recorded", g.sans == ["e4"], str(g.sans))
check("last move tracked", g.view.last_move == (sq_index("e2"), sq_index("e4")))
check("turn switched", g.state.turn == "b")
check("animation pending", g.pending_anim is not None)

# --- illegal target is rejected ------------------------------------------- #
g2 = Game()
g2.click_square(sq_index("e2"))
r = g2.click_square(sq_index("e5"))
check("illegal move rejected", r["kind"] in ("deselect", "select") and len(g2.sans) == 0)

# --- undo ----------------------------------------------------------------- #
g.undo()
check("undo restores position", g.state.turn == "w" and g.sans == [])
check("undo clears last move", g.view.last_move is None)

# --- two-player mode plays both colours ----------------------------------- #
g3 = Game()
g3.set_difficulty("human")
g3.click_square(sq_index("e2")); g3.click_square(sq_index("e4"))
g3.click_square(sq_index("e7")); g3.click_square(sq_index("e5"))
check("2P mode allows black", g3.sans == ["e4", "e5"], str(g3.sans))
check("2P mode never asks AI", not g3.ai_to_move())

# --- AI mode: black replies ----------------------------------------------- #
g4 = Game(difficulty="casual")
g4.click_square(sq_index("d2")); g4.click_square(sq_index("d4"))
check("AI turn detected", g4.ai_to_move())
mv = g4.ai_move()
check("AI returns a move", mv is not None, str(mv))
g4.play(mv)
check("AI move played", len(g4.sans) == 2, str(g4.sans))
check("back to human", not g4.ai_to_move())

# --- promotion prompt ------------------------------------------------------ #
g5 = Game()
g5.state = State.from_fen("8/4P3/8/8/8/8/8/K6k w - - 0 1")
g5._sync()
g5.click_square(sq_index("e7"))
r = g5.click_square(sq_index("e8"))
check("promotion is offered", r["kind"] == "promote", str(r.get("options")))
g5.play_promotion("N")
check("underpromotion works", g5.sans == ["e8=N"], str(g5.sans))

# --- checkmate ends the game ---------------------------------------------- #
g6 = Game()
g6.state = State.from_fen("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1")
g6._sync()
g6.click_square(sq_index("e1"))
g6.click_square(sq_index("e8"))
check("mate detected", g6.result is not None and g6.result[0] == "w", str(g6.result))
check("status text", "Checkmate" in g6.view.status, g6.view.status)
check("no moves once over", g6.click_square(sq_index("g8"))["kind"] == "none")

# --- stalemate ------------------------------------------------------------ #
# black king h8 boxed in by Qf7 + Kg6, not in check -> stalemate
g7 = Game()
g7.state = State.from_fen("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
g7._sync()
check("stalemate is a draw", g7.result is not None and g7.result[0] is None, str(g7.result))
check("stalemate status", "Draw" in g7.view.status, g7.view.status)

# --- captured pieces tracking --------------------------------------------- #
g8 = Game()
g8.state = State.from_fen("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 1")
g8._sync()
g8.click_square(sq_index("e4")); g8.click_square(sq_index("e5"))  # wait: e5 is black pawn, blocked
check("no illegal double push", len(g8.sans) == 0)

# --- undo in AI mode must never strand the engine on move ------------------ #
g9 = Game(difficulty="casual")
g9.click_square(sq_index("e2")); g9.click_square(sq_index("e4"))     # human moves
mv = g9.ai_move(); g9.play(mv)                                       # engine replies
check("engine replied", len(g9.sans) == 2 and g9.state.turn == "w", str(g9.sans))
g9.undo()
check("undo after engine reply removes both plies", g9.sans == [] and g9.state.turn == "w",
      f"{g9.sans} turn={g9.state.turn}")
check("undo leaves no pending engine turn", not g9.ai_to_move())

g10 = Game(difficulty="casual")
g10.click_square(sq_index("d2")); g10.click_square(sq_index("d4"))
check("engine turn before reply", g10.ai_to_move())
g10.undo()
check("undo during engine turn returns to human", g10.sans == [] and g10.state.turn == "w")
check("no deadlock after undo", not g10.ai_to_move() or g10.mode == "human")

# --- reselecting the same square deselects -------------------------------- #
g11 = Game()
g11.click_square(sq_index("e2"))
r = g11.click_square(sq_index("e2"))
check("clicking the selected piece deselects", r["kind"] == "deselect"
      and g11.view.selected is None)

# --- castling carries rook animation info --------------------------------- #
g12 = Game()
g12.state = State.from_fen("r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1")
g12._sync()
castle = [m for m in legal_moves(g12.state) if m.castle == "K"][0]
g12.play(castle)
letter, frm, to, rook = g12.pending_anim
check("king animates on castle", letter == "K" and (frm, to) == (sq_index("e1"), sq_index("g1")))
check("rook animates too", rook == ("R", sq_index("h1"), sq_index("f1")), str(rook))

# --- evaluation bar + result text ----------------------------------------- #
check("eval_cp populated", isinstance(g12.view.eval_cp, int))
g13 = Game()
g13.state = State.from_fen("r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4")
g13._sync()
check("result headline set", g13.view.result_headline == "Checkmate", g13.view.result_headline)
check("result detail set", "White wins" in g13.view.result_detail, g13.view.result_detail)
check("no duplicate 'wins'", "wins wins" not in g13.view.result_detail)

# --- check feedback: the "game looks frozen" case -------------------------- #
# exact position from the user report: after 10...Qxg3+ White is in check and
# every pawn is immobile, which looked like a freeze.
g14 = Game()
g14.load_fen("r1b1kb1r/pppp1ppp/3np3/4n3/8/3P1PqP/PPP1B3/R1B1K1NR w KQkq - 0 11")
check("check state exposed", g14.view.in_check is True)
check("reply count exposed", g14.view.check_replies == 3, str(g14.view.check_replies))
check("only king can answer", g14.view.check_all_king is True)
check("status names the check", "in check" in g14.view.status, g14.view.status)

r = g14.click_square(sq_index("f3"))
check("clicking an immobile piece still selects", r["kind"] == "select")
check("no legal moves for that pawn", g14.view.legal == [])
check("hint explains the check", "in check" in g14.view.hint, g14.view.hint)
check("hint names the piece", "pawn" in g14.view.hint, g14.view.hint)

g14.click_square(sq_index("e1"))
check("king has the 3 escapes", len(g14.view.legal) == 3,
      str([m.uci() for m in g14.view.legal]))
check("selecting a mobile piece clears the hint", g14.view.hint == "")
g14.click_square(sq_index("d1"))
check("king move accepted", g14.sans == ["Kd1"], str(g14.sans))
check("no longer in check", g14.view.in_check is False)
check("hint stays clear after moving", g14.view.hint == "")

# a piece with no moves outside check also explains itself
g15 = Game()
g15.click_square(sq_index("a1"))
check("blocked rook hint", "no legal moves" in g15.view.hint, g15.view.hint)

print("FAILURES:", len(fails))
sys.exit(1 if fails else 0)
