"""Alpha-beta chess engine: piece-square tables, MVV-LVA ordering, quiescence."""
from __future__ import annotations

import logging
import random
import time

from .chesslib import (BLACK, PIECE_VALUE, WHITE, Move, State, apply_move,
                       in_check, legal_moves)

log = logging.getLogger("chessengine")

MATE = 100_000
YIELD_EVERY = 64           # nodes between GIL hand-offs; see tools/bench_contention.py

PAWN = [
    0, 0, 0, 0, 0, 0, 0, 0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
    5, 5, 10, 25, 25, 10, 5, 5,
    0, 0, 0, 20, 20, 0, 0, 0,
    5, -5, -10, 0, 0, -10, -5, 5,
    5, 10, 10, -20, -20, 10, 10, 5,
    0, 0, 0, 0, 0, 0, 0, 0,
]

KNIGHT = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20, 0, 0, 0, 0, -20, -40,
    -30, 0, 10, 15, 15, 10, 0, -30,
    -30, 5, 15, 20, 20, 15, 5, -30,
    -30, 0, 15, 20, 20, 15, 0, -30,
    -30, 5, 10, 15, 15, 10, 5, -30,
    -40, -20, 0, 5, 5, 0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
]

BISHOP = [
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -10, 0, 5, 10, 10, 5, 0, -10,
    -10, 5, 5, 10, 10, 5, 5, -10,
    -10, 0, 10, 10, 10, 10, 0, -10,
    -10, 10, 10, 10, 10, 10, 10, -10,
    -10, 5, 0, 0, 0, 0, 5, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
]

ROOK = [
    0, 0, 0, 0, 0, 0, 0, 0,
    5, 10, 10, 10, 10, 10, 10, 5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    0, 0, 0, 5, 5, 0, 0, 0,
]

QUEEN = [
    -20, -10, -10, -5, -5, -10, -10, -20,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -10, 0, 5, 5, 5, 5, 0, -10,
    -5, 0, 5, 5, 5, 5, 0, -5,
    0, 0, 5, 5, 5, 5, 0, -5,
    -10, 5, 5, 5, 5, 5, 0, -10,
    -10, 0, 5, 0, 0, 0, 0, -10,
    -20, -10, -10, -5, -5, -10, -10, -20,
]

KING = [
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -10, -20, -20, -20, -20, -20, -20, -10,
    20, 20, 0, 0, 0, 0, 20, 20,
    20, 30, 10, 0, 0, 10, 30, 20,
]

TABLES = {"P": PAWN, "N": KNIGHT, "B": BISHOP, "R": ROOK, "Q": QUEEN, "K": KING}


def _has_neighbour(counts, f) -> bool:
    return any(0 <= f + d < 8 and counts[f + d] for d in (-1, 1))


def evaluate(st: State) -> int:
    """Static evaluation in centipawns, positive = good for white."""
    score = 0
    bishops = {WHITE: 0, BLACK: 0}
    pawns_by_file = {WHITE: [0] * 8, BLACK: [0] * 8}
    for sq, p in enumerate(st.squares):
        if p is None:
            continue
        kind = p.upper()
        val = PIECE_VALUE[kind]
        table = TABLES[kind]
        if p.isupper():
            score += val + table[sq]
            if kind == "B":
                bishops[WHITE] += 1
            elif kind == "P":
                pawns_by_file[WHITE][sq & 7] += 1
        else:
            mirrored = sq ^ 56
            score -= val + table[mirrored]
            if kind == "B":
                bishops[BLACK] += 1
            elif kind == "P":
                pawns_by_file[BLACK][sq & 7] += 1
    if bishops[WHITE] >= 2:
        score += 28
    if bishops[BLACK] >= 2:
        score -= 28
    for color, sign in ((WHITE, 1), (BLACK, -1)):
        for f, n in enumerate(pawns_by_file[color]):
            if n > 1:
                score -= sign * 14 * (n - 1)
            if n and not _has_neighbour(pawns_by_file[color], f):
                score -= sign * 12
    return score


def _order(st: State, moves: list[Move]) -> list[Move]:
    def key(mv: Move):
        if mv.captured:
            return -(PIECE_VALUE[mv.captured.upper()] * 10
                     - PIECE_VALUE[st.squares[mv.frm].upper()])
        if mv.promo:
            return -(PIECE_VALUE[mv.promo] + 800)
        return 0
    return sorted(moves, key=key)


