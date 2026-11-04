// Screenshot the web build through CDP (headless --screenshot drops canvas).
//   node tools/web_shot.mjs --url "http://127.0.0.1:8787/" --out /tmp/shot.png
import { launch, connect, evaluate, waitFor, screenshot } from "./cdp.mjs";

const argv = process.argv.slice(2);
const arg = (name, fallback) => {
  const i = argv.indexOf("--" + name);
  return i === -1 ? fallback : argv[i + 1];
};

const url = arg("url", "http://127.0.0.1:8787/");
const out = arg("out", "/tmp/web-shot.png");
const width = Number(arg("width", 1240));
const height = Number(arg("height", 860));
const dpr = Number(arg("dpr", 1));
const script = arg("eval", null);

const { proc, wsUrl } = await launch({ url, width, height, dpr });
try {
  const cdp = await connect(wsUrl);
  await waitFor(cdp, "Boolean(window.__chess && window.__chess.ready)", 15000, "app ready");
  if (script) console.log("eval →", JSON.stringify(await evaluate(cdp, script)));
  await new Promise((r) => setTimeout(r, 350));
  await screenshot(cdp, out);
  const errors = cdp.logs.filter((l) => l.type === "error" || l.type === "exception");
  console.log("saved", out, "| console:", cdp.logs.length, "entries,", errors.length, "errors");
  for (const l of cdp.logs) if (l.type !== "log" || l.text.startsWith("[probe]"))
    console.log(`  [${l.type}] ${l.text}`);
  cdp.close();
  process.exitCode = errors.length ? 1 : 0;
} finally {
  proc.kill("SIGKILL");
}
