// probe: is the camera moving? do projections round-trip through squareUnderClient?
import { launch, connect, evaluate } from "./tools/cdp.mjs";

const BASE = process.env.CHESS_URL || "http://127.0.0.1:8787/";
const { proc, wsUrl } = await launch({ url: BASE, width: 1240, height: 860 });
const cdp = await connect(wsUrl);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
for (let i = 0; i < 150; i++) {
  try { if (await evaluate(cdp, "Boolean(window.__chess && window.__chess.ready)")) break; } catch {}
  await sleep(100);
}
await sleep(300);

const probe = async (label) => {
  const r = await evaluate(cdp, `(() => {
    const s = window.__chess.scene;
    const out = { cam: s.camera.position.toArray().map(v => +v.toFixed(3)) };
    for (const [n, sq] of [["e1",60],["e2",52],["e4",36]]) {
      const [x, y] = s.projectSquare(sq);
      out[n] = { px: [Math.round(x), Math.round(y)], hit: s.squareUnderClient(x, y) };
    }
    return out;
  })()`);
  console.log(label, JSON.stringify(r));
};

await probe("t=0.3s:");
await sleep(1000);
await probe("t=1.3s:");
await sleep(2000);
await probe("t=3.3s:");
proc.kill("SIGKILL");
process.exit(0);
