// Chess rules engine — a faithful port of chess_app/chesslib.py.
// Square 0 = a8, 63 = h1; file = sq & 7, rank = sq >> 3. Uppercase = white.
export const WHITE = "w", BLACK = "b";
export const FILES = "abcdefgh";
export const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

const A8 = 0, H8 = 7, A1 = 56, H1 = 63, E1 = 60, E8 = 4;

export const PIECE_VALUE = { P: 100, N: 320, B: 330, R: 500, Q: 900, K: 0 };

const KNIGHT_OFFSETS = [[1, 2], [2, 1], [2, -1], [1, -2], [-1, -2], [-2, -1], [-2, 1], [-1, 2]];
const DIAG = [[1, 1], [1, -1], [-1, -1], [-1, 1]];
const ORTHO = [[1, 0], [-1, 0], [0, 1], [0, -1]];
const KING_OFFSETS = [...DIAG, ...ORTHO];

export const other = (c) => (c === WHITE ? BLACK : WHITE);
export const colorOf = (p) => (p === p.toUpperCase() ? WHITE : BLACK);
export const sqName = (sq) => FILES[sq & 7] + String(8 - (sq >> 3));
export function sqIndex(name) {
  return (8 - Number(name[1])) * 8 + FILES.indexOf(name[0]);
}

// ---------------------------------------------------------------- state ----
export function fromFen(fen) {
  const parts = fen.trim().split(/\s+/);
  const rows = parts[0].split("/");
  if (rows.length !== 8) throw new Error("bad FEN: " + fen);
  const sq = new Array(64).fill(null);
  rows.forEach((row, r) => {
    let f = 0;
    for (const ch of row) {
      if (ch >= "1" && ch <= "8") f += Number(ch);
      else { sq[r * 8 + f] = ch; f += 1; }
    }
  });
  const st = {
    squares: sq,
    turn: parts[1] || WHITE,
    castling: parts[2] && parts[2] !== "-" ? parts[2] : "",
    ep: parts[3] && parts[3] !== "-" ? sqIndex(parts[3]) : null,
    halfmove: parts[4] ? Number(parts[4]) : 0,
    fullmove: parts[5] ? Number(parts[5]) : 1,
    keys: [],
  };
  st.keys = [key(st)];
  return st;
}

export function toFen(st) {
  const rows = [];
  for (let r = 0; r < 8; r++) {
    let row = "", empty = 0;
    for (let f = 0; f < 8; f++) {
      const p = st.squares[r * 8 + f];
      if (p === null) empty++;
      else { if (empty) { row += empty; empty = 0; } row += p; }
    }
    if (empty) row += empty;
    rows.push(row);
  }
  return [rows.join("/"), st.turn, st.castling || "-",
          st.ep === null ? "-" : sqName(st.ep),
          String(st.halfmove), String(st.fullmove)].join(" ");
}

export function copyState(st) {
  return {
    squares: st.squares.slice(), turn: st.turn, castling: st.castling,
    ep: st.ep, halfmove: st.halfmove, fullmove: st.fullmove, keys: st.keys.slice(),
  };
}

const key = (st) =>
  st.squares.map((p) => p || ".").join("") + "|" + st.turn + "|" +
  (st.castling || "-") + "|" + (st.ep === null ? "-" : st.ep);

export const at = (st, sq) => st.squares[sq];

export function kingSquare(st, color) {
  const target = color === WHITE ? "K" : "k";
  return st.squares.indexOf(target);
}

// ------------------------------------------------------------- attacks ----
export function attacked(st, sq, by) {
  const f = sq & 7, r = sq >> 3, sqs = st.squares;

  const pawnRank = r + (by === WHITE ? 1 : -1);
  const pawn = by === WHITE ? "P" : "p";
  if (pawnRank >= 0 && pawnRank < 8) {
    for (const df of [-1, 1]) {
      const nf = f + df;
      if (nf >= 0 && nf < 8 && sqs[pawnRank * 8 + nf] === pawn) return true;
    }
  }

  const knight = by === WHITE ? "N" : "n";
  for (const [df, dr] of KNIGHT_OFFSETS) {
    const nf = f + df, nr = r + dr;
    if (nf >= 0 && nf < 8 && nr >= 0 && nr < 8 && sqs[nr * 8 + nf] === knight) return true;
  }

  const king = by === WHITE ? "K" : "k";
  for (const [df, dr] of KING_OFFSETS) {
    const nf = f + df, nr = r + dr;
    if (nf >= 0 && nf < 8 && nr >= 0 && nr < 8 && sqs[nr * 8 + nf] === king) return true;
  }

  const sliders = [
    [DIAG, by === WHITE ? ["B", "Q"] : ["b", "q"]],
    [ORTHO, by === WHITE ? ["R", "Q"] : ["r", "q"]],
  ];
  for (const [dirs, letters] of sliders) {
    for (const [df, dr] of dirs) {
      let nf = f + df, nr = r + dr;
      while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
        const p = sqs[nr * 8 + nf];
        if (p !== null) { if (letters.includes(p)) return true; break; }
        nf += df; nr += dr;
      }
    }
  }
  return false;
}

