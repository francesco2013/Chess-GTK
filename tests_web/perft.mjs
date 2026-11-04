// Perft parity for the JavaScript rules engine — same reference numbers as
// tests/test_perft.py, so both engines are held to one standard.
import { fromFen, perft, legalMoves, san, sqIndex } from "../web/js/chess.js";

const CASES = [
  ["startpos", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    { 1: 20, 2: 400, 3: 8902, 4: 197281 }],
  ["kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    { 1: 48, 2: 2039, 3: 97862 }],
  ["pos3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    { 1: 14, 2: 191, 3: 2812, 4: 43238 }],
  ["pos4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    { 1: 6, 2: 264, 3: 9467 }],
  ["pos5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    { 1: 44, 2: 1486, 3: 62379 }],
  ["pos6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
    { 1: 46, 2: 2079 }],
];

const maxDepth = Number(process.argv[2] || 4);
let fails = 0;
for (const [name, fen, expected] of CASES) {
  const st = fromFen(fen);
  for (const depth of Object.keys(expected).map(Number).sort((a, b) => a - b)) {
    if (depth > maxDepth) continue;
    const t0 = Date.now();
    const got = perft(st, depth);
    const want = expected[depth];
    const ok = got === want;
    if (!ok) fails++;
    console.log(`${ok ? "OK  " : "FAIL"} ${name.padEnd(9)} perft(${depth}) = ${String(got).padStart(7)}` +
      (ok ? "" : `  want ${want}`) + `  ${Date.now() - t0}ms`);
  }
}

// SAN spot checks (castling, disambiguation, promotion, mate)
const chess = await import("../web/js/chess.js");
const kp = fromFen("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1");
const castle = legalMoves(kp).filter((m) => m.castle).map((m) => san(kp, m)).sort();
console.log("castling SAN:", castle.join(", "));
if (castle.join(",") !== "O-O,O-O-O") { console.log("FAIL castling san"); fails++; }

const start = fromFen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
const e4 = legalMoves(start).find((m) => san(start, m) === "e4");
console.log("SAN e4 found:", Boolean(e4));
if (!e4) fails++;

const mate = fromFen("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1");
const mateMove = legalMoves(mate).find((m) => san(mate, m) === "Re8#");
console.log("SAN Re8# found:", Boolean(mateMove));
if (!mateMove) fails++;

const promo = fromFen("8/4P3/8/8/8/8/8/K6k w - - 0 1");
const promoMove = legalMoves(promo).find((m) => san(promo, m) === "e8=Q");
console.log("SAN e8=Q found:", Boolean(promoMove));
if (!promoMove) fails++;

console.log("\nFAILURES:", fails);
process.exit(fails ? 1 : 0);
