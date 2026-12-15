// Browser app: game controller + DOM panel + 3D scene wiring.
// The rules engine (chess.js), AI (ai.js) and audio (audio.js) are shared with
// the desktop build's test suite; only the presentation layer is new here.
import {
  BLACK, START_FEN, WHITE, applyMove, fromFen, inCheck, kingSquare, legalMoves,
  outcome, san, sqIndex, sqName, toFen,
} from "./chess.js";
import { chooseMove, evaluate, LEVELS } from "./ai.js";
import { Sound, Haptics, Music, MUSIC_MODES } from "./audio.js";
import {
  LANGUAGES, getLanguage, normaliseLanguage, saveLanguage, setLanguage, storedLanguage, t,
} from "./i18n.js";
import { Chess3D } from "./scene3d.js";

const SET_SIZE = { P: 8, N: 2, B: 2, R: 2, Q: 1 };
const PIECE_VALUE = { P: 1, N: 3, B: 3, R: 5, Q: 9, K: 0 };
const DIFF_LABELS = [
  ["casual", "Casual"], ["club", "Club"], ["master", "Master"], ["human", "2P"],
];
const GLYPH = {
  P: "♙", N: "♘", B: "♗", R: "♖", Q: "♕", K: "♔",
  p: "♟", n: "♞", b: "♝", r: "♜", q: "♛", k: "♚",
};
const PIECE_NAME = { P: "pawn", N: "knight", B: "bishop", R: "rook", Q: "queen", K: "king" };

function newView(state, language = "en") {
  return {
    state, orientation: "w", selected: null, legal: [], lastMove: null, checkSq: null,
    hoverSq: null, status: t("status.to_move", {
      color: t("color.white", {}, language),
    }, language), subtitle: "", mode: "ai",
    difficulty: "club", thinking: false, soundOn: false, musicOn: false, hapticsOn: false,
    hapticsAvailable: false, hint: "", resultHeadline: "", resultDetail: "",
    anim: null, capturedWhite: [], capturedBlack: [], result: null, promotion: null,
    evalCp: 0, inCheck: false, checkReplies: 0, checkAllKing: false, language,
  };
}

class Game {
  constructor(difficulty = "club", mode = "ai", human = WHITE, language = "en") {
    this.difficulty = difficulty;
    this.mode = mode;
    this.human = human;
    this.language = normaliseLanguage(language);
    this.newGame();
  }

  colorName(color) {
    return t(color === "w" ? "color.white" : "color.black", {}, this.language);
  }