class Searcher:
    def __init__(self, deadline: float | None = None):
        self.deadline = deadline
        self.nodes = 0
        self.aborted = False
        self.depth_reached = 0
        self.yields = 0

    def _timeout(self) -> bool:
        """Node counter, deadline poll, and a deliberate GIL hand-off.

        The search is pure Python, so without this the UI thread waits several
        hundred milliseconds for a paint: every fill() it makes has to win the
        GIL back from a tight loop that immediately retakes it.  ``sleep(0)``
        releases the GIL for a scheduling round, costing ~1 us but letting the
        window keep painting while the engine thinks.
        """
        self.nodes += 1
        if (self.nodes & (YIELD_EVERY - 1)) == 0:
            time.sleep(0)
            self.yields += 1
        if self.deadline is None:
            return False
        if (self.nodes & 1023) == 0 and time.monotonic() > self.deadline:
            self.aborted = True
        return self.aborted

    def quiesce(self, st: State, alpha: int, beta: int, ply: int) -> int:
        if self._timeout():
            return alpha
        stand = evaluate(st) if st.turn == WHITE else -evaluate(st)
        if stand >= beta:
            return beta
        if stand > alpha:
            alpha = stand
        moves = [m for m in legal_moves(st) if m.captured or m.promo]
        for mv in _order(st, moves):
            score = -self.quiesce(apply_move(st, mv), -beta, -alpha, ply + 1)
            if self.aborted:
                return alpha
            if score >= beta:
                return beta
            if score > alpha:
                alpha = score
        return alpha

    def negamax(self, st: State, depth: int, alpha: int, beta: int, ply: int) -> int:
        if self._timeout():
            return alpha
        moves = legal_moves(st)
        if not moves:
            if in_check(st):
                return -MATE + ply
            return 0
        if depth <= 0:
            return self.quiesce(st, alpha, beta, ply)
        best = -MATE * 2
        for mv in _order(st, moves):
            score = -self.negamax(apply_move(st, mv), depth - 1, -beta, -alpha, ply + 1)
            if self.aborted:
                return best if best > -MATE else alpha
            if score > best:
                best = score
            if score > alpha:
                alpha = score
            if alpha >= beta:
                break
        return best

    def root(self, st: State, depth: int) -> list[tuple[int, Move]]:
        scored = []
        alpha = -MATE * 2
        for mv in _order(st, legal_moves(st)):
            score = -self.negamax(apply_move(st, mv), depth - 1, -MATE * 2, -alpha, 1)
            if self.aborted:
                break
            scored.append((score, mv))
            if score > alpha:
                alpha = score
        scored.sort(key=lambda t: -t[0])
        return scored

    def search_best(self, st: State, max_depth: int, time_limit: float = 1.2,
                    randomness: int = 0) -> Move | None:
        deadline = time.monotonic() + time_limit
        self.deadline = deadline
        best_scored: list[tuple[int, Move]] = []
        for depth in range(1, max_depth + 1):
            scored = self.root(st, depth)
            if scored:
                best_scored = scored
                self.depth_reached = depth
            if self.aborted or time.monotonic() > deadline:
                break
        if not best_scored:
            moves = legal_moves(st)
            return random.choice(moves) if moves else None
        if randomness > 0:
            top = best_scored[0][0]
            window = [m for s, m in best_scored if s >= top - randomness]
            if window:
                return random.choice(window)
        return best_scored[0][1]


LEVELS = {
    "casual": (2, 0.35, 70),
    "club": (3, 0.8, 0),
    "master": (5, 1.8, 0),
}


def choose_move(st: State, level: str = "club") -> Move | None:
    depth, seconds, rnd = LEVELS.get(level, LEVELS["club"])
    started = time.perf_counter()
    searcher = Searcher()
    move = searcher.search_best(st, depth, seconds, randomness=rnd)
    elapsed = (time.perf_counter() - started) * 1000.0
    log.info("search level=%s max_depth=%d reached=%d nodes=%d aborted=%s "
             "randomness=%dcp %.0f ms → %s",
             level, depth, searcher.depth_reached, searcher.nodes,
             searcher.aborted, rnd, elapsed,
             move.uci() if move else None)
    log.debug("yielded %d times to keep the UI responsive", searcher.yields)
    log.debug("diagram: %s", st.to_fen())
    return move
