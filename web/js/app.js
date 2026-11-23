// Browser app: game controller + input + animation — port of controller.py/app.py.
import {
  BLACK, START_FEN, WHITE, applyMove, fromFen, inCheck, kingSquare, legalMoves,
  outcome, san, sqIndex, sqName, toFen,
} from "./chess.js";
import { chooseMove, evaluate, LEVELS } from "./ai.js";
import { Sound, Haptics } from "./audio.js";
import { DIFF_LABELS, layout, noMovesNote, paintApp, squareAt, squareRect } from "./scene.js";

const COLOR_NAME = { w: "White", b: "Black" };
const SET_SIZE = { P: 8, N: 2, B: 2, R: 2, Q: 1 };
const ANIM_MS = 190;
const PULSE_PERIOD = 2.4;

function newView(state) {
  return {
    state, orientation: "w", selected: null, legal: [], lastMove: null, checkSq: null,
    hoverSq: null, movesSan: [], status: "White to move", subtitle: "", mode: "ai",
    difficulty: "club", thinking: false, hoverButton: null, pressedButton: null,
    anim: null, capturedWhite: [], capturedBlack: [], result: null, promotion: null,
    evalCp: 0, checkPulse: 1, inCheck: false, checkReplies: 0, checkAllKing: false,
    hint: "", resultHeadline: "", resultDetail: "", _sprites: new Map(),
  };
}

class Game {
  constructor(difficulty = "club", mode = "ai", human = WHITE) {
    this.difficulty = difficulty;
    this.mode = mode;
    this.human = human;
    this.newGame();
  }

  newGame() {
    this.state = fromFen(START_FEN);
    this.view = newView(this.state);
    this.view.difficulty = this.difficulty;
    this.view.mode = this.mode;
    this.history = [];
    this.sans = [];
    this.captured = { w: [], b: [] };
    this.result = null;
    this.pendingAnim = null;
    this.sync();
  }

  loadFen(fen) {
    this.state = fromFen(fen);
    this.history = [];
    this.sans = [];
    // Capture history is unknowable from a position alone: deriving it would
    // invent pieces a composed position never had. The material chip still
    // reports the imbalance.
    this.captured = { w: [], b: [] };
    this.pendingAnim = null;
    Object.assign(this.view, newView(this.state), {
      difficulty: this.difficulty, mode: this.mode,
      capturedWhite: this.captured.w, capturedBlack: this.captured.b,
    });
    this.sync();
  }

  capturesFrom(st) {
    const out = { w: [], b: [] };
    for (const color of ["w", "b"]) {
      const mine = { P: 0, N: 0, B: 0, R: 0, Q: 0 };
      for (const p of st.squares) {
        if (p && (p === p.toUpperCase()) === (color === "w")) {
          const k = p.toUpperCase();
          if (k in mine) mine[k]++;
        }
      }
      const taker = color === "w" ? "b" : "w";
      for (const [kind, total] of Object.entries(SET_SIZE)) {
        const letter = color === "w" ? kind : kind.toLowerCase();
        for (let i = 0; i < Math.max(0, total - mine[kind]); i++) out[taker].push(letter);
      }
    }
    return out;
  }

  sync() {
    const v = this.view;
    v.state = this.state;
    v.movesSan = this.sans;
    v.capturedWhite = this.captured.w;
    v.capturedBlack = this.captured.b;
    v.difficulty = this.difficulty;
    v.mode = this.mode;
    const k = kingSquare(this.state, this.state.turn);
    v.checkSq = inCheck(this.state) ? k : null;
    const [out, reason] = outcome(this.state);
    this.result = out !== "ongoing" ? [out, reason] : null;
    if (this.result) {
      if (out === WHITE || out === BLACK) {
        v.status = `Checkmate — ${COLOR_NAME[out]} wins`;
        v.resultHeadline = "Checkmate";
        v.resultDetail = `${COLOR_NAME[out]} wins · ${this.sans.length} moves`;
      } else {
        v.status = `Draw — ${reason}`;
        v.resultHeadline = "Draw";
        v.resultDetail = `${reason} · ${this.sans.length} moves`;
      }
      v.subtitle = `${this.sans.length} moves`;
      v.result = reason;
      v.selected = null;
      v.legal = [];
      v.inCheck = false;
      v.checkReplies = 0;
      v.hint = "";
    } else {
      v.result = null;
      v.resultHeadline = "";
      v.resultDetail = "";
      v.inCheck = v.checkSq !== null;
      v.checkReplies = 0;
      v.checkAllKing = false;
      if (v.inCheck) {
        const replies = legalMoves(this.state);
        const king = kingSquare(this.state, this.state.turn);
        v.checkReplies = replies.length;
        v.checkAllKing = replies.every((m) => m.frm === king);
        v.status = `${COLOR_NAME[this.state.turn]} is in check`;
      } else {
        v.status = `${COLOR_NAME[this.state.turn]} to move`;
      }
      v.subtitle = `Move ${this.state.fullmove}${v.inCheck ? " · check" : ""}`;
    }
    v.evalCp = evaluate(this.state);
    if (v.selected != null) {
      const p = this.state.squares[v.selected];
      if (!p || (p === p.toUpperCase()) !== (this.state.turn === "w")) {
        v.selected = null;
        v.legal = [];
      }
    }
  }

