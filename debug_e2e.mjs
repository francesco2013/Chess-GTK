// one-off debug: why does the e4 click not register?
import { launch, connect, evaluate, click } from "./tools/cdp.mjs";

const BASE = process.env.CHESS_URL || "http://127.0.0.1:8787/";
const { proc, wsUrl } = await launch({ url: BASE, width: 1240, height: 860 });
const cdp = await connect(wsUrl);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const stats = () => evaluate(cdp, "window.__chess.stats()");
const SQ = (n) => "abcdefgh".indexOf(n[0]) + (8 - Number(n[1])) * 8;
const clickSq = async (n) => {
  const [x, y] = await evaluate(cdp, `window.__chess.squareCenter(${SQ(n)})`);
  console.log(`click ${n} at ${x.toFixed(1)},${y.toFixed(1)}`);
  await click(cdp, x, y);
  await sleep(120);
};

let ready = false;
for (let i = 0; i < 150; i++) {
  try { if (await evaluate(cdp, "Boolean(window.__chess && window.__chess.ready)")) { ready = true; break; } } catch {}
  await sleep(100);
}
if (!ready) {
  console.log("NOT READY. url:", await evaluate(cdp, "location.href").catch(() => "?"));
  console.log("__chess:", await evaluate(cdp, "typeof window.__chess").catch(() => "?"));
  console.log("--- logs ---");
  for (const l of cdp.logs) console.log(`[${l.type}] ${l.text}`);
  proc.kill("SIGKILL");
  process.exit(1);
}
await sleep(300);
console.log("boot:", JSON.stringify(await stats()).slice(0, 160));

// what does the scene think is under those points?
const probe = await evaluate(cdp, `(() => {
  const s = window.__chess.scene;
  const out = {};
  for (const n of ["e2", "e4", "d4"]) {
    const idx = "abcdefgh".indexOf(n[0]) + (8 - Number(n[1])) * 8;
    const [x, y] = s.projectSquare(idx);
    out[n] = { x: Math.round(x), y: Math.round(y) };
  }
  return out;
})()`);
console.log("projections:", JSON.stringify(probe));

await clickSq("e2");
console.log("after e2:", JSON.stringify({ sel: (await stats()).selected, legal: (await stats()).legal }));
await clickSq("e4");
const s2 = await stats();
console.log("after e4:", JSON.stringify({ sans: s2.sans, turn: s2.turn, sel: s2.selected }));
console.log("--- console/exception log ---");
for (const l of cdp.logs) console.log(`[${l.type}] ${l.text}`);
proc.kill("SIGKILL");
process.exit(0);
