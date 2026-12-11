// End-to-end tests in a real headless Chromium, driving trusted mouse events.
//   node tests_web/e2e.mjs
import { launch, connect, evaluate, waitFor, click, screenshot, killTree } from "../tools/cdp.mjs";

let pass = 0, fail = 0;
const check = (name, cond, detail = "") => {
  if (cond) { pass++; console.log(`OK   ${name}`); }
  else { fail++; console.log(`FAIL ${name}${detail ? "  — " + detail : ""}`); }
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const BASE = process.env.CHESS_URL || "http://127.0.0.1:8787/";
const { proc, wsUrl } = await launch({ url: BASE, width: 1240, height: 860 });
let cdp;
try {
  cdp = await connect(wsUrl);
  const stats = () => evaluate(cdp, "window.__chess.stats()");
  const pixels = () => evaluate(cdp, "window.__chess.pixels()");
  const SQ = (name) => "abcdefgh".indexOf(name[0]) + (8 - Number(name[1])) * 8;
  const clickSq = async (name) => {
    const sq = SQ(name);
    const [x, y] = await evaluate(cdp, `window.__chess.squareCenter(${sq})`);
    await click(cdp, x, y);
  };
  const goto = async (query) => {
    await cdp.send("Page.navigate", { url: BASE + query });
    await waitFor(cdp, "Boolean(window.__chess && window.__chess.ready)", 15000, "ready " + query);
    await sleep(250);
  };

  // ---- 1. boot -----------------------------------------------------------
  await waitFor(cdp, "Boolean(window.__chess && window.__chess.ready)", 15000, "app ready");
  await sleep(300);
  let s = await stats();
  check("boots to the start position", s.turn === "w" && s.sans.length === 0);
  // the laid-out square must be big enough to tap: measure the on-screen
  // square size from the a1→h1 projection (stats().square is the selection now)
  const sqPx = await evaluate(cdp, `(() => {
    const [ax, ay] = window.__chess.squareCenter(56);   // a1
    const [bx, by] = window.__chess.squareCenter(63);   // h1
    return Math.hypot(bx - ax, by - ay) / 7;
  })()`);
  check("board laid out", sqPx >= 44, `square=${sqPx.toFixed(1)}px`);
  check("canvas actually painted", (await pixels()) > 1000, `pixels=${await pixels()}`);
  check("status reads white to move", s.status === "White to move", s.status);

  // ---- 2. select + move + engine reply ------------------------------------
  await clickSq("e2");
  s = await stats();
  check("clicking e2 selects the pawn", s.selected === 52, String(s.selected));
  check("pawn offers two moves", s.legal === 2, String(s.legal));

  await clickSq("e4");
  s = await stats();
  check("e2-e4 recorded as SAN", s.sans[0] === "e4", JSON.stringify(s.sans));
  check("turn passed to black", s.turn === "b" || s.thinking);

  await waitFor(cdp, "window.__chess.stats().sans.length >= 2 && !window.__chess.stats().thinking",
    20000, "engine reply");
  s = await stats();
  check("engine replied with a legal move", s.sans.length === 2, JSON.stringify(s.sans));
  check("turn returns to the human", s.turn === "w", s.turn);
  check("move list holds both moves", s.sans.length === 2);

  // ---- 3. undo -----------------------------------------------------------
  const [ux, uy] = await evaluate(cdp, "window.__chess.buttonCenter('undo')");
  await click(cdp, ux, uy);
  await sleep(300);
  s = await stats();
  check("undo rewinds to the human's turn", s.sans.length === 0 && s.turn === "w",
    JSON.stringify(s.sans));
  check("undo restores the start position",
    s.fen.startsWith("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w"), s.fen);

  // ---- 4. flip + hit testing --------------------------------------------
  const [fx, fy] = await evaluate(cdp, "window.__chess.buttonCenter('flip')");
  await click(cdp, fx, fy);
  await sleep(200);
  s = await stats();
  check("flip changes orientation", s.orientation === "b", s.orientation);
  await clickSq("e2");
  s = await stats();
  check("hit testing survives the flip", s.selected === 52, String(s.selected));
  await clickSq("e2");   // deselect
  await sleep(150);

  // ---- 5. promotion ------------------------------------------------------
  await goto("?fen=8/4P3/8/8/8/8/8/K6k%20w%20-%20-%200%201&difficulty=human");
  await clickSq("e7");
  await clickSq("e8");
  await sleep(250);
  s = await stats();
  check("promotion dialog opens", s.promotion === true);
  const promo = await evaluate(cdp, "window.__chess.promoCenter('Q')");
  check("promotion offers clickable pieces", Array.isArray(promo), JSON.stringify(promo));
  if (promo) {
    await click(cdp, promo[0], promo[1]);
    await sleep(300);
    s = await stats();
    check("promotes to a queen", s.sans[0] === "e8=Q", JSON.stringify(s.sans));
    check("promotion dialog closes", s.promotion === false);
    check("board shows a queen on e8",
      await evaluate(cdp, "window.__chess.game.state.squares[4] === 'Q'"));
  }

  // ---- 6. check state ----------------------------------------------------
  // Black rook on e8 checks the white king on e1; the g1 knight cannot help.
  await goto("?fen=4r1k1/8/8/8/8/8/8/1N2K3%20w%20-%20-%200%201&difficulty=human");
  s = await stats();
  check("detects being in check", s.inCheck === true, s.status);
  check("headline names the side in check", s.status === "White is in check", s.status);
  await clickSq("b1");   // a3/c3/d2 block nothing — the knight cannot answer the check
  s = await stats();
  check("explains why a piece cannot move", /in check/i.test(s.hint), s.hint);
  check("a stuck piece offers no moves", s.legal === 0, String(s.legal));

  // ---- 6b. checkmate -----------------------------------------------------
  await goto("?fen=r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR%20b%20KQkq%20-%200%204");
  s = await stats();
  check("detects checkmate", s.result === "checkmate", String(s.result));
  check("checkmate headline names the winner", /Checkmate — White wins/.test(s.status), s.status);
  const headline = await evaluate(cdp, "window.__chess.game.view.resultHeadline");
  check("checkmate card shows a result", headline === "Checkmate", String(headline));
  const before = s.fen;
  await clickSq("e8");   // clicking a piece after the game is ignored
  s = await stats();
  check("board is inert after the game ends", s.selected === null && s.fen === before,
    JSON.stringify({ sel: s.selected, fen: s.fen }));

  // ---- 6c. stalemate -----------------------------------------------------
  await goto("?fen=7k/5Q2/6K1/8/8/8/8/8%20b%20-%20-%200%201");
  s = await stats();
  check("detects stalemate", s.result === "stalemate", String(s.result));
  check("stalemate headline", /Draw — stalemate/.test(s.status), s.status);

  // ---- 7. HiDPI + small viewport ----------------------------------------
  await goto("");
  await cdp.send("Emulation.setDeviceMetricsOverride",
    { width: 900, height: 700, deviceScaleFactor: 2, mobile: false });
  await sleep(600);
  s = await stats();
  check("relays out on a small HiDPI window", s.square >= 44 && s.square < 96, `square=${s.square}`);
  check("still painted after resize", (await pixels()) > 1000);
  await screenshot(cdp, "/tmp/web_hidpi.png");
  await cdp.send("Emulation.clearDeviceMetricsOverride");

  // ---- 8. phones ---------------------------------------------------------
  // Real mobile emulation: viewport, DPR 3 and touch. A phone must never clip
  // the board or push controls off-screen, and taps must play moves.
  const emulate = async (w, h, dsf, query = "") => {
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: w, height: h, deviceScaleFactor: dsf, mobile: true,
      screenWidth: w, screenHeight: h });
    await cdp.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
    await cdp.send("Page.navigate", { url: BASE + query });
    await waitFor(cdp, "Boolean(window.__chess && window.__chess.ready)", 15000,
      `mobile ready ${w}x${h}`);
    await sleep(450);
  };
  const inside = (r, w, h) =>
    r && r[0] >= -0.5 && r[1] >= -0.5 && r[0] + r[2] <= w + 0.5 && r[1] + r[3] <= h + 0.5;
  const tapSq = async (name) => {
    const [x, y] = await evaluate(cdp, `window.__chess.squareCenter(${SQ(name)})`);
    await cdp.send("Input.dispatchTouchEvent",
      { type: "touchStart", touchPoints: [{ x, y, id: 1 }] });
    await sleep(40);
    await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
    await sleep(140);
  };

  // portrait phone
  await emulate(390, 844, 3);
  s = await stats();
  check("phone portrait uses the compact layout", s.mode === "portrait", s.mode);
  check("board fits a 390x844 viewport", inside(s.board, 390, 844), JSON.stringify(s.board));
  check("controls stay on screen", Object.values(s.buttons).every((b) => inside(b, 390, 844)));
  check("tap targets are at least 44px tall",
    Object.values(s.buttons).every((b) => b[3] >= 44),
    JSON.stringify(Object.values(s.buttons).map((b) => b[3])));
  check("canvas covers the viewport exactly", s.viewport[0] === 390 && s.viewport[1] === 844,
    JSON.stringify(s.viewport));

  await tapSq("e2");
  s = await stats();
  check("tapping a piece selects it", s.selected === 52 && s.legal === 2,
    JSON.stringify({ sel: s.selected, legal: s.legal }));
  await tapSq("e4");
  s = await stats();
  check("tapping a square plays the move", s.sans[0] === "e4", JSON.stringify(s.sans));
  await waitFor(cdp, "window.__chess.stats().sans.length >= 2 && !window.__chess.stats().thinking",
    20000, "engine reply on phone");
  s = await stats();
  check("engine replies on a phone", s.sans.length === 2, JSON.stringify(s.sans));
  await screenshot(cdp, "/tmp/web_mobile_portrait.png");

  // landscape phone
  await emulate(844, 390, 3);
  s = await stats();
  check("phone landscape uses the landscape layout", s.mode === "landscape", s.mode);
  check("board fits an 844x390 viewport", inside(s.board, 844, 390), JSON.stringify(s.board));
  check("side panel stays on screen",
    Object.values(s.buttons).every((b) => inside(b, 844, 390)));
  await screenshot(cdp, "/tmp/web_mobile_landscape.png");

  // small phone
  await emulate(360, 640, 3);
  s = await stats();
  check("small phone still fits (360x640)",
    inside(s.board, 360, 640) && Object.values(s.buttons).every((b) => inside(b, 360, 640)),
    JSON.stringify(s.board));

  // back to desktop metrics for the console check
  await cdp.send("Emulation.clearDeviceMetricsOverride");
  await cdp.send("Emulation.setTouchEmulationEnabled", { enabled: false });

  // ---- 8b. compact header keeps clear of the toggles ---------------------
  // The sound/music/haptics toggles own the top-right corner of the compact
  // header. The strength chip ("CLUB") used to be painted underneath them —
  // the speaker icon sat on top of the word, and the eval bar ran under both.
  const overlaps = (a, b) => Boolean(a && b) && a[0] < b[0] + b[2] &&
    b[0] < a[0] + a[2] && a[1] < b[1] + b[3] && b[1] < a[1] + a[3];
  const clearOfToggles = (st) => {
    const toggles = [st.soundChip, st.musicChip, st.hapticsChip].filter(Boolean);
    return Boolean(st.chipBox) && !toggles.some((t) => overlaps(st.chipBox, t)) &&
      !toggles.some((t) => overlaps(st.evalBox, t));
  };
  for (const [vw, vh] of [[390, 844], [844, 390], [360, 640]]) {
    await emulate(vw, vh, 3);
    s = await stats();
    check(`${vw}x${vh} strength chip clears the toggles`, clearOfToggles(s),
      JSON.stringify({ chip: s.chipBox, toggles: [s.soundChip, s.musicChip, s.hapticsChip] }));
    check(`${vw}x${vh} header boxes stay on screen`,
      inside(s.chipBox, vw, vh) && inside(s.evalBox, vw, vh),
      JSON.stringify({ chip: s.chipBox, eval: s.evalBox }));
  }

  // ---- 8c. a loaded position with the engine on move starts the search ----
  const BLACK_TO_MOVE = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1";
  // Two-player mode first: nothing may move, so the caption can be read.
  await emulate(390, 844, 3,
    "?fen=" + encodeURIComponent(BLACK_TO_MOVE) + "&difficulty=human");
  s = await stats();
  check("loaded FEN reports black to move", s.turn === "b", s.turn);
  check("empty move list names the side that is to move",
    s.emptyMovesText === "No moves yet — black to start.", s.emptyMovesText);
  await sleep(700);
  s = await stats();
  check("two-player load never starts the engine",
    s.sans.length === 0 && s.turn === "b", JSON.stringify({ sans: s.sans, turn: s.turn }));

  // Engine mode: the search has to start by itself, or the board is dead.
  await emulate(390, 844, 3, "?fen=" + encodeURIComponent(BLACK_TO_MOVE));
  let replied = false;
  for (let i = 0; i < 60 && !replied; i++) {
    s = await stats();
    replied = s.sans.length >= 1 && !s.thinking;
    if (!replied) await sleep(250);
  }
  check("loaded FEN wakes the engine", replied && s.turn === "w",
    JSON.stringify({ sans: s.sans, turn: s.turn }));

  const MATE_FEN = "7k/6Q1/6K1/8/8/8/8/8 b - - 0 1";
  await emulate(1240, 860, 1, "?fen=" + encodeURIComponent(MATE_FEN));
  s = await stats();
  check("a finished position does not advertise a side to start",
    s.emptyMovesText === "No moves were played.", s.emptyMovesText);
  await cdp.send("Emulation.clearDeviceMetricsOverride");
  await cdp.send("Emulation.setTouchEmulationEnabled", { enabled: false });

  // ---- 9. sound + touch feedback -----------------------------------------
  // Record vibration calls before the page boots, then prove a tap both buzzes
  // (where the Vibration API exists) and, always, flashes the square.
  await cdp.send("Page.addScriptToEvaluateOnNewDocument", {
    source: `window.__vibes = [];
             if (navigator.vibrate) {
               const orig = navigator.vibrate.bind(navigator);
               navigator.vibrate = (p) => { window.__vibes.push(p); return orig(p); };
             }`,
  });
  await emulate(390, 844, 3);
  s = await stats();
  check("sound, music and vibration toggles are on screen",
    inside(s.soundChip, 390, 844) && inside(s.musicChip, 390, 844) &&
    inside(s.hapticsChip, 390, 844));
  check("toggles are properly sized",
    s.soundChip[2] >= 20 && s.musicChip[2] >= 20 && s.hapticsChip[2] >= 20);

  const cuesBefore = s.cues.length;
  const flashesBefore = s.flashes;
  await tapSq("d2");
  s = await stats();
  check("picking up a piece plays a cue", s.cues.length > cuesBefore &&
    s.cues[s.cues.length - 1] === "select", JSON.stringify(s.cues));
  check("the tap flashes the square", s.flashes === flashesBefore + 1,
    `${s.flashes - flashesBefore} flashes`);

  await tapSq("d4");
  await sleep(150);
  s = await stats();
  check("a move plays a cue", s.cues.includes("move"), JSON.stringify(s.cues));
  const vibes = await evaluate(cdp, "window.__vibes");
  check("a tap vibrates where the API exists",
    Array.isArray(vibes) && vibes.length > 0, JSON.stringify(vibes));

  // muting must silence everything without breaking play
  const chip = s.soundChip;
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchStart", touchPoints: [{ x: chip[0] + chip[2] / 2, y: chip[1] + chip[3] / 2, id: 1 }] });
  await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  await sleep(200);
  s = await stats();
  check("the sound toggle switches off", s.soundOn === false);
  const mutedFrom = s.cues.length;
  await tapSq("b1");
  await tapSq("c3");
  await sleep(300);
  s = await stats();
  check("muting stops new cues", s.cues.length === mutedFrom,
    `${s.cues.length - mutedFrom} cues while muted`);
  check("muted play still works", s.sans.length >= 3, JSON.stringify(s.sans));

  // ---- 9b. the soundtrack toggle ------------------------------------------
  // Music is independent of the sound-effects mute: turning the cues off must
  // not silence the soundtrack, and the music chip must own its own state.
  const tapChip = async (rect) => {
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchStart",
      touchPoints: [{ x: rect[0] + rect[2] / 2, y: rect[1] + rect[3] / 2, id: 1 }] });
    await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
    await sleep(150);
  };
  check("muting the cues leaves the soundtrack alone",
    s.musicOn === true, JSON.stringify({ soundOn: s.soundOn, musicOn: s.musicOn }));
  await tapChip(s.musicChip);
  s = await stats();
  check("the music toggle switches off", s.musicOn === false);
  check("switching off stops the soundtrack", s.musicPlaying === false);
  await tapChip(s.musicChip);
  s = await stats();
  check("the music toggle switches back on", s.musicOn === true);

  // ---- 10. switching to two players mid-search --------------------------- #
  // A search that started on the engine's turn used to land anyway, moving a
  // piece for the side the user had just taken over. CPU throttling keeps the
  // master search in flight long enough to click the 2P segment.
  await cdp.send("Emulation.setTouchEmulationEnabled", { enabled: false });
  await cdp.send("Emulation.setDeviceMetricsOverride",
    { width: 1240, height: 860, deviceScaleFactor: 1, mobile: false });
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 10 });
  await goto("/?difficulty=master");
  await clickSq("e2");
  await clickSq("e4");
  await waitFor(cdp, "window.__chess.stats().thinking === true", 10000, "master search started");
  const logFrom = cdp.logs.length;
  const [tpx, tpy] = await evaluate(cdp, "window.__chess.diffCenter(3)");
  await click(cdp, tpx, tpy);
  s = await stats();
  check("2P stops the search", s.thinking === false && s.turn === "b",
    `thinking=${s.thinking} turn=${s.turn}`);
  for (let i = 0; i < 150 && !cdp.logs.slice(logFrom).some((l) => /discarded/.test(l.text)); i++) {
    await sleep(100);
  }
  await sleep(250);
  s = await stats();
  check("no engine move lands after switching to two players", s.sans.length === 1,
    JSON.stringify(s.sans));
  check("two-player mode is active",
    (await evaluate(cdp, "window.__chess.game.view.mode")) === "human");
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 1 });

  // ---- 11. console hygiene ----------------------------------------------- #
  const errors = cdp.logs.filter((l) => l.type === "error" || l.type === "exception");
  check("no console errors during the run", errors.length === 0,
    errors.map((e) => e.text).join(" | ").slice(0, 300));

  console.log(`\n${pass} passed, ${fail} failed`);
  process.exitCode = fail ? 1 : 0;
} finally {
  try { cdp && cdp.close(); } catch (e) {}
  killTree(proc);
}
