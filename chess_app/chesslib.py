"""Complete chess rules engine — pure stdlib, no dependencies.

Board indexing: square 0 = a8 (top-left as displayed), 63 = h1.
    file = sq & 7   (0 = a-file)
    rank = sq >> 3  (0 = 8th rank, 7 = 1st rank)

Pieces are single chars: uppercase = white, lowercase = black.
"""
from __future__ import annotations

from dataclasses import dataclass, field

WHITE, BLACK = "w", "b"
FILES = "abcdefgh"

A8, H8, A1, H1, E1, E8 = 0, 7, 56, 63, 60, 4

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

PIECE_VALUE = {"P": 100, "N": 320, "B": 330, "R": 500, "Q": 900, "K": 0}

KNIGHT_OFFSETS = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
DIAG = [(1, 1), (1, -1), (-1, -1), (-1, 1)]
ORTHO = [(1, 0), (-1, 0), (0, 1), (0, -1)]
KING_OFFSETS = DIAG + ORTHO


def other(color: str) -> str:
    return BLACK if color == WHITE else WHITE


def color_of(piece: str) -> str:
    return WHITE if piece.isupper() else BLACK


def sq_name(sq: int) -> str:
    return FILES[sq & 7] + str(8 - (sq >> 3))


def sq_index(name: str) -> int:
    return (8 - int(name[1])) * 8 + FILES.index(name[0])


@dataclass(frozen=True)
class Move:
    frm: int
    to: int
    promo: str | None = None       # "Q" | "R" | "B" | "N"
    ep: bool = False               # en-passant capture
    castle: str | None = None      # "K" | "Q"
    captured: str | None = None    # piece char taken (for SAN / undo display)

    def uci(self) -> str:
        return sq_name(self.frm) + sq_name(self.to) + (self.promo.lower() if self.promo else "")

    def __str__(self) -> str:
        return self.uci()


# --------------------------------------------------------------------------- #
#  State
# --------------------------------------------------------------------------- #
@dataclass
class State:
    squares: list            # 64 entries: None or piece char
    turn: str = WHITE
    castling: str = "KQkq"   # subset of KQkq
    ep: int | None = None    # en-passant target square
    halfmove: int = 0
    fullmove: int = 1
    keys: list = field(default_factory=list)   # position keys for repetition

    # -- construction ------------------------------------------------------ #
    @classmethod
    def from_fen(cls, fen: str) -> "State":
        parts = fen.split()
        rows = parts[0].split("/")
        if len(rows) != 8:
            raise ValueError(f"bad FEN: {fen}")
        squares: list = [None] * 64
        for r, row in enumerate(rows):
            f = 0
            for ch in row:
                if ch.isdigit():
                    f += int(ch)
                else:
                    squares[r * 8 + f] = ch
                    f += 1
        turn = parts[1] if len(parts) > 1 else WHITE
        castling = parts[2] if len(parts) > 2 and parts[2] != "-" else ""
        ep = sq_index(parts[3]) if len(parts) > 3 and parts[3] != "-" else None
        half = int(parts[4]) if len(parts) > 4 else 0
        full = int(parts[5]) if len(parts) > 5 else 1
        st = cls(squares, turn, castling, ep, half, full)
        st.keys = [st.key()]
        return st

    def to_fen(self) -> str:
        rows = []
        for r in range(8):
            empty = 0
            row = ""
            for f in range(8):
                p = self.squares[r * 8 + f]
                if p is None:
                    empty += 1
                else:
                    if empty:
                        row += str(empty)
                        empty = 0
                    row += p
            if empty:
                row += str(empty)
            rows.append(row)
        return " ".join([
            "/".join(rows),
            self.turn,
            self.castling or "-",
            sq_name(self.ep) if self.ep is not None else "-",
            str(self.halfmove),
            str(self.fullmove),
        ])

    def copy(self) -> "State":
        return State(self.squares[:], self.turn, self.castling, self.ep,
                     self.halfmove, self.fullmove, self.keys[:])

    def key(self) -> str:
        board = "".join(p or "." for p in self.squares)
        return f"{board}|{self.turn}|{self.castling or '-'}|{self.ep if self.ep is not None else '-'}"

    # -- inspection -------------------------------------------------------- #
    def at(self, sq: int) -> str | None:
        return self.squares[sq]

    def king_square(self, color: str) -> int | None:
        target = "K" if color == WHITE else "k"
        try:
            return self.squares.index(target)
        except ValueError:
            return None

    def pieces(self, color: str) -> list[tuple[int, str]]:
        out = []
        for sq, p in enumerate(self.squares):
            if p is not None and color_of(p) == color:
                out.append((sq, p))
        return out


