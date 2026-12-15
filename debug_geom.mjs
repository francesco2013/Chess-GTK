// geometry probe: does the board fit the viewport at default zoom?
import { launch, connect, evaluate, screenshot } from "./tools/cdp.mjs";

const BASE = process.env.CHESS_URL || "http://127.0.0.1:8787/";
const { proc, wsUrl } = await launch({ url: BASE, width: 1240, height: 860 });
const cdp = await connect(wsUrl);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
for (let i = 0; i < 150; i++) {
  try { if (await evaluate(cdp, "Boolean(window.__chess && window.__chess.ready)")) break; } catch {}
  await sleep(100);
}
await sleep(1200); // let intro tweens settle

const probe = async (label) => {
  const r = await evaluate(cdp, `(() => {
    const s = window.__chess.scene;
    const out = {
      canvas: [s.canvas.clientWidth, s.canvas.clientHeight],
      fov: s.camera.fov, aspect: +s.camera.aspect.toFixed(3),
      cam: s.camera.position.toArray().map(v => +v.toFixed(2)),
      rig: { theta: +s.rig.theta.toFixed(3), phi: +s.rig.phi.toFixed(3), radius: +s.rig.radius.toFixed(2) },
    };
    // project board corners (ground + piece-top height) with the live camera
    const pts = [];
    for (const sx of [-4.6, 4.6]) for (const sz of [-4.6, 4.6]) {
      pts.push(["corner", sx, 0, sz]);
      pts.push(["top", sx, 0.9, sz]);
    }
    out.ndc = pts.map(([k, x, y, z]) => {
      const v = s.camera.position.clone().set(x, y, z);
      const p = v.project(s.camera);
      return k + (x < 0 ? "L" : "R") + (z < 0 ? "F" : "N") + ":" + p.x.toFixed(2) + "," + p.y.toFixed(2);
    });
    // square size a1->h1 via projectSquare (piece-aware)
    const a = s.projectSquare(56), h = s.projectSquare(63);
    out.sqPx = Math.round(Math.hypot(h[0] - a[0], h[1] - a[1]) / 7);
    return out;
  })()`);
  console.log(label, JSON.stringify(r, null, 1));
};

await probe("1240x860:");
await screenshot(cdp, "/tmp/geom_desktop.png");

// phone portrait
await cdp.send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 3, mobile: true });
await sleep(600);
await probe("390x844:");
await screenshot(cdp, "/tmp/geom_portrait.png");

// phone landscape
await cdp.send("Emulation.setDeviceMetricsOverride", { width: 844, height: 390, deviceScaleFactor: 3, mobile: true });
await sleep(600);
await probe("844x390:");
await screenshot(cdp, "/tmp/geom_landscape.png");

proc.kill("SIGKILL");
process.exit(0);