  newGame() {
    this.state = fromFen(START_FEN);
    this.view = newView(this.state, this.language);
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
    Object.assign(this.view, newView(this.state, this.language), {
      difficulty: this.difficulty, mode: this.mode,
      capturedWhite: this.captured.w, capturedBlack: this.captured.b,
      language: this.language,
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
    v.capturedWhite = this.captured.w;
    v.capturedBlack = this.captured.b;
    v.difficulty = this.difficulty;
    v.mode = this.mode;
    const k = kingSquare(this.state, this.state.turn);
    v.checkSq = inCheck(this.state) ? k : null;
    const [out, reason] = outcome(this.state);
    this.result = out !== "ongoing" ? [out, reason] : null;
    v.language = this.language;
    if (this.result) {
      if (out === WHITE || out === BLACK) {
        const name = this.colorName(out);
        v.status = t("status.checkmate", { color: name }, this.language);
        v.resultHeadline = t("result.checkmate", {}, this.language);
        v.resultDetail = t("result.win_detail", {
          color: name, moves: this.sans.length, count: this.sans.length,
        }, this.language);
      } else {
        const why = t(`reason.${reason}`, {}, this.language);
        v.status = t("status.draw", { reason: why }, this.language);
        v.resultHeadline = t("result.draw", {}, this.language);
        v.resultDetail = t("result.draw_detail", {
          reason: why, moves: this.sans.length, count: this.sans.length,
        }, this.language);
      }
      v.subtitle = t("subtitle.moves", {
        n: this.sans.length, count: this.sans.length,
      }, this.language);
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
        v.status = t("status.in_check", {
          color: this.colorName(this.state.turn),
        }, this.language);
      } else {
        v.status = t("status.to_move", {
          color: this.colorName(this.state.turn),
        }, this.language);
      }
      v.subtitle = t("subtitle.move", { n: this.state.fullmove }, this.language) +
        (v.inCheck ? t("subtitle.check", {}, this.language) : "");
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
    const pieceKey = PIECE_NAME[piece.toUpperCase()] || "unknown";
    const name = t(`piece.${pieceKey}`, {}, this.language);
    if (v.legal.length) v.hint = "";
    else if (v.checkSq !== null) {
      v.hint = t("hint.in_check", { piece: name }, this.language);
    } else v.hint = t("hint.no_moves", { piece: name }, this.language);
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
        return { kind: "moved", mv: targets[0] };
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
    if (mv) { this.play(mv); return mv; }
    return null;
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

  setLanguage(language) {
    this.language = normaliseLanguage(language);
    this.view.language = this.language;
    this.view.hint = "";
    this.sync();
    return this.language;
  }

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
  const $ = (id) => document.getElementById(id);
  const qp = new URLSearchParams(location.search);
  // English stays the default; ?lang=it or a previous choice switches us.
  const initialLanguage = normaliseLanguage(qp.get("lang") || storedLanguage());
  setLanguage(initialLanguage);
  if (qp.get("lang")) saveLanguage(initialLanguage);
  const game = new Game("club", "ai", WHITE, initialLanguage);
  const sound = new Sound(Sound.storedPreference());
  const music = new Music(sound, Music.storedMode(), Music.storedVolume());
  const haptics = new Haptics();
  game.view.soundOn = sound.enabled;
  game.view.musicOn = music.enabled;
  game.view.hapticsOn = haptics.enabled;
  game.view.hapticsAvailable = haptics.available;

  const log = (...a) => console.log("[chess]", ...a);
  let flashCount = 0, hintTimer = 0, thinkingToken = 0;
  let worker = null, workerBusy = false;

  // engine in a worker so the UI keeps painting (the desktop app uses a thread)
  try {
    worker = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
    worker.onmessage = (ev) => { workerBusy = false; engineDone(ev.data.move, ev.data.searchId); };
    worker.onerror = () => { worker = null; };
  } catch (err) { worker = null; }

  // ---- 3D scene ------------------------------------------------------------
  const scene = new Chess3D(canvas, {
    onGrab: (sq) => {
      if (game.view.thinking || game.result) return false;
      if (game.view.selected === sq) return true;
      onSquare(sq);
      return game.view.selected === sq;
    },
    onPick: (sq) => { onSquare(sq); },
    onDrop: (sq) => {
      const v = game.view;
      if (v.promotion) return false;
      const targets = v.legal.filter((m) => m.to === sq);
      if (!targets.length) return false;
      if (targets.some((m) => m.promo)) {
        v.promotion = { sq, color: game.state.turn, options: targets };
        showPromo();
        return false;
      }
      game.play(targets[0]);
      afterMove(targets[0]);
      return true;
    },
    onDragEnd: () => {},
    onDragStart: () => {},
    onHover: (sq) => {
      game.view.hoverSq = sq;
      scene.setHover(sq != null && game.own(sq) ? sq : null);
      canvas.style.cursor = sq != null && game.own(sq) ? "pointer" : "default";
    },
  });

  function feedback(kind) { sound.play(kind); haptics.bump(kind); }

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

  /** Translate the controller's pending move into a scene animation. */
  function sceneAnim(mv) {
    const p = game.pendingAnim;
    if (!p) return null;
    const [letter, frm, to, rook] = p;
    const anim = { letter, frm, to };
    if (mv.captured) {
      // en passant removes the pawn beside the destination, not on it
      anim.capturedAt = mv.ep ? (frm >> 3) * 8 + (to & 7) : to;
    }
    if (mv.promo) anim.promo = mv.promo;
    if (rook) { anim.rookLetter = rook[0]; anim.rookFrm = rook[1]; anim.rookTo = rook[2]; }
    return anim;
  }

  function syncSceneMarkers() {
    const v = game.view;
    scene.setSelected(v.selected);
    scene.setLegalMoves(v.legal);
    scene.setLastMove(v.lastMove);
    scene.setCheck(v.checkSq);
  }

  /** Push the current position (and optionally a glide) into the 3D scene. */
  function pushState(mv = null) {
    scene.applyState(game.state, game.pendingAnim ? sceneAnim(mv) : null);
    syncSceneMarkers();
  }

  function afterMove(mv) {
    feedback(cueForLastMove());
    const pending = game.pendingAnim;
    game.pendingAnim = null;
    pushState(mv);
    syncUI();
    maybeAI();
  }

  function cancelAnim() {
    scene.finishTweens();
    thinkingToken++;
    game.view.thinking = false;
  }

  function maybeAI() {
    if (!game.aiToMove() || game.view.thinking) { syncUI(); return; }
    game.view.thinking = true;
    syncUI();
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
      syncUI();
      return;
    }
    if (move) {
      log("engine plays", sqName(move.frm) + sqName(move.to), elapsed ? `${Math.round(elapsed)}ms` : "");
      game.play(move);
      afterMove(move);
    } else { syncUI(); }
  }

  function flashHint() {
    if (!game.view.hint) return;
    if (hintTimer) clearTimeout(hintTimer);
    hintTimer = setTimeout(() => {
      hintTimer = 0;
      if (game.view.hint) { game.view.hint = ""; syncUI(); }
    }, 4000);
  }

  function onSquare(sq) {
    if (game.view.thinking) return;
    const action = game.clickSquare(sq);
    log("click", sqName(sq), action.kind);
    if (action.kind === "select") feedback("select");
    else if (action.kind === "deselect" && game.view.hint) feedback("reject");
    if (action.kind === "promote") {
      game.view.promotion = { sq: action.sq, color: action.color, options: action.options };
      showPromo();
      syncUI();
      return;
    }
    if (action.kind === "moved") { afterMove(action.mv); return; }
    flashHint();
    syncSceneMarkers();
    syncUI();
  }

  // ---- DOM panel -----------------------------------------------------------
  const movesList = $("movesList");
  const promoOverlay = $("promo");
  const promoOptions = $("promoOptions");
  const banner = $("banner");
  const musicModal = $("musicModal");
  const musicModes = $("musicModes");
  const nowPlayingButton = $("nowPlaying");
  const languageSelect = $("languageSelect");

  function buildDiffSeg() {
    const seg = $("diffSeg");
    seg.innerHTML = "";
    for (const [key] of DIFF_LABELS) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = t(`difficulty.${key}`);
      b.setAttribute("role", "radio");
      b.dataset.diff = key;
      b.addEventListener("click", () => activate(`diff:${key}`));
      seg.appendChild(b);
    }
  }

  function buildMusicModes() {
    musicModes.innerHTML = "";
    for (const [key] of MUSIC_MODES) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = t(`music.mode.${key}`);
      button.dataset.mode = key;
      button.setAttribute("role", "radio");
      button.addEventListener("click", () => chooseMusicMode(key));
      musicModes.appendChild(button);
    }
  }