# --------------------------------------------------------------------------- #
#  Attack detection
# --------------------------------------------------------------------------- #
def attacked(st: State, sq: int, by: str) -> bool:
    f, r = sq & 7, sq >> 3
    sqs = st.squares

    # pawns
    d = 1 if by == WHITE else -1        # attacker sits on rank r+d
    pawn = "P" if by == WHITE else "p"
    nr = r + d
    if 0 <= nr < 8:
        for df in (-1, 1):
            nf = f + df
            if 0 <= nf < 8 and sqs[nr * 8 + nf] == pawn:
                return True

    # knights
    knight = "N" if by == WHITE else "n"
    for df, dr in KNIGHT_OFFSETS:
        nf, nr = f + df, r + dr
        if 0 <= nf < 8 and 0 <= nr < 8 and sqs[nr * 8 + nf] == knight:
            return True

    # king
    king = "K" if by == WHITE else "k"
    for df, dr in KING_OFFSETS:
        nf, nr = f + df, r + dr
        if 0 <= nf < 8 and 0 <= nr < 8 and sqs[nr * 8 + nf] == king:
            return True

    # sliding: bishops/queens then rooks/queens
    for dirs, letters in ((DIAG, ("B", "Q") if by == WHITE else ("b", "q")),
                          (ORTHO, ("R", "Q") if by == WHITE else ("r", "q"))):
        for df, dr in dirs:
            nf, nr = f + df, r + dr
            while 0 <= nf < 8 and 0 <= nr < 8:
                p = sqs[nr * 8 + nf]
                if p is not None:
                    if p in letters:
                        return True
                    break
                nf += df
                nr += dr
    return False


def in_check(st: State, color: str | None = None) -> bool:
    color = color or st.turn
    k = st.king_square(color)
    return k is not None and attacked(st, k, other(color))


