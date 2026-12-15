"""Game controller — all app logic, zero GTK. Testable headless."""
from __future__ import annotations

import logging

from .ai import evaluate
from .i18n import normalise_language, tr
from .chesslib import (BLACK, START_FEN, WHITE, Move, State, apply_move,
                       in_check, legal_moves, outcome, san, sq_name)
from .ui import View

log = logging.getLogger("chessgame")
COLOR_NAME = {WHITE: "White", BLACK: "Black"}
SET_SIZE = {"P": 8, "N": 2, "B": 2, "R": 2, "Q": 1}


class Game:
    def __init__(self, difficulty: str = "club", mode: str = "ai", human: str = WHITE,
                 language: str = "en"):
        self.difficulty = difficulty
        self.mode = mode
        self.human = human
        self.language = normalise_language(language)
        self.new_game()

    def _color_name(self, color: str) -> str:
        return tr(self.language, "color.white" if color == WHITE else "color.black")

    # -- lifecycle --------------------------------------------------------- #
    def new_game(self) -> None:
        self.state = State.from_fen(START_FEN)
        self.view = View(state=self.state, difficulty=self.difficulty, mode=self.mode,
                         language=self.language)
        self.history: list[State] = []
        self.sans: list[str] = []
        self.captured = {WHITE: [], BLACK: []}
        self.last_move_info: dict = {}
        self.result: tuple[str | None, str] | None = None
        self.pending_anim: tuple | None = None
        self._sync()
        log.info("new game (difficulty=%s mode=%s human=%s)", self.difficulty,
                 self.mode, COLOR_NAME.get(self.human, self.human))

    def load_fen(self, fen: str) -> None:
        """Start from an arbitrary position.

        Capture history is deliberately *not* derived from the board. A sparse or
        composed position would then claim pieces were captured that never
        existed on the board — an endgame study showed eight phantom pawns in
        each player row. The material readout still describes the imbalance.
        """
        self.state = State.from_fen(fen)
        self.history = []
        self.sans = []
        self.captured = {WHITE: [], BLACK: []}
        self.pending_anim = None
        self.view.selected = None
        self.view.legal = []
        self.view.last_move = None
        self._sync()
        log.info("loaded position: %s", fen)

    def _sync(self) -> None:
        v = self.view
        v.state = self.state
        v.language = self.language
        v.moves_san = self.sans
        v.captured_white = self.captured[WHITE]
        v.captured_black = self.captured[BLACK]
        v.difficulty = self.difficulty
        v.mode = self.mode
        k = self.state.king_square(self.state.turn)
        v.check_sq = k if in_check(self.state) else None
        out, reason = outcome(self.state)
        self.result = (out, reason) if out != "ongoing" else None
        if self.result:
            winner, why = self.result
            if winner in (WHITE, BLACK):
                name = self._color_name(winner)
                v.status = tr(self.language, "status.checkmate", color=name)
                v.result_headline = tr(self.language, "result.checkmate")
                v.result_detail = tr(self.language, "result.win_detail",
                                     count=len(self.sans),
                                     color=name, moves=len(self.sans))
            else:
                reason = tr(self.language, f"reason.{why}")
                v.status = tr(self.language, "status.draw", reason=reason)
                v.result_headline = tr(self.language, "result.draw")
                v.result_detail = tr(self.language, "result.draw_detail",
                                     count=len(self.sans),
                                     reason=reason, moves=len(self.sans))
            v.subtitle = tr(self.language, "subtitle.moves",
                            count=len(self.sans), n=len(self.sans))
            v.result = why
            v.selected = None
            v.legal = []
            log.info("game over: %s (%s)", v.status, why)
        else:
            v.result = None
            v.result_headline = ""
            v.result_detail = ""
            v.in_check = v.check_sq is not None
            v.check_replies = 0
            v.check_all_king = False
            if v.in_check:
                replies = legal_moves(self.state)
                king = self.state.king_square(self.state.turn)
                v.check_replies = len(replies)
                v.check_all_king = all(m.frm == king for m in replies)
                v.status = tr(self.language, "status.in_check",
                              color=self._color_name(self.state.turn))
            else:
                v.status = tr(self.language, "status.to_move",
                              color=self._color_name(self.state.turn))
            v.subtitle = tr(self.language, "subtitle.move",
                            n=self.state.fullmove) + (
                tr(self.language, "subtitle.check") if v.in_check else "")
        # advantage for the eval bar (white-relative centipawns)
        v.eval_cp = evaluate(self.state)
        if v.selected is not None:
            piece = self.state.at(v.selected)
            if piece is None or (piece.isupper() != (self.state.turn == WHITE)):
                v.selected = None
                v.legal = []

    # -- interaction ------------------------------------------------------- #
    def legal_from(self, sq: int) -> list[Move]:
        return [m for m in legal_moves(self.state) if m.frm == sq]

    def _own(self, sq: int) -> bool:
        piece = self.state.at(sq)
        return piece is not None and piece.isupper() == (self.state.turn == WHITE)

    def click_square(self, sq: int) -> dict:
        v = self.view
        if self.result:
            return {"kind": "none"}
        if self.mode == "ai" and self.state.turn != self.human:
            return {"kind": "none"}

        if v.selected is not None:
            targets = [m for m in v.legal if m.to == sq]
            if targets:
                promos = [m for m in targets if m.promo]
                if promos:
                    return {"kind": "promote", "sq": sq, "color": self.state.turn,
                            "options": [m.promo for m in targets]}
                self.play(targets[0])
                return {"kind": "moved"}
            if sq == v.selected:                 # clicking the piece again deselects
                log.debug("%s: deselect (same square)", sq_name(sq))
                v.selected = None
                v.legal = []
                return {"kind": "deselect"}
            if self._own(sq):
                self._select(sq)
                return {"kind": "select"}
            v.selected = None
            v.legal = []
            return {"kind": "deselect"}

        if self._own(sq):
            self._select(sq)
            return {"kind": "select"}
        return {"kind": "none"}

    def _select(self, sq: int) -> None:
        self.view.selected = sq
        self.view.legal = self.legal_from(sq)
        piece = self.state.at(sq) or "?"
        piece_key = {"P": "pawn", "N": "knight", "B": "bishop", "R": "rook",
                     "Q": "queen", "K": "king"}.get(piece.upper(), "unknown")
        name = tr(self.language, f"piece.{piece_key}")
        if self.view.legal:
            self.view.hint = ""
            log.debug("select %s (%s): %d legal moves %s", sq_name(sq), piece,
                      len(self.view.legal), [m.uci() for m in self.view.legal])
        elif self.view.check_sq is not None:
            # the whole point: say WHY nothing happens
            self.view.hint = tr(self.language, "hint.in_check", piece=name)
            log.info("select %s (%s): no legal moves — in check, %d replies",
                     sq_name(sq), piece, self.view.check_replies)
        else:
            self.view.hint = tr(self.language, "hint.no_moves", piece=name)
            log.info("select %s (%s): no legal moves", sq_name(sq), piece)

    def play_promotion(self, letter: str) -> None:
        for m in self.view.legal:
            if m.promo == letter:
                self.play(m)
                return

    def play(self, mv: Move) -> None:
        mover = self.state.turn
        piece = self.state.at(mv.frm)
        self.history.append(self.state)
        if mv.captured:
            self.captured[mover].append(mv.captured)
        self.sans.append(san(self.state, mv, legal_moves(self.state)))

        rook_anim = None
        if mv.castle:
            rook = "R" if mover == WHITE else "r"
            if mv.castle == "K":
                rook_anim = (rook, 63 if mover == WHITE else 7,
                             61 if mover == WHITE else 5)
            else:
                rook_anim = (rook, 56 if mover == WHITE else 0,
                             59 if mover == WHITE else 3)

        self.last_move_info = {"capture": bool(mv.captured), "castle": mv.castle,
                               "promo": mv.promo}
        self.state = apply_move(self.state, mv)
        log.info("move %d%s. %s   %s→%s%s%s%s",
                 self.history[-1].fullmove, "" if mover == WHITE else "",
                 self.sans[-1], sq_name(mv.frm), sq_name(mv.to),
                 "  capture=" + mv.captured if mv.captured else "",
                 "  castle=" + mv.castle if mv.castle else "",
                 "  promo=" + mv.promo if mv.promo else "")
        self.view.selected = None
        self.view.legal = []
        self.view.hint = ""
        self.view.last_move = (mv.frm, mv.to)
        self.pending_anim = (piece, mv.frm, mv.to, rook_anim)
        self._sync()

    def _pop(self) -> None:
        self.state = self.history.pop()
        if self.sans:
            self.sans.pop()

    def _captures_from(self, st: State) -> dict:
        out = {WHITE: [], BLACK: []}
        for color in (WHITE, BLACK):
            mine = {k: 0 for k in SET_SIZE}
            for p in st.squares:
                if p and p.isupper() == (color == WHITE):
                    kind = p.upper()
                    if kind in mine:          # kings are not capturable
                        mine[kind] += 1
            taker = BLACK if color == WHITE else WHITE
            for kind, total in SET_SIZE.items():
                letter = kind if color == WHITE else kind.lower()
                out[taker].extend([letter] * max(0, total - mine[kind]))
        return out

    def undo(self) -> None:
        """Step back to the human's turn (both plies when the engine replied)."""
        if not self.history:
            log.debug("undo ignored: no history")
            return
        before = len(self.history)
        self._pop()
        # in AI mode a single pop can leave the engine on move with no way to
        # continue -> keep unwinding until it is the human's turn again
        while self.mode == "ai" and self.history and self.state.turn != self.human:
            self._pop()
        self.captured = self._captures_from(self.state)
        self.view.last_move = None
        self.pending_anim = None
        self._sync()
        log.info("undo: removed %d ply, now %s (turn=%s)", before - len(self.history),
                 self.state.to_fen(), self.state.turn)

    def flip(self) -> None:
        self.view.orientation = "b" if self.view.orientation == "w" else "w"
        log.info("board flipped → %s at the bottom",
                 "black" if self.view.orientation == "b" else "white")

    def set_difficulty(self, key: str) -> None:
        if key == "human":
            self.mode = "human"
        else:
            self.mode = "ai"
            self.difficulty = key
        self._sync()
        log.info("mode=%s difficulty=%s", self.mode, self.difficulty)

    def set_language(self, language: str) -> str:
        """Switch every view string to ``language`` and repaint status."""
        self.language = normalise_language(language)
        self.view.language = self.language
        self.view.hint = ""
        self._sync()
        log.info("language=%s", self.language)
        return self.language

    # -- engine ------------------------------------------------------------- #
    def ai_to_move(self) -> bool:
        return self.mode == "ai" and self.result is None and self.state.turn != self.human

    def ai_move(self) -> Move | None:
        """Blocking — always call this off the UI thread."""
        from .ai import choose_move
        if not self.ai_to_move():
            return None
        return choose_move(self.state, self.difficulty)