export function inCheck(st, color = st.turn) {
  const k = kingSquare(st, color);
  return k !== -1 && attacked(st, k, other(color));
}

// --------------------------------------------------------------- moves ----
export function pseudoMoves(st) {
  const moves = [], me = st.turn, sqs = st.squares;
  for (let frm = 0; frm < 64; frm++) {
    const p = sqs[frm];
    if (p === null || colorOf(p) !== me) continue;
    const f = frm & 7, r = frm >> 3, kind = p.toUpperCase();

    if (kind === "P") {
      const fwd = me === WHITE ? -1 : 1;
      const startRank = me === WHITE ? 6 : 1;
      const promoRank = me === WHITE ? 0 : 7;
      const nr = r + fwd;
      if (nr >= 0 && nr < 8 && sqs[nr * 8 + f] === null) {
        const to = nr * 8 + f;
        if (nr === promoRank) {
          for (const pr of ["Q", "R", "B", "N"]) moves.push({ frm, to, promo: pr });
        } else {
          moves.push({ frm, to });
          if (r === startRank) {
            const nr2 = r + 2 * fwd;
            if (sqs[nr2 * 8 + f] === null) moves.push({ frm, to: nr2 * 8 + f });
          }
        }
      }
      for (const df of [-1, 1]) {
        const nf = f + df;
        if (!(nf >= 0 && nf < 8 && nr >= 0 && nr < 8)) continue;
        const to = nr * 8 + nf, target = sqs[to];
        if (target !== null && colorOf(target) !== me) {
          if (nr === promoRank) {
            for (const pr of ["Q", "R", "B", "N"]) moves.push({ frm, to, promo: pr, captured: target });
          } else moves.push({ frm, to, captured: target });
        } else if (target === null && st.ep !== null && to === st.ep) {
          const victim = sqs[r * 8 + nf];
          if (victim !== null && victim.toUpperCase() === "P" && colorOf(victim) !== me) {
            moves.push({ frm, to, ep: true, captured: victim });
          }
        }
      }
    } else if (kind === "N") {
      for (const [df, dr] of KNIGHT_OFFSETS) {
        const nf = f + df, nr = r + dr;
        if (nf < 0 || nf > 7 || nr < 0 || nr > 7) continue;
        const to = nr * 8 + nf, t = sqs[to];
        if (t === null || colorOf(t) !== me) moves.push({ frm, to, captured: t });
      }
    } else if (kind === "B" || kind === "R" || kind === "Q") {
      const dirs = kind === "B" ? DIAG : kind === "R" ? ORTHO : [...DIAG, ...ORTHO];
      for (const [df, dr] of dirs) {
        let nf = f + df, nr = r + dr;
        while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
          const to = nr * 8 + nf, t = sqs[to];
          if (t === null) moves.push({ frm, to });
          else { if (colorOf(t) !== me) moves.push({ frm, to, captured: t }); break; }
          nf += df; nr += dr;
        }
      }
    } else if (kind === "K") {
      for (const [df, dr] of KING_OFFSETS) {
        const nf = f + df, nr = r + dr;
        if (nf < 0 || nf > 7 || nr < 0 || nr > 7) continue;
        const to = nr * 8 + nf, t = sqs[to];
        if (t === null || colorOf(t) !== me) moves.push({ frm, to, captured: t });
      }
      if (me === WHITE && frm === E1 && !attacked(st, E1, BLACK)) {
        if (st.castling.includes("K") && sqs[61] === null && sqs[62] === null &&
            sqs[63] === "R" && !attacked(st, 61, BLACK) && !attacked(st, 62, BLACK)) {
          moves.push({ frm: E1, to: 62, castle: "K" });
        }
        if (st.castling.includes("Q") && sqs[59] === null && sqs[58] === null &&
            sqs[57] === null && sqs[56] === "R" &&
            !attacked(st, 59, BLACK) && !attacked(st, 58, BLACK)) {
          moves.push({ frm: E1, to: 58, castle: "Q" });
        }
      } else if (me === BLACK && frm === E8 && !attacked(st, E8, WHITE)) {
        if (st.castling.includes("k") && sqs[5] === null && sqs[6] === null &&
            sqs[7] === "r" && !attacked(st, 5, WHITE) && !attacked(st, 6, WHITE)) {
          moves.push({ frm: E8, to: 6, castle: "K" });
        }
        if (st.castling.includes("q") && sqs[3] === null && sqs[2] === null &&
            sqs[1] === null && sqs[0] === "r" &&
            !attacked(st, 3, WHITE) && !attacked(st, 2, WHITE)) {
          moves.push({ frm: E8, to: 2, castle: "Q" });
        }
      }
    }
  }
  return moves;
}

