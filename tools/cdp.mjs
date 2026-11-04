// Minimal Chrome DevTools Protocol driver — no npm, no puppeteer.
// Node's built-in WebSocket talks to a headless Chromium we launch ourselves.
import { spawn } from "node:child_process";
import { writeFileSync, mkdirSync } from "node:fs";
import { dirname } from "node:path";

export async function launch({ url, port = 9222, width = 1240, height = 860,
                               dpr = 1, extraArgs = [] }) {
  const args = [
    "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
    "--hide-scrollbars", "--mute-audio", "--no-first-run", "--no-default-browser-check",
    `--remote-debugging-port=${port}`, `--window-size=${width},${height}`,
    `--force-device-scale-factor=${dpr}`, ...extraArgs, url,
  ];
  const proc = spawn(process.env.CHROMIUM || "chromium", args,
    { stdio: ["ignore", "ignore", "pipe"] });
  proc.stderr.on("data", () => {});
  // wait for the debug endpoint
  for (let i = 0; i < 100; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${port}/json/list`);
      const targets = await r.json();
      const page = targets.find((t) => t.type === "page" && t.webSocketDebuggerUrl);
      if (page) return { proc, wsUrl: page.webSocketDebuggerUrl };
    } catch (e) { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 100));
  }
  proc.kill("SIGKILL");
  throw new Error("chromium did not expose a debug target");
}

export async function connect(wsUrl) {
  const ws = new WebSocket(wsUrl);
  const pending = new Map();
  let nextId = 1;
  const logs = [];
  await new Promise((resolve, reject) => {
    ws.addEventListener("open", resolve, { once: true });
    ws.addEventListener("error", reject, { once: true });
  });
  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) reject(new Error(JSON.stringify(msg.error)));
      else resolve(msg.result);
      return;
    }
    if (msg.method === "Runtime.consoleAPICalled") {
      logs.push({
        type: msg.params.type,
        text: msg.params.args.map((a) => a.value ?? a.description ?? a.type).join(" "),
      });
    }
    if (msg.method === "Runtime.exceptionThrown") {
      logs.push({ type: "exception",
        text: msg.params.exceptionDetails.exception?.description ||
              msg.params.exceptionDetails.text });
    }
  });
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
  await send("Runtime.enable");
  await send("Page.enable");
  return { ws, send, logs, close: () => ws.close() };
}

export async function evaluate(cdp, expression, awaitPromise = true) {
  const res = await cdp.send("Runtime.evaluate", {
    expression, awaitPromise, returnByValue: true, userGesture: true,
  });
  if (res.exceptionDetails) {
    throw new Error(res.exceptionDetails.exception?.description ||
      res.exceptionDetails.text);
  }
  return res.result.value;
}

export async function waitFor(cdp, expression, timeoutMs = 15000, label = expression) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try { if (await evaluate(cdp, expression)) return true; } catch (e) { /* retry */ }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error(`timeout waiting for ${label}`);
}

export async function screenshot(cdp, path) {
  const dataUrl = await evaluate(cdp,
    "document.getElementById('board').toDataURL('image/png')");
  const base64 = dataUrl.split(",")[1];
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, Buffer.from(base64, "base64"));
  return path.length;
}

/** Real trusted-pointer click at viewport coordinates. */
export async function click(cdp, x, y) {
  const base = { x, y, button: "left", clickCount: 1, pointerType: "mouse" };
  await cdp.send("Input.dispatchMouseEvent", { type: "mouseMoved", ...base });
  await cdp.send("Input.dispatchMouseEvent", { type: "mousePressed", ...base });
  await cdp.send("Input.dispatchMouseEvent", { type: "mouseReleased", ...base });
}