  function buildLanguageSelect() {
    languageSelect.innerHTML = "";
    for (const [code, label] of LANGUAGES) {
      const option = document.createElement("option");
      option.value = code;
      option.textContent = label;
      languageSelect.appendChild(option);
    }
    languageSelect.value = game.language;
  }

  function applyStaticTranslations() {
    for (const el of document.querySelectorAll("[data-i18n]")) {
      el.textContent = t(el.dataset.i18n);
    }
    for (const el of document.querySelectorAll("[data-i18n-title]")) {
      el.setAttribute("title", t(el.dataset.i18nTitle));
    }
    for (const el of document.querySelectorAll("[data-i18n-aria-label]")) {
      el.setAttribute("aria-label", t(el.dataset.i18nAriaLabel));
    }
    document.documentElement.lang = getLanguage();
  }

  function chooseLanguage(language) {
    const code = normaliseLanguage(language);
    setLanguage(code);
    saveLanguage(code);
    game.setLanguage(code);
    applyStaticTranslations();
    buildDiffSeg();
    buildMusicModes();
    buildLanguageSelect();
    syncUI();
    log("language", code);
    return code;
  }

  function chooseMusicMode(mode) {
    music.setMode(mode);
    if (mode !== "off") music.start();
    game.view.musicOn = music.enabled;
    syncUI();
  }

