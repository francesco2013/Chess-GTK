// Alpha-beta engine — port of chess_app/ai.py (same tables, same limits).
import {
  BLACK, PIECE_VALUE, WHITE, applyMove, inCheck, legalMoves,
} from "./chess.js";

const MATE = 100000;
const PAWN = [0,0,0,0,0,0,0,0, 50,50,50,50,50,50,50,50, 10,10,20,30,30,20,10,10,
  5,5,10,25,25,10,5,5, 0,0,0,20,20,0,0,0, 5,-5,-10,0,0,-10,-5,5,
  5,10,10,-20,-20,10,10,5, 0,0,0,0,0,0,0,0];
const KNIGHT = [-50,-40,-30,-30,-30,-30,-40,-50, -40,-20,0,0,0,0,-20,-40,
  -30,0,10,15,15,10,0,-30, -30,5,15,20,20,15,5,-30, -30,0,15,20,20,15,0,-30,
  -30,5,10,15,15,10,5,-30, -40,-20,0,5,5,0,-20,-40, -50,-40,-30,-30,-30,-30,-40,-50];
const BISHOP = [-20,-10,-10,-10,-10,-10,-10,-20, -10,0,0,0,0,0,0,-10,
  -10,0,5,10,10,5,0,-10, -10,5,5,10,10,5,5,-10, -10,0,10,10,10,10,0,-10,
  -10,10,10,10,10,10,10,-10, -10,5,0,0,0,0,5,-10, -20,-10,-10,-10,-10,-10,-10,-20];
const ROOK = [0,0,0,0,0,0,0,0, 5,10,10,10,10,10,10,5, -5,0,0,0,0,0,0,-5,
  -5,0,0,0,0,0,0,-5, -5,0,0,0,0,0,0,-5, -5,0,0,0,0,0,0,-5,
  -5,0,0,0,0,0,0,-5, 0,0,0,5,5,0,0,0];
const QUEEN = [-20,-10,-10,-5,-5,-10,-10,-20, -10,0,0,0,0,0,0,-10,
  -10,0,5,5,5,5,0,-10, -5,0,5,5,5,5,0,-5, 0,0,5,5,5,5,0,-5,
  -10,5,5,5,5,5,0,-10, -10,0,5,0,0,0,0,-10, -20,-10,-10,-5,-5,-10,-10,-20];
const KING = [-30,-40,-40,-50,-50,-40,-40,-30, -30,-40,-40,-50,-50,-40,-40,-30,
  -30,-40,-40,-50,-50,-40,-40,-30, -30,-40,-40,-50,-50,-40,-40,-30,
  -20,-30,-30,-40,-40,-30,-30,-20, -10,-20,-20,-20,-20,-20,-20,-10,
  20,20,0,0,0,0,20,20, 20,30,10,0,0,10,30,20];

const TABLES = { P: PAWN, N: KNIGHT, B: BISHOP, R: ROOK, Q: QUEEN, K: KING };

export function evaluate(st) {
  let score = 0;
  const bishops = { w: 0, b: 0 };
  const pawns = { w: new Array(8).fill(0), b: new Array(8).fill(0) };
  for (let sq = 0; sq < 64; sq++) {
    const p = st.squares[sq];
    if (!p) continue;
    const kind = p.toUpperCase(), val = PIECE_VALUE[kind], table = TABLES[kind];
    if (p === p.toUpperCase()) {
      score += val + table[sq];
      if (kind === "B") bishops.w++;
      else if (kind === "P") pawns.w[sq & 7]++;
    } else {
      score -= val + table[sq ^ 56];
      if (kind === "B") bishops.b++;
      else if (kind === "P") pawns.b[sq & 7]++;
    }
  }
  if (bishops.w >= 2) score += 28;
  if (bishops.b >= 2) score -= 28;
  for (const [color, sign] of [["w", 1], ["b", -1]]) {
    const counts = pawns[color];
    counts.forEach((n, f) => {
      if (n > 1) score -= sign * 14 * (n - 1);
      const neighbour = (f > 0 && counts[f - 1]) || (f < 7 && counts[f + 1]);
      if (n && !neighbour) score -= sign * 12;
    });
  }
  return score;
}