  legalFrom(sq) { return legalMoves(this.state).filter((m) => m.frm === sq); }

  own(sq) {
    const p = this.state.squares[sq];
    return p && (p === p.toUpperCase()) === (this.state.turn === "w");
  }

  select(sq) {
    const v = this.view;
    v.selected = sq;
    v.legal = this.legalFrom(sq);
    const piece = this.state.squares[sq] || "?";
    const name = { P: "pawn", N: "knight", B: "bishop", R: "rook", Q: "queen", K: "king" }[
      piece.toUpperCase()] || "piece";
    if (v.legal.length) v.hint = "";
    else if (v.checkSq !== null) v.hint = `The ${name} can't help — you're in check.`;
    else v.hint = `The ${name} has no legal moves.`;
  }

  clickSquare(sq) {
    const v = this.view;
    if (this.result) return { kind: "none" };
    if (this.mode === "ai" && this.state.turn !== this.human) return { kind: "none" };
    if (v.selected != null) {
      const targets = v.legal.filter((m) => m.to === sq);
      if (targets.length) {
        if (targets.some((m) => m.promo)) {
          return { kind: "promote", sq, color: this.state.turn, options: targets };
        }
        this.play(targets[0]);
        return { kind: "moved" };
      }
      if (sq === v.selected) { v.selected = null; v.legal = []; return { kind: "deselect" }; }
      if (this.own(sq)) { this.select(sq); return { kind: "select" }; }
      v.selected = null; v.legal = [];
      return { kind: "deselect" };
    }
    if (this.own(sq)) { this.select(sq); return { kind: "select" }; }
    return { kind: "none" };
  }

  playPromotion(letter) {
    const mv = this.view.legal.find((m) => m.promo === letter);
    if (mv) this.play(mv);
  }

  play(mv) {
    const mover = this.state.turn;
    const piece = this.state.squares[mv.frm];
    this.history.push(this.state);
    if (mv.captured) this.captured[mover].push(mv.captured);
    this.sans.push(san(this.state, mv, legalMoves(this.state)));
    let rookAnim = null;
    if (mv.castle) {
      const rook = mover === WHITE ? "R" : "r";
      rookAnim = mv.castle === "K"
        ? [rook, mover === WHITE ? 63 : 7, mover === WHITE ? 61 : 5]
        : [rook, mover === WHITE ? 56 : 0, mover === WHITE ? 59 : 3];
    }
    this.state = applyMove(this.state, mv);
    const v = this.view;
    v.selected = null;
    v.legal = [];
    v.hint = "";
    v.lastMove = [mv.frm, mv.to];
    this.pendingAnim = [piece, mv.frm, mv.to, rookAnim];
    this.lastMoveInfo = { capture: Boolean(mv.captured), castle: mv.castle || null,
                          promo: mv.promo || null };
    this.sync();
    return this.sans[this.sans.length - 1];
  }

  undo() {
    if (!this.history.length) return false;
    const pop = () => { this.state = this.history.pop(); if (this.sans.length) this.sans.pop(); };
    pop();
    while (this.mode === "ai" && this.history.length && this.state.turn !== this.human) pop();
    this.captured = this.capturesFrom(this.state);
    this.view.lastMove = null;
    this.pendingAnim = null;
    this.sync();
    return true;
  }

  flip() { this.view.orientation = this.view.orientation === "w" ? "b" : "w"; }

  setDifficulty(key) {
    if (key === "human") this.mode = "human";
    else { this.mode = "ai"; this.difficulty = key; }
    this.sync();
  }