  function openMusicModal() {
    musicModal.classList.remove("hidden");
    syncUI();
    const active = musicModes.querySelector('[aria-checked="true"]');
    if (active) active.focus();
  }

  function closeMusicModal() {
    musicModal.classList.add("hidden");
    nowPlayingButton.focus();
  }

  function showPromo() {
    const promo = game.view.promotion;
    promoOptions.innerHTML = "";
    for (const mv of promo.options) {
      const letter = mv.promo;
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = GLYPH[promo.color === "w" ? letter : letter.toLowerCase()];
      if (promo.color === "b") b.classList.add("dark");
      b.dataset.promo = letter;
      b.addEventListener("click", () => activate(`promo:${letter}`));
      promoOptions.appendChild(b);
    }
    promoOverlay.classList.remove("hidden");
  }

  function materialScore(list) {
    let s = 0;
    for (const p of list) s += PIECE_VALUE[p.toUpperCase()] || 0;
    return s;
  }

  function noMovesNote() {
    const v = game.view;
    if (v.result) return t("moves.none_played");
    const color = t(v.state.turn === "w" ? "color.white" : "color.black").toLowerCase();
    return t("moves.none_yet_start", { color });
  }

  function renderMoves() {
    let html = "";
    for (let i = 0; i < game.sans.length; i += 2) {
      const white = game.sans[i] || "";
      const black = game.sans[i + 1] || "";
      html += `<li><span class="num">${i / 2 + 1}.</span><span class="mv">${white}</span>` +
              `<span class="mv">${black}</span></li>`;
    }
    movesList.innerHTML = html ||
      `<li><span class="num"></span><span class="mv" style="color:var(--text-dim)">${noMovesNote()}</span></li>`;
    movesList.scrollTop = movesList.scrollHeight;
  }