# --------------------------------------------------------------------------- #
#  Move generation
# --------------------------------------------------------------------------- #
def _pseudo_moves(st: State) -> list[Move]:
    moves: list[Move] = []
    me = st.turn
    sqs = st.squares
    for frm, p in enumerate(sqs):
        if p is None or color_of(p) != me:
            continue
        f, r = frm & 7, frm >> 3
        kind = p.upper()

        if kind == "P":
            fwd = -1 if me == WHITE else 1
            start_rank = 6 if me == WHITE else 1
            promo_rank = 0 if me == WHITE else 7
            nr = r + fwd
            if 0 <= nr < 8 and sqs[nr * 8 + f] is None:
                to = nr * 8 + f
                if nr == promo_rank:
                    for pr in ("Q", "R", "B", "N"):
                        moves.append(Move(frm, to, promo=pr))
                else:
                    moves.append(Move(frm, to))
                    if r == start_rank:
                        nr2 = r + 2 * fwd
                        if sqs[nr2 * 8 + f] is None:
                            moves.append(Move(frm, nr2 * 8 + f))
            for df in (-1, 1):
                nf = f + df
                if not (0 <= nf < 8 and 0 <= nr < 8):
                    continue
                to = nr * 8 + nf
                target = sqs[to]
                if target is not None and color_of(target) != me:
                    if nr == promo_rank:
                        for pr in ("Q", "R", "B", "N"):
                            moves.append(Move(frm, to, promo=pr, captured=target))
                    else:
                        moves.append(Move(frm, to, captured=target))
                elif target is None and st.ep is not None and to == st.ep:
                    victim = sqs[r * 8 + nf]
                    if victim is not None and victim.upper() == "P" and color_of(victim) != me:
                        moves.append(Move(frm, to, ep=True, captured=victim))

        elif kind == "N":
            for df, dr in KNIGHT_OFFSETS:
                nf, nr = f + df, r + dr
                if 0 <= nf < 8 and 0 <= nr < 8:
                    to = nr * 8 + nf
                    t = sqs[to]
                    if t is None or color_of(t) != me:
                        moves.append(Move(frm, to, captured=t))

        elif kind in ("B", "R", "Q"):
            dirs = DIAG if kind == "B" else ORTHO if kind == "R" else DIAG + ORTHO
            for df, dr in dirs:
                nf, nr = f + df, r + dr
                while 0 <= nf < 8 and 0 <= nr < 8:
                    to = nr * 8 + nf
                    t = sqs[to]
                    if t is None:
                        moves.append(Move(frm, to))
                    else:
                        if color_of(t) != me:
                            moves.append(Move(frm, to, captured=t))
                        break
                    nf += df
                    nr += dr

        elif kind == "K":
            for df, dr in KING_OFFSETS:
                nf, nr = f + df, r + dr
                if 0 <= nf < 8 and 0 <= nr < 8:
                    to = nr * 8 + nf
                    t = sqs[to]
                    if t is None or color_of(t) != me:
                        moves.append(Move(frm, to, captured=t))
            # castling
            if me == WHITE and frm == E1 and not attacked(st, E1, BLACK):
                if "K" in st.castling and sqs[61] is None and sqs[62] is None \
                        and sqs[63] == "R" and not attacked(st, 61, BLACK) \
                        and not attacked(st, 62, BLACK):
                    moves.append(Move(E1, 62, castle="K"))
                if "Q" in st.castling and sqs[59] is None and sqs[58] is None \
                        and sqs[57] is None and sqs[56] == "R" \
                        and not attacked(st, 59, BLACK) and not attacked(st, 58, BLACK):
                    moves.append(Move(E1, 58, castle="Q"))
            elif me == BLACK and frm == E8 and not attacked(st, E8, WHITE):
                if "k" in st.castling and sqs[5] is None and sqs[6] is None \
                        and sqs[7] == "r" and not attacked(st, 5, WHITE) \
                        and not attacked(st, 6, WHITE):
                    moves.append(Move(E8, 6, castle="K"))
                if "q" in st.castling and sqs[3] is None and sqs[2] is None \
                        and sqs[1] is None and sqs[0] == "r" \
                        and not attacked(st, 3, WHITE) and not attacked(st, 2, WHITE):
                    moves.append(Move(E8, 2, castle="Q"))
    return moves


def apply_move(st: State, mv: Move) -> State:
    """Return a new State with `mv` played (state is not mutated)."""
    ns = st.copy()
    sqs = ns.squares
    p = sqs[mv.frm]
    if p is None:
        raise ValueError(f"no piece on {sq_name(mv.frm)}")
    me = color_of(p)

    sqs[mv.frm] = None
    if mv.ep:
        cap_rank = mv.frm >> 3          # victim sits on the moving pawn's rank
        sqs[cap_rank * 8 + (mv.to & 7)] = None
    sqs[mv.to] = (mv.promo.upper() if me == WHITE else mv.promo.lower()) if mv.promo else p

    if mv.castle:
        if mv.castle == "K":
            sqs[61 if me == WHITE else 5] = sqs[63 if me == WHITE else 7]
            sqs[63 if me == WHITE else 7] = None
        else:
            sqs[59 if me == WHITE else 3] = sqs[56 if me == WHITE else 0]
            sqs[56 if me == WHITE else 0] = None

    # castling rights
    rights = ns.castling
    if p == "K":
        rights = rights.replace("K", "").replace("Q", "")
    elif p == "k":
        rights = rights.replace("k", "").replace("q", "")
    if mv.frm == H1 or mv.to == H1:
        rights = rights.replace("K", "")
    if mv.frm == A1 or mv.to == A1:
        rights = rights.replace("Q", "")
    if mv.frm == H8 or mv.to == H8:
        rights = rights.replace("k", "")
    if mv.frm == A8 or mv.to == A8:
        rights = rights.replace("q", "")
    ns.castling = rights

    # en-passant target
    ns.ep = None
    if p.upper() == "P" and abs((mv.to >> 3) - (mv.frm >> 3)) == 2:
        ns.ep = (mv.to + mv.frm) // 2

    ns.halfmove = 0 if (p.upper() == "P" or mv.captured) else st.halfmove + 1
    ns.fullmove = st.fullmove + (1 if me == BLACK else 0)
    ns.turn = other(me)
    ns.keys.append(ns.key())
    return ns