  aiToMove() {
    return this.mode === "ai" && !this.result && this.state.turn !== this.human;
  }
}

// ------------------------------------------------------------------ wiring ----
export function startApp(canvas) {
  const ctx = canvas.getContext("2d");
  const store = new Map();
  const game = new Game();

  // ---- sound + touch feedback ------------------------------------------
  const sound = new Sound(Sound.storedPreference());
  const haptics = new Haptics();
  game.view.soundOn = sound.enabled;
  game.view.hapticsOn = haptics.enabled;
  game.view.hapticsAvailable = haptics.available;

  function feedback(kind) {
    sound.play(kind);
    haptics.bump(kind);
  }

  /** Which cue a completed move deserves. */
  function cueForLastMove() {
    const info = game.lastMoveInfo || {};
    if (game.view.result) return game.view.result === "checkmate" ? "win" : "draw";
    if (info.promo) return "promote";
    if (game.view.inCheck) return "check";
    if (info.castle) return "castle";
    if (info.capture) return "capture";
    return "move";
  }

  // Dev/screenshot hooks, mirroring the desktop app's --fen and CHESS_AUTOPLAY:
  //   ?fen=<FEN>  ?difficulty=casual|club|master|human  ?flip=1
  //   ?moves=e2e4,e7e5   ?promote=e7e8q
  const qp = new URLSearchParams(location.search);
  if (qp.get("difficulty")) game.setDifficulty(qp.get("difficulty"));
  if (qp.get("fen")) game.loadFen(qp.get("fen"));
  if (qp.get("fen")) {
    // A loaded position can be the engine's move and nothing else would ever
    // start the search: the human cannot move out of turn and no reply arrives.
    setTimeout(() => maybeAI(), 0);
  }
  if (qp.get("flip") === "1") game.flip();
  if (qp.get("moves")) {
    for (const uci of qp.get("moves").split(",").filter(Boolean)) {
      const frm = sqIndex(uci.slice(0, 2)), to = sqIndex(uci.slice(2, 4));
      const promo = uci.length > 4 ? uci[4].toUpperCase() : undefined;
      const mv = legalMoves(game.state).find((m) => m.frm === frm && m.to === to &&
        (promo ? m.promo === promo : !m.promo));
      if (mv) game.play(mv); else console.warn("scripted move rejected", uci);
    }
    game.view.lastMove = game.sans.length
      ? [sqIndex(qp.get("moves").split(",").pop().slice(0, 2)),
         sqIndex(qp.get("moves").split(",").pop().slice(2, 4))] : null;
  }
  const probe = qp.get("probe") === "1";
  let firstPaint = true, framesPainted = 0, flashCount = 0;

  /** Automated visual assertion: sample the canvas so a headless run can prove
   *  something was actually painted (used by the screenshot harness). */
  function reportPixels() {
    const w = canvas.width, h = canvas.height;
    const img = ctx.getImageData(0, 0, w, h).data;
    let lit = 0, opaque = 0;
    for (let i = 0; i < img.length; i += 4 * 53) {
      if (img[i + 3] > 10) opaque++;
      if (img[i] + img[i + 1] + img[i + 2] > 120) lit++;
    }
    const l = layout(Math.floor(canvas.clientWidth), Math.floor(canvas.clientHeight));
    const [bx, by, bs] = l.board;
    const sample = (x, y) => {
      const i = (Math.floor(y) * w + Math.floor(x)) * 4;
      return [img[i], img[i + 1], img[i + 2], img[i + 3]];
    };
    console.log("[probe] canvas", w, "x", h, "frames", framesPainted,
      "opaqueSamples", opaque, "litSamples", lit,
      "| lightSquare", sample(bx + bs * 0.08, by + bs * 0.92).join(","),
      "| darkSquare", sample(bx + bs * 0.08, by + bs * 0.08).join(","),
      "| title", sample(l.sidebar[0] + 20, l.sidebar[1] + 18).join(","),
      "| frame", sample(bx - l.frameW * 0.5, by + bs * 0.5).join(","));
  }

  let L = null;
  let animStart = 0, animTimer = 0, hintTimer = 0;
  let pulseStart = performance.now(), pulseOn = false;
  let needDraw = false, thinkingToken = 0;
  let worker = null, workerBusy = false;

  // engine in a worker so the UI keeps painting (the desktop app uses a thread)
  try {
    worker = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
    worker.onmessage = (ev) => {
      workerBusy = false;
      engineDone(ev.data.move, ev.data.searchId);
    };
    worker.onerror = () => { worker = null; };
  } catch (err) { worker = null; }

  const log = (...a) => console.log("[chess]", ...a);

  function requestDraw() { needDraw = true; }

  function resize() {
    const dpr = window.devicePixelRatio || 1;
    // Use the real viewport: forcing a minimum width pushed the sidebar off the
    // right edge on phones instead of switching to the compact layout.
    const w = Math.max(120, Math.floor(canvas.clientWidth));
    const h = Math.max(120, Math.floor(canvas.clientHeight));
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    store.clear();
    L = null;
    log("resize", w, h, "dpr", dpr);
    requestDraw();
  }

  function frame(now) {
    if (game.view.anim) {
      const t = (now - animStart) / ANIM_MS;
      if (t >= 1) { game.view.anim = null; animTimer = 0; maybeAI(); }
      else game.view.anim.t = t;
      requestDraw();
    }
    if (game.view.pressFx) {
      const e = (now - game.view.pressFx.start) / 150;
      if (e >= 1) game.view.pressFx = null;
      else game.view.pressFx.k = 1 - e;
      requestDraw();
    }
    if (game.view.checkSq != null && !game.view.result) {
      if (!pulseOn) { pulseOn = true; pulseStart = now; }
      const phase = ((now - pulseStart) % (PULSE_PERIOD * 1000)) / (PULSE_PERIOD * 1000);
      game.view.checkPulse = 0.5 - 0.5 * Math.cos(2 * Math.PI * phase);
      if (!game.view.thinking) requestDraw();
    } else if (pulseOn) { pulseOn = false; game.view.checkPulse = 1; requestDraw(); }

    if (needDraw || firstPaint) {
      needDraw = false;
      firstPaint = false;
      try {
        L = paintApp(ctx, Math.floor(canvas.clientWidth), Math.floor(canvas.clientHeight),
                     game.view, store);
        framesPainted++;
        if (probe) reportPixels();
      } catch (err) {
        console.error("[chess] paint failed:", err && err.stack ? err.stack : err);
      }
    }
    requestAnimationFrame(frame);
  }

  // ---- hit testing --------------------------------------------------------
  function hitButton(x, y) {
    if (!L) return null;
    const hit = (r) => x >= r[0] && x <= r[0] + r[2] && y >= r[1] && y <= r[1] + r[3];
    const promo = game.view.promotion;
    if (promo) {
      for (const [letter, [px, py, pw, ph]] of Object.entries(promo.rects || {})) {
        if (x >= px && x <= px + pw && y >= py && y <= py + ph) return `promo:${letter}`;
      }
      return null;
    }
    if (L.soundChip && hit(L.soundChip)) return "sound";
    if (L.hapticsChip && hit(L.hapticsChip)) return "haptics";
    for (const [id, [bx, by, bw, bh]] of Object.entries(L.buttons)) {
      if (x >= bx && x <= bx + bw && y >= by && y <= by + bh) return id;
    }
    const [dx, dy, dw, dh] = L.diff;
    if (x >= dx && x <= dx + dw && y >= dy && y <= dy + dh) {
      const idx = Math.max(0, Math.min(DIFF_LABELS.length - 1,
        Math.floor((x - dx) / (dw / DIFF_LABELS.length))));
      return `diff:${DIFF_LABELS[idx][0]}`;
    }
    return null;
  }

  const squareUnder = (x, y) => (L ? squareAt(L, x, y, game.view.orientation) : null);

  function activate(id) {
    log("action", id);
    if (id === "sound") {
      game.view.soundOn = sound.toggle();
      if (game.view.soundOn) feedback("select");
      requestDraw();
      return;
    }
    if (id === "haptics") {
      game.view.hapticsOn = haptics.toggle();
      haptics.bump("select");
      requestDraw();
      return;
    }
    if (id === "new") { cancelAnim(); game.newGame(); game.view.promotion = null; requestDraw(); }
    else if (id === "undo") {
      cancelAnim();
      if (game.undo()) { game.view.promotion = null; feedback("undo"); maybeAI(); }
      requestDraw();
    }
    else if (id === "flip") { game.flip(); requestDraw(); }
    else if (id.startsWith("diff:")) {
      game.setDifficulty(id.slice(5));
      // A search that started on the engine's turn is void once the user takes
      // over the other side: nobody may move for them in a two-player game.
      if (game.view.thinking && game.mode === "human") cancelAnim();
      requestDraw(); maybeAI();
    }
    else if (id.startsWith("promo:")) {
      game.view.promotion = null;
      game.playPromotion(id.slice(6));
      afterMove();
    }
  }

  function afterMove() {
    feedback(cueForLastMove());
    const pending = game.pendingAnim;
    game.pendingAnim = null;
    if (pending) {
      const [letter, frm, to, rook] = pending;
      game.view.anim = { letter, frm, to, t: 0 };
      if (rook) { game.view.anim.rookLetter = rook[0]; game.view.anim.rookFrm = rook[1]; game.view.anim.rookTo = rook[2]; }
      animStart = performance.now();
    }
    requestDraw();
  }

  function cancelAnim() { game.view.anim = null; thinkingToken++; game.view.thinking = false; }

  function maybeAI() {
    if (!game.aiToMove() || game.view.thinking) { requestDraw(); return; }
    game.view.thinking = true;
    requestDraw();
    const searchId = ++thinkingToken;
    const fen = toFen(game.state);
    const level = game.difficulty;
    const started = performance.now();
    log("engine start", level, fen);
    if (worker && !workerBusy) {
      workerBusy = true;
      worker.postMessage({ fen, level, searchId });
    } else {
      setTimeout(() => {
        let move = null;
        try { ({ move } = chooseMove(fromFen(fen), level)); }
        catch (err) { log("engine error", err); }
        engineDone(move, searchId, performance.now() - started);
      }, 0);
    }
  }

  function engineDone(move, searchId, elapsed) {
    if (searchId !== thinkingToken) { log("engine result discarded (stale)"); return; }
    game.view.thinking = false;
    if (move && !game.aiToMove()) {
      log("engine result discarded (engine no longer to move)", sqName(move.frm) + sqName(move.to));
      requestDraw();
      return;
    }
    if (move) {
      log("engine plays", sqName(move.frm) + sqName(move.to), elapsed ? `${Math.round(elapsed)}ms` : "");
      game.play(move);
      afterMove();
    } else { requestDraw(); }
  }

  function flashHint() {
    if (!game.view.hint) return;
    if (hintTimer) clearTimeout(hintTimer);
    hintTimer = setTimeout(() => {
      hintTimer = 0;
      if (game.view.hint) { game.view.hint = ""; requestDraw(); }
    }, 4000);
  }

  function onSquare(sq) {
    if (game.view.thinking) return;
    const action = game.clickSquare(sq);
    log("click", sqName(sq), action.kind);
    if (action.kind === "select") feedback("select");
    else if (action.kind === "deselect" && game.view.hint) feedback("reject");
    if (action.kind === "promote") {
      game.view.promotion = { sq: action.sq, color: action.color, options: action.options, rects: {} };
      requestDraw();
      return;
    }
    if (action.kind === "moved") { afterMove(); return; }
    flashHint();
    requestDraw();
  }

  // ---- events -------------------------------------------------------------
  canvas.addEventListener("pointerdown", (ev) => {
    sound.unlock();          // must happen inside the gesture, or audio is muted
    const rect = canvas.getBoundingClientRect();
    const x = ev.clientX - rect.left, y = ev.clientY - rect.top;
    const hit = hitButton(x, y);
    if (hit) { game.view.pressedButton = hit; requestDraw(); }
    const sq = hit ? null : squareUnder(x, y);
    if (sq != null) {
      game.view.pressFx = { sq, k: 1, start: performance.now() };
      flashCount++;          // observable, unlike the 150 ms transient itself
    }
    canvas.setPointerCapture(ev.pointerId);
  });

  canvas.addEventListener("pointerup", (ev) => {
    const rect = canvas.getBoundingClientRect();
    const x = ev.clientX - rect.left, y = ev.clientY - rect.top;
    const pressed = game.view.pressedButton;
    game.view.pressedButton = null;
    if (!hoverCapable) game.view.hoverSq = null;
    const hit = hitButton(x, y);
    if (pressed && hit === pressed) { activate(hit); return; }
    if (game.view.promotion) { requestDraw(); return; }
    if (hit) { requestDraw(); return; }
    const sq = squareUnder(x, y);
    if (sq == null) { requestDraw(); return; }
    onSquare(sq);
  });

  const hoverCapable = window.matchMedia("(hover: hover) and (pointer: fine)").matches;

  canvas.addEventListener("pointermove", (ev) => {
    if (!hoverCapable) return;      // touch: no sticky hover highlight after a tap
    const rect = canvas.getBoundingClientRect();
    const x = ev.clientX - rect.left, y = ev.clientY - rect.top;
    let changed = false;
    const hit = hitButton(x, y);
    if (hit !== game.view.hoverButton) { game.view.hoverButton = hit; changed = true; }
    const sq = hit ? null : squareUnder(x, y);
    if (sq !== game.view.hoverSq) { game.view.hoverSq = sq; changed = true; }
    canvas.style.cursor = hit || (sq != null && game.own(sq)) ? "pointer" : "default";
    if (changed && !game.view.thinking) requestDraw();
  });

  canvas.addEventListener("contextmenu", (ev) => ev.preventDefault());

  canvas.addEventListener("pointerleave", () => {
    game.view.hoverSq = null;
    game.view.hoverButton = null;
    canvas.style.cursor = "default";
    requestDraw();
  });

  window.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      if (game.view.promotion) game.view.promotion = null;
      game.view.selected = null;
      game.view.legal = [];
      requestDraw();
      return;
    }
    const k = ev.key.toLowerCase();
    if (k === "n") { activate("new"); ev.preventDefault(); }
    else if (k === "u") { activate("undo"); ev.preventDefault(); }
    else if (k === "f") { activate("flip"); ev.preventDefault(); }
  });

  new ResizeObserver(resize).observe(canvas);
  window.addEventListener("resize", resize);
  window.addEventListener("orientationchange", () => setTimeout(resize, 120));
  if (window.visualViewport) window.visualViewport.addEventListener("resize", resize);
  resize();
  requestAnimationFrame(frame);
  log("ready", game.view.status);

  // exposed for the automated harness (CDP clicks need viewport coordinates)
  const currentLayout = () => L || layout(Math.floor(canvas.clientWidth),
    Math.floor(canvas.clientHeight), game.view.hapticsAvailable !== false);
  const centerOf = (rect) => {
    const box = canvas.getBoundingClientRect();
    return [box.left + rect[0] + rect[2] / 2, box.top + rect[1] + rect[3] / 2];
  };
  window.__chess = {
    game, activate, onSquare, paint: () => requestDraw(), ready: true,
    audio: sound, haptics,
    squareCenter: (sq) => centerOf(squareRect(currentLayout(), sq, game.view.orientation)),
    buttonCenter: (id) => centerOf(currentLayout().buttons[id]),
    diffCenter: (index) => {
      const [x, y, w, h] = currentLayout().diff;
      const segW = w / DIFF_LABELS.length;
      return centerOf([x + segW * index, y, segW, h]);
    },
    promoCenter: (letter) => {
      const rect = (game.view.promotion && game.view.promotion.rects || {})[letter];
      return rect ? centerOf(rect) : null;
    },
    stats: () => ({
      fen: toFen(game.state), turn: game.state.turn, thinking: game.view.thinking,
      selected: game.view.selected, legal: game.view.legal.length,
      sans: game.sans.slice(), status: game.view.status, inCheck: game.view.inCheck,
      hint: game.view.hint, orientation: game.view.orientation,
      result: game.view.result, promotion: Boolean(game.view.promotion),
      square: currentLayout().sq, frames: framesPainted,
      // geometry for the mobile layout assertions
      mode: currentLayout().mode,
      board: currentLayout().board,
      buttons: currentLayout().buttons,
      moves: currentLayout().moves,
      viewport: [canvas.clientWidth, canvas.clientHeight],
      dpr: window.devicePixelRatio,
      soundOn: game.view.soundOn, hapticsOn: game.view.hapticsOn,
      hapticsAvailable: game.view.hapticsAvailable,
      cues: sound.played.slice(), lastHaptic: haptics.last, flashes: flashCount,
      soundChip: currentLayout().soundChip, hapticsChip: currentLayout().hapticsChip,
      // compact header geometry, so a test can prove the strength chip and the
      // eval bar keep clear of the sound/haptics toggles
      chipBox: currentLayout().chipBox || null,
      evalBox: currentLayout().evalBox || null,
      emptyMovesText: noMovesNote(game.view),
    }),
    pixels: () => {
      const w = canvas.width, h = canvas.height;
      const img = ctx.getImageData(0, 0, w, h).data;
      let sum = 0;
      for (let i = 0; i < img.length; i += 4 * 31) sum += img[i] + img[i + 1] + img[i + 2];
      return sum;
    },
  };
  return game;
}

const canvas = document.getElementById("board");
startApp(canvas);