  function syncUI() {
    const v = game.view;
    $("statusText").textContent = v.status;
    $("subtitle").textContent = v.subtitle;
    $("hint").textContent = v.hint;

    // evaluation bar: logistic curve around 0, clamped to the track
    const pct = Math.max(2, Math.min(98, 100 / (1 + Math.exp(-v.evalCp / 350))));
    $("evalWhite").style.width = pct.toFixed(1) + "%";
    const pawns = v.evalCp / 100;
    $("evalLabel").textContent = (pawns > 0 ? "+" : "") + pawns.toFixed(1);

    // captured material (white's row shows the black pieces it took)
    const capW = $("capWhite"), capB = $("capBlack");
    capW.textContent = v.capturedWhite.map((p) => GLYPH[p]).join(" ");
    capB.textContent = v.capturedBlack.map((p) => GLYPH[p]).join(" ");
    capW.classList.toggle("light", false);
    capB.classList.toggle("light", true);
    const diff = materialScore(v.capturedWhite) - materialScore(v.capturedBlack);
    $("capWhiteScore").textContent = diff > 0 ? `+${diff}` : "";
    $("capBlackScore").textContent = diff < 0 ? `+${-diff}` : "";

    renderMoves();

    for (const b of $("diffSeg").children) {
      const active = (b.dataset.diff === "human" ? "human" : game.difficulty) === b.dataset.diff;
      b.setAttribute("aria-checked", String(active));
    }
    const chipSound = $("chipSound"), chipHaptics = $("chipHaptics");
    chipSound.setAttribute("aria-pressed", String(v.soundOn));
    v.musicOn = music.enabled;
    $("chipMusic").setAttribute("aria-pressed", String(music.enabled));
    chipHaptics.setAttribute("aria-pressed", String(v.hapticsOn));
    chipHaptics.disabled = !v.hapticsAvailable;

    // soundtrack choice, current track and volume live in one place
    const hasLibrary = Boolean(music.library);
    const title = music.title;
    const byline = music.byline;
    $("nowPlayingTitle").textContent = title;
    $("nowPlayingByline").textContent = byline;
    $("musicNowTitle").textContent = title;
    $("musicNowByline").textContent = byline;
    for (const button of musicModes.children) {
      button.setAttribute("aria-checked", String(button.dataset.mode === music.mode));
    }
    $("musicNext").disabled = !music.canNext;
    $("musicVolume").value = String(music.volume);
    $("musicVolumeValue").textContent = `${music.volume}%`;
    $("musicCredits").setAttribute("href", music.creditsUrl || "assets/music/CREDITS.txt");
    const status = $("musicStatus");
    if (music.libraryError) status.textContent = t("music.library_error");
    else if (!hasLibrary) status.textContent = t("music.loading");
    else if (music.mode !== "off" && music.mode !== "ivory" && !music.currentTrack) {
      status.textContent = t("music.no_tracks_genre");
    } else {
      status.textContent = "";
    }

    if (v.result) {
      $("bannerHead").textContent = v.resultHeadline;
      $("bannerDetail").textContent = v.resultDetail;
      banner.classList.remove("hidden");
    } else {
      banner.classList.add("hidden");
    }
    if (!v.promotion) promoOverlay.classList.add("hidden");
  }

  function activate(id) {
    log("action", id);
    if (id === "language") {
      chooseLanguage(game.language === "en" ? "it" : "en");
      return;
    }
    if (id.startsWith("language:")) {
      chooseLanguage(id.slice(9));
      return;
    }
    if (id === "sound") {
      game.view.soundOn = sound.toggle();
      if (game.view.soundOn) feedback("select");
      syncUI();
      return;
    }
    if (id === "music") {
      music.toggle();
      game.view.musicOn = music.enabled;
      syncUI();
      return;
    }
    if (id === "haptics") {
      game.view.hapticsOn = haptics.toggle();
      haptics.bump("select");
      syncUI();
      return;
    }
    if (id === "new") {
      cancelAnim();
      game.newGame();
      game.view.promotion = null;
      pushState();
      scene.setOrientation(game.view.orientation);
      syncUI();
    } else if (id === "undo") {
      cancelAnim();
      if (game.undo()) { game.view.promotion = null; feedback("undo"); pushState(); maybeAI(); }
      syncUI();
    } else if (id === "flip") {
      game.flip();
      scene.setOrientation(game.view.orientation);
      syncUI();
    } else if (id === "view") {
      scene.resetView();
      scene.setOrientation(game.view.orientation);
    } else if (id.startsWith("diff:")) {
      game.setDifficulty(id.slice(5));
      // A search that started on the engine's turn is void once the user takes
      // over the other side: nobody may move for them in a two-player game.
      if (game.view.thinking && game.mode === "human") cancelAnim();
      syncUI(); maybeAI();
    } else if (id.startsWith("promo:")) {
      game.view.promotion = null;
      afterMove(game.playPromotion(id.slice(6)));
    }
  }

  // ---- URL hooks (dev / screenshot harness) --------------------------------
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