def legal_moves(st: State) -> list[Move]:
    me = st.turn
    out = []
    for mv in _pseudo_moves(st):
        ns = apply_move(st, mv)
        k = ns.king_square(me)
        if k is None or not attacked(ns, k, other(me)):
            out.append(mv)
    return out


# --------------------------------------------------------------------------- #
#  SAN
# --------------------------------------------------------------------------- #
def san(st: State, mv: Move, moves: list[Move] | None = None) -> str:
    if mv.castle:
        base = "O-O" if mv.castle == "K" else "O-O-O"
    else:
        p = st.squares[mv.frm]
        kind = p.upper()
        if kind == "P":
            base = ""
            if mv.captured:
                base = FILES[mv.frm & 7] + "x"
            base += sq_name(mv.to)
            if mv.promo:
                base += "=" + mv.promo
        else:
            moves = moves if moves is not None else legal_moves(st)
            rivals = [m for m in moves
                      if m.to == mv.to and m.frm != mv.frm
                      and st.squares[m.frm] is not None
                      and st.squares[m.frm].upper() == kind]
            disc = ""
            if rivals:
                same_file = any((m.frm & 7) == (mv.frm & 7) for m in rivals)
                same_rank = any((m.frm >> 3) == (mv.frm >> 3) for m in rivals)
                if not same_file:
                    disc = FILES[mv.frm & 7]
                elif not same_rank:
                    disc = str(8 - (mv.frm >> 3))
                else:
                    disc = sq_name(mv.frm)
            base = kind + disc + ("x" if mv.captured else "") + sq_name(mv.to)

    ns = apply_move(st, mv)
    if in_check(ns):
        base += "#" if not legal_moves(ns) else "+"
    return base


# --------------------------------------------------------------------------- #
#  Game status
# --------------------------------------------------------------------------- #
def insufficient_material(st: State) -> bool:
    minor = {"N": 0, "B": 0}
    bishops_dark = 0
    bishops_light = 0
    for sq, p in enumerate(st.squares):
        if p is None:
            continue
        k = p.upper()
        if k == "K":
            continue
        if k in ("N", "B"):
            minor[k] += 1
            if k == "B":
                if ((sq & 7) + (sq >> 3)) % 2 == 0:
                    bishops_dark += 1
                else:
                    bishops_light += 1
        else:
            return False
    total = minor["N"] + minor["B"]
    if total == 0:
        return True
    if total == 1:
        return True
    if minor["N"] == 0 and (bishops_dark == 0 or bishops_light == 0):
        return True
    return False


def outcome(st: State, moves: list[Move] | None = None) -> tuple[str | None, str]:
    """Return (winner | None for draw, reason). ('ongoing', '') if unfinished."""
    moves = moves if moves is not None else legal_moves(st)
    if not moves:
        if in_check(st):
            return (other(st.turn), "checkmate")
        return (None, "stalemate")
    if st.halfmove >= 100:
        return (None, "fifty-move rule")
    if insufficient_material(st):
        return (None, "insufficient material")
    if st.keys.count(st.key()) >= 3:
        return (None, "threefold repetition")
    return ("ongoing", "")


def perft(st: State, depth: int) -> int:
    if depth == 0:
        return 1
    total = 0
    for mv in legal_moves(st):
        total += perft(apply_move(st, mv), depth - 1)
    return total