export function applyMove(st, mv) {
  const ns = copyState(st), sqs = ns.squares;
  const p = sqs[mv.frm];
  if (!p) throw new Error("no piece on " + sqName(mv.frm));
  const me = colorOf(p);

  sqs[mv.frm] = null;
  if (mv.ep) sqs[(mv.frm >> 3) * 8 + (mv.to & 7)] = null;
  sqs[mv.to] = mv.promo ? (me === WHITE ? mv.promo.toUpperCase() : mv.promo.toLowerCase()) : p;

  if (mv.castle) {
    if (mv.castle === "K") {
      sqs[me === WHITE ? 61 : 5] = sqs[me === WHITE ? 63 : 7];
      sqs[me === WHITE ? 63 : 7] = null;
    } else {
      sqs[me === WHITE ? 59 : 3] = sqs[me === WHITE ? 56 : 0];
      sqs[me === WHITE ? 56 : 0] = null;
    }
  }

  let rights = ns.castling;
  if (p === "K") rights = rights.replace(/[KQ]/g, "");
  else if (p === "k") rights = rights.replace(/[kq]/g, "");
  if (mv.frm === H1 || mv.to === H1) rights = rights.replace("K", "");
  if (mv.frm === A1 || mv.to === A1) rights = rights.replace("Q", "");
  if (mv.frm === H8 || mv.to === H8) rights = rights.replace("k", "");
  if (mv.frm === A8 || mv.to === A8) rights = rights.replace("q", "");
  ns.castling = rights;

  ns.ep = null;
  if (p.toUpperCase() === "P" && Math.abs((mv.to >> 3) - (mv.frm >> 3)) === 2) {
    ns.ep = (mv.to + mv.frm) >> 1;
  }
  ns.halfmove = (p.toUpperCase() === "P" || mv.captured) ? 0 : st.halfmove + 1;
  ns.fullmove = st.fullmove + (me === BLACK ? 1 : 0);
  ns.turn = other(me);
  ns.keys.push(key(ns));
  return ns;
}

export function legalMoves(st) {
  const me = st.turn, out = [];
  for (const mv of pseudoMoves(st)) {
    const ns = applyMove(st, mv);
    const k = kingSquare(ns, me);
    if (k === -1 || !attacked(ns, k, other(me))) out.push(mv);
  }
  return out;
}

// ----------------------------------------------------------------- SAN ----
export function san(st, mv, moves) {
  let base;
  if (mv.castle) {
    base = mv.castle === "K" ? "O-O" : "O-O-O";
  } else {
    const p = st.squares[mv.frm], kind = p.toUpperCase();
    if (kind === "P") {
      base = mv.captured ? FILES[mv.frm & 7] + "x" : "";
      base += sqName(mv.to);
      if (mv.promo) base += "=" + mv.promo;
    } else {
      const all = moves || legalMoves(st);
      const rivals = all.filter((m) => m.to === mv.to && m.frm !== mv.frm &&
        st.squares[m.frm] && st.squares[m.frm].toUpperCase() === kind);
      let disc = "";
      if (rivals.length) {
        const sameFile = rivals.some((m) => (m.frm & 7) === (mv.frm & 7));
        const sameRank = rivals.some((m) => (m.frm >> 3) === (mv.frm >> 3));
        if (!sameFile) disc = FILES[mv.frm & 7];
        else if (!sameRank) disc = String(8 - (mv.frm >> 3));
        else disc = sqName(mv.frm);
      }
      base = kind + disc + (mv.captured ? "x" : "") + sqName(mv.to);
    }
  }
  const ns = applyMove(st, mv);
  if (inCheck(ns)) base += legalMoves(ns).length ? "+" : "#";
  return base;
}

// -------------------------------------------------------------- status ----
export function insufficientMaterial(st) {
  let knights = 0, bishopsDark = 0, bishopsLight = 0;
  for (let sq = 0; sq < 64; sq++) {
    const p = st.squares[sq];
    if (!p) continue;
    const k = p.toUpperCase();
    if (k === "K") continue;
    if (k === "N") knights++;
    else if (k === "B") {
      if (((sq & 7) + (sq >> 3)) % 2 === 0) bishopsDark++; else bishopsLight++;
    } else return false;
  }
  const total = knights + bishopsDark + bishopsLight;
  if (total === 0) return true;
  if (total === 1) return true;
  if (knights === 0 && (bishopsDark === 0 || bishopsLight === 0)) return true;
  return false;
}

/** Returns [winner|null, reason]; ["ongoing", ""] while play continues. */
export function outcome(st, moves) {
  const all = moves || legalMoves(st);
  if (!all.length) return inCheck(st) ? [other(st.turn), "checkmate"] : [null, "stalemate"];
  if (st.halfmove >= 100) return [null, "fifty-move rule"];
  if (insufficientMaterial(st)) return [null, "insufficient material"];
  const k = key(st);
  if (st.keys.filter((x) => x === k).length >= 3) return [null, "threefold repetition"];
  return ["ongoing", ""];
}

export function perft(st, depth) {
  if (depth === 0) return 1;
  let total = 0;
  for (const mv of legalMoves(st)) total += perft(applyMove(st, mv), depth - 1);
  return total;
}