  /** Automated visual assertion: sample the rendered canvas so a headless run
   *  can prove something was actually painted. */
  function reportPixels() {
    const w = canvas.width, h = canvas.height;
    const off = document.createElement("canvas");
    off.width = w; off.height = h;
    const c2 = off.getContext("2d");
    c2.drawImage(canvas, 0, 0);
    const img = c2.getImageData(0, 0, w, h).data;
    let lit = 0, opaque = 0;
    for (let i = 0; i < img.length; i += 4 * 53) {
      if (img[i + 3] > 10) opaque++;
      if (img[i] + img[i + 1] + img[i + 2] > 120) lit++;
    }
    const at = (x, y) => {
      const i = (Math.floor(y) * w + Math.floor(x)) * 4;
      return [img[i], img[i + 1], img[i + 2], img[i + 3]].join(",");
    };
    const dpr = window.devicePixelRatio || 1;
    const [ax, ay] = scene.projectSquare(0);   // a8, client coords
    console.log("[probe] canvas", w, "x", h, "frames", scene.frameCount,
      "opaqueSamples", opaque, "litSamples", lit,
      "| a8", at(ax * dpr, ay * dpr),
      "| frame", at(w * 0.5, h * 0.94));
  }

  // ---- events --------------------------------------------------------------
  $("btnNew").addEventListener("click", () => activate("new"));
  $("btnUndo").addEventListener("click", () => activate("undo"));
  $("btnFlip").addEventListener("click", () => activate("flip"));
  $("btnView").addEventListener("click", () => activate("view"));
  $("chipSound").addEventListener("click", () => activate("sound"));
  $("chipMusic").addEventListener("click", () => activate("music"));
  $("chipHaptics").addEventListener("click", () => activate("haptics"));
  languageSelect.addEventListener("change", (ev) => chooseLanguage(ev.target.value));
  nowPlayingButton.addEventListener("click", openMusicModal);
  $("musicClose").addEventListener("click", closeMusicModal);
  musicModal.addEventListener("click", (ev) => {
    if (ev.target === musicModal) closeMusicModal();
  });
  $("musicNext").addEventListener("click", () => {
    music.next();
    music.start();
    game.view.musicOn = music.enabled;
    syncUI();
  });
  $("musicVolume").addEventListener("input", (ev) => {
    music.setVolume(Number(ev.target.value));
  });
  banner.addEventListener("click", () => banner.classList.add("hidden"));
  // first gesture: let Web Audio run, and start music if it is already on
  function firstGesture() { sound.unlock(); music.start(); }
  window.addEventListener("pointerdown", firstGesture, { passive: true });
  window.addEventListener("keydown", firstGesture);
  canvas.addEventListener("contextmenu", (ev) => ev.preventDefault());
  canvas.addEventListener("pointerleave", () => {
    game.view.hoverSq = null;
    scene.setHover(null);
    canvas.style.cursor = "default";
  });

  window.addEventListener("keydown", (ev) => {
    const modalOpen = !musicModal.classList.contains("hidden");
    if (modalOpen && ev.key === "Escape") {
      closeMusicModal();
      return;
    }
    if (ev.target instanceof HTMLInputElement || ev.target instanceof HTMLTextAreaElement) return;
    if (modalOpen) return;
    if (ev.key === "Escape") {
      if (game.view.promotion) game.view.promotion = null;
      game.view.selected = null;
      game.view.legal = [];
      syncSceneMarkers();
      syncUI();
      return;
    }
    const k = ev.key.toLowerCase();
    if (k === "n") { activate("new"); ev.preventDefault(); }
    else if (k === "u") { activate("undo"); ev.preventDefault(); }
    else if (k === "f") { activate("flip"); ev.preventDefault(); }
    else if (k === "r") { activate("view"); ev.preventDefault(); }
    else if (k === "l") { activate("language"); ev.preventDefault(); }
  });

  new ResizeObserver(() => scene.resize()).observe(canvas.parentElement);
  window.addEventListener("orientationchange", () => setTimeout(() => scene.resize(), 120));