function order(st, moves) {
  return moves.slice().sort((a, b) => score(st, a) - score(st, b));
  function score(state, mv) {
    if (mv.captured) return -(PIECE_VALUE[mv.captured.toUpperCase()] * 10 -
      PIECE_VALUE[state.squares[mv.frm].toUpperCase()]);
    if (mv.promo) return -(PIECE_VALUE[mv.promo] + 800);
    return 0;
  }
}

class Searcher {
  constructor(deadline = null) {
    this.deadline = deadline;
    this.nodes = 0;
    this.aborted = false;
    this.depthReached = 0;
  }

  timeout() {
    this.nodes++;
    if (this.deadline === null) return false;
    if ((this.nodes & 1023) === 0 && Date.now() > this.deadline) this.aborted = true;
    return this.aborted;
  }

  quiesce(st, alpha, beta, ply) {
    if (this.timeout()) return alpha;
    const stand = st.turn === "w" ? evaluate(st) : -evaluate(st);
    if (stand >= beta) return beta;
    if (stand > alpha) alpha = stand;
    const moves = legalMoves(st).filter((m) => m.captured || m.promo);
    for (const mv of order(st, moves)) {
      const score = -this.quiesce(applyMove(st, mv), -beta, -alpha, ply + 1);
      if (this.aborted) return alpha;
      if (score >= beta) return beta;
      if (score > alpha) alpha = score;
    }
    return alpha;
  }

  negamax(st, depth, alpha, beta, ply) {
    if (this.timeout()) return alpha;
    const moves = legalMoves(st);
    if (!moves.length) return inCheck(st) ? -MATE + ply : 0;
    if (depth <= 0) return this.quiesce(st, alpha, beta, ply);
    let best = -MATE * 2;
    for (const mv of order(st, moves)) {
      const score = -this.negamax(applyMove(st, mv), depth - 1, -beta, -alpha, ply + 1);
      if (this.aborted) return best > -MATE ? best : alpha;
      if (score > best) best = score;
      if (score > alpha) alpha = score;
      if (alpha >= beta) break;
    }
    return best;
  }

  root(st, depth) {
    const scored = [];
    let alpha = -MATE * 2;
    for (const mv of order(st, legalMoves(st))) {
      const score = -this.negamax(applyMove(st, mv), depth - 1, -MATE * 2, -alpha, 1);
      if (this.aborted) break;
      scored.push([score, mv]);
      if (score > alpha) alpha = score;
    }
    scored.sort((a, b) => b[0] - a[0]);
    return scored;
  }

  searchBest(st, maxDepth, timeLimitMs, randomness = 0) {
    const deadline = Date.now() + timeLimitMs;
    this.deadline = deadline;
    let best = [];
    for (let depth = 1; depth <= maxDepth; depth++) {
      const scored = this.root(st, depth);
      if (scored.length) { best = scored; this.depthReached = depth; }
      if (this.aborted || Date.now() > deadline) break;
    }
    if (!best.length) {
      const moves = legalMoves(st);
      return moves.length ? moves[Math.floor(Math.random() * moves.length)] : null;
    }
    if (randomness > 0) {
      const top = best[0][0];
      const window = best.filter(([s]) => s >= top - randomness).map(([, m]) => m);
      if (window.length) return window[Math.floor(Math.random() * window.length)];
    }
    return best[0][1];
  }
}

export const LEVELS = {
  casual: { depth: 2, ms: 350, randomness: 70 },
  club: { depth: 3, ms: 800, randomness: 0 },
  master: { depth: 5, ms: 1800, randomness: 0 },
};

export function chooseMove(st, level = "club") {
  const cfg = LEVELS[level] || LEVELS.club;
  const started = Date.now();
  const searcher = new Searcher();
  const move = searcher.searchBest(st, cfg.depth, cfg.ms, cfg.randomness);
  return { move, stats: {
    level, depth: searcher.depthReached, nodes: searcher.nodes,
    aborted: searcher.aborted, ms: Date.now() - started,
  } };
}
