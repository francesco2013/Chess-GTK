// Engine behaviour tests for the web build (same assertions as tests/test_ai.py).
import { chooseMove, evaluate } from "../web/js/ai.js";
import { fromFen, legalMoves, san, applyMove, START_FEN } from "../web/js/chess.js";

let fails = 0;
const check = (name, cond, detail = "") => {
  console.log(`${cond ? "OK  " : "FAIL"} ${name}${detail ? "  " + detail : ""}`);
  if (!cond) fails++;
};

let st = fromFen("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1");
let { move } = chooseMove(st, "club");
check("mate in 1 found", move && san(st, move) === "Re8#", move ? san(st, move) : "none");

st = fromFen("rnb1kbnr/pppp1ppp/8/8/4q3/3P4/PPP1PPPP/RNBQKBNR w KQkq - 0 1");
({ move } = chooseMove(st, "club"));
check("captures free queen", move && move.captured && move.captured.toLowerCase() === "q",
  move ? move.captured : "none");

st = fromFen("8/4P3/8/8/8/8/8/K6k w - - 0 1");
({ move } = chooseMove(st, "club"));
check("promotes the pawn", move && move.promo === "Q", move ? move.promo : "none");

// self-play: always a legal move, never starved, within budget
st = fromFen(START_FEN);
let plies = 0, worst = 0, illegal = 0, starved = 0;
while (plies < 10) {
  const legal = legalMoves(st);
  const t0 = Date.now();
  const r = chooseMove(st, "casual");
  worst = Math.max(worst, Date.now() - t0);
  if (!r.move) { if (legal.length) starved++; break; }
  if (!legal.some((m) => m.frm === r.move.frm && m.to === r.move.to && m.promo === r.move.promo)) illegal++;
  st = applyMove(st, r.move);
  plies++;
}
check("self-play produced 6+ plies", plies >= 6, `${plies} plies`);
check("never an illegal move", illegal === 0);
check("never starved a live position", starved === 0);
check("move latency under budget", worst < 3000, `${worst}ms`);

const up = fromFen("rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
const down = fromFen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNB1KBNR w KQkq - 0 1");
check("material eval direction", evaluate(up) > evaluate(down), `${evaluate(up)} > ${evaluate(down)}`);

console.log("\nFAILURES:", fails);
process.exit(fails ? 1 : 0);