  applyStaticTranslations();
  buildLanguageSelect();
  buildDiffSeg();
  buildMusicModes();
  music.onChange = () => syncUI();
  music.load();
  pushState();
  scene.setOrientation(game.view.orientation);
  syncUI();
  log("ready", game.view.status);
  if (probe) setTimeout(reportPixels, 600);

  // ---- automated harness hooks (viewport coordinates) ----------------------
  const buttonEl = {
    new: "btnNew", undo: "btnUndo", flip: "btnFlip", view: "btnView",
    sound: "chipSound", music: "chipMusic", haptics: "chipHaptics",
  };
  const centerOf = (el) => {
    const r = el.getBoundingClientRect();
    return [r.left + r.width / 2, r.top + r.height / 2];
  };
  window.__chess = {
    game, activate, onSquare, paint: () => syncUI(), ready: true,
    setLanguage: (language) => chooseLanguage(language),
    audio: sound, music, haptics, scene,
    squareCenter: (sq) => scene.projectSquare(sq),
    buttonCenter: (id) => {
      const el = buttonEl[id] && $(buttonEl[id]);
      return el ? centerOf(el) : null;
    },
    diffCenter: (index) => {
      const el = $("diffSeg").children[index];
      return el ? centerOf(el) : null;
    },
    promoCenter: (letter) => {
      const el = promoOptions.querySelector(`button[data-promo="${letter}"]`);
      return el ? centerOf(el) : null;
    },
    nowPlayingCenter: () => centerOf(nowPlayingButton),
    musicModeCenter: (mode) => {
      const el = musicModes.querySelector(`button[data-mode="${mode}"]`);
      return el ? centerOf(el) : null;
    },
    stats: () => {
      const rect = (el) => {
        const r = el.getBoundingClientRect();
        return [r.left, r.top, r.width, r.height];
      };
      return {
        fen: toFen(game.state), turn: game.state.turn, thinking: game.view.thinking,
        selected: game.view.selected, legal: game.view.legal.length,
        sans: game.sans.slice(), status: game.view.status, inCheck: game.view.inCheck,
        hint: game.view.hint, orientation: game.view.orientation,
        result: game.view.result, promotion: Boolean(game.view.promotion),
        square: game.view.selected, frames: scene.frameCount,
        mode: game.view.mode,
        board: rect(canvas),
        buttons: Object.fromEntries(Object.entries(buttonEl).map(([k, id]) => [k, rect($(id))])),
        moves: rect(movesList),
        viewport: [canvas.clientWidth, canvas.clientHeight],
        dpr: window.devicePixelRatio || 1,
        soundOn: game.view.soundOn, musicOn: game.view.musicOn,
        hapticsOn: game.view.hapticsOn,
        hapticsAvailable: game.view.hapticsAvailable,
        language: game.language,
        cues: sound.played.slice(), lastHaptic: haptics.last, flashes: flashCount,
        soundChip: rect($("chipSound")), musicChip: rect($("chipMusic")),
        hapticsChip: rect($("chipHaptics")),
        musicPlaying: music.playing,
        musicMode: music.mode,
        musicVolume: music.volume,
        musicTitle: music.title,
        musicByline: music.byline,
        musicModalOpen: !musicModal.classList.contains("hidden"),
        nowPlaying: rect(nowPlayingButton),
        musicNextDisabled: $("musicNext").disabled,
        evalBox: rect($("evalTrack")),
        emptyMovesText: game.sans.length ? "" : noMovesNote(),
      };
    },
    pixels: () => {
      const w = canvas.width, h = canvas.height;
      const off = document.createElement("canvas");
      off.width = w; off.height = h;
      const c2 = off.getContext("2d");
      c2.drawImage(canvas, 0, 0);
      const img = c2.getImageData(0, 0, w, h).data;
      let sum = 0;
      for (let i = 0; i < img.length; i += 4 * 31) sum += img[i] + img[i + 1] + img[i + 2];
      return sum;
    },
  };

  return game;
}

const canvas = document.getElementById("board");
startApp(canvas);
