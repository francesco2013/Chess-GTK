// Layout + scene painting — the browser port of ui.py and ui_sidebar.py.
// Geometry is identical to the desktop build; only the backend differs.
import { ART } from "./art-data.js";
import {
  Canvas2D, PAD, SQ_MIN, drawPiece, ellipse, roundRect, tracked,
} from "./render.js";
import { FILES, sqName } from "./chess.js";

const T = ART.theme;

export const DIFF_LABELS = [["casual", "Casual"], ["club", "Club"],
  ["master", "Master"], ["human", "2P"]];
const MODE_NAME = { casual: "Casual", club: "Club", master: "Master" };
const VALUE = { P: 1, N: 3, B: 3, R: 5, Q: 9, K: 0 };

// ------------------------------------------------------------------ layout ----
/** Phones get their own layout: a desktop sidebar next to a full-size board
 *  simply does not fit, and the board must stay square and tappable. */
export function pickMode(w, h) {
  if (w >= 900 && h >= 600) return "desktop";
  return w > h ? "landscape" : "portrait";
}

export function layout(w, h, showHaptics = true) {
  const mode = pickMode(w, h);
  const L = mode === "desktop" ? layoutDesktop(w, h)
    : mode === "landscape" ? layoutLandscape(w, h)
    : layoutPortrait(w, h);
  L.showHaptics = showHaptics;
  const chip = (x, y) => [x, y, 22, 22];
  if (mode === "desktop") {
    const [sx, sy, sw] = L.title;
    L.hapticsChip = showHaptics ? chip(sx + sw - 70, sy + 6) : null;
    L.soundChip = chip(sx + sw - (showHaptics ? 42 : 70), sy + 6);
  } else {
    const [tx, ty, tw] = L.topBar;
    L.showHaptics = showHaptics;
    L.hapticsChip = showHaptics ? chip(tx + tw - 70, ty + 5) : null;
    L.soundChip = chip(tx + tw - (showHaptics ? 42 : 70), ty + 5);
  }
  return L;
}

function layoutDesktop(w, h) {
  const sidebarW = Math.max(296, Math.min(392, Math.floor(w * 0.295)));
  const gap = 30;
  const availH = h - 2 * PAD;
  const availW = w - 2 * PAD - sidebarW - gap;
  let sq = Math.max(SQ_MIN, Math.floor(Math.min(availH, availW) / 8));
  const board = sq * 8;
  const bx = PAD;
  const by = PAD + Math.floor((availH - board) / 2);
  const frame = Math.max(10, Math.round(sq * 0.205));
  const L = {
    w, h, sq, mode: "desktop",
    board: [bx, by, board, board],
    frame: [bx - frame, by - frame, board + 2 * frame, board + 2 * frame],
    frameW: frame,
    sidebar: [bx + board + gap, PAD, sidebarW, h - 2 * PAD],
    buttons: {},
  };
  const [sx, sy, sw, sh] = L.sidebar;
  let y = sy + 4;
  L.title = [sx, y, sw];
  y += 62;
  L.turn = [sx, y, sw, 74];
  y += 88;
  L.players = [sx, y, sw, 116];
  y += 128;
  const btnH = 40, btnGap = 9, bottom = sy + sh, diffH = 34;
  L.diff = [sx, bottom - diffH, sw, diffH];
  const rowY = bottom - diffH - 12 - btnH;
  L.btnRow = [sx, rowY, sw, btnH];
  const bw = (sw - 2 * btnGap) / 3;
  [["new", "New game"], ["undo", "Undo"], ["flip", "Flip"]].forEach(([id], i) => {
    L.buttons[id] = [sx + i * (bw + btnGap), rowY, bw, btnH];
  });
  L.moves = [sx, y, sw, rowY - 14 - y];
  return L;
}



function layoutPortrait(w, h) {
  const pad = Math.max(10, Math.round(Math.min(w, h) * 0.026));
  const gap = Math.round(pad * 0.8);
  const topH = Math.max(40, Math.round(Math.min(w, h) * 0.058));
  const btnH = 46;                 // comfortable thumb target
  const diffH = 38;
  // Everything except the board and the move strip.
  const fixed = pad + topH + gap + gap + btnH + gap + diffH + pad;
  const sqW = Math.floor((w - 2 * pad) / 8);
  const sqH = Math.floor((h - fixed - 56) / 8);
  const sq = Math.max(26, Math.min(sqW, sqH));
  const board = sq * 8;
  const bx = Math.round((w - board) / 2);
  const frameW = Math.max(5, Math.round(sq * 0.16));
  // the frame is drawn outside the board rect, so reserve room for it
  const boardY = pad + topH + gap + frameW;

  const L = {
    w, h, sq, mode: "portrait", compact: true, buttons: {},
    board: [bx, boardY, board, board],
    frameW,
    topBar: [pad, pad, w - 2 * pad, topH],
  };
  L.frame = [bx - frameW, boardY - frameW, board + 2 * frameW, board + 2 * frameW];

  let y = boardY + board + gap;
  L.btnRow = [pad, y, w - 2 * pad, btnH];
  const bw = (L.btnRow[2] - 16) / 3;
  [["new", "New"], ["undo", "Undo"], ["flip", "Flip"]].forEach(([id, label], i) => {
    L.buttons[id] = [pad + i * (bw + 8), y, bw, btnH];
    L.buttons[id].label = label;
  });
  y += btnH + gap;
  L.diff = [pad, y, w - 2 * pad, diffH];
  y += diffH + gap;

  // Captured material is worth the space on a phone, where the desktop's big
  // sidebar is gone: two compact player rows, then the move list takes the rest.
  const playersH = 62;
  L.players = (h - y - pad) >= playersH + 46 ? [pad, y, w - 2 * pad, playersH] : null;
  if (L.players) y += playersH + gap;
  const rest = h - y - pad;
  L.moves = rest >= 46 ? [pad, y, w - 2 * pad, rest] : null;   // drop it on short screens
  return L;
}

// --- landscape phone: square board left, slim controls right -----------------
function layoutLandscape(w, h) {
  const pad = Math.max(8, Math.round(Math.min(w, h) * 0.03));
  const gap = Math.round(pad * 0.9);
  const sideW = Math.max(196, Math.min(340, Math.round(w * 0.32)));
  const availW = w - 2 * pad - sideW - gap;
  const sq = Math.max(26, Math.min(Math.floor(availW / 8), Math.floor((h - 2 * pad) / 8)));
  const board = sq * 8;
  const frameW = Math.max(5, Math.round(sq * 0.16));
  const bx = pad;
  const by = pad + Math.floor((h - 2 * pad - board) / 2);

  const L = { w, h, sq, mode: "landscape", compact: true, buttons: {},
              board: [bx, by, board, board], frameW };
  L.frame = [bx - frameW, by - frameW, board + 2 * frameW, board + 2 * frameW];

  const sx = bx + board + frameW + gap;
  L.sidebar = [sx, pad, w - sx - pad, h - 2 * pad];
  const [x, y, sw, sh] = L.sidebar;
  const topH = Math.min(60, Math.max(46, Math.round(sh * 0.18)));
  L.topBar = [x, y, sw, topH];

  const btnH = Math.max(40, Math.min(50, Math.round(sh * 0.13)));
  let cy = y + topH + 8;
  L.btnRow = [x, cy, sw, btnH];
  const bw = (sw - 16) / 3;
  [["new", "New"], ["undo", "Undo"], ["flip", "Flip"]].forEach(([id, label], i) => {
    L.buttons[id] = [x + i * (bw + 8), cy, bw, btnH];
    L.buttons[id].label = label;
  });
  cy += btnH + 8;
  const diffH = Math.max(30, Math.round(sh * 0.1));
  L.diff = [x, cy, sw, diffH];
  cy += diffH + 10;
  const playersH = Math.min(64, Math.round(sh * 0.17));
  L.players = (y + sh - cy) >= playersH + 40 ? [x, cy, sw, playersH] : null;
  if (L.players) cy += playersH + 8;
  const rest = y + sh - cy;
  L.moves = rest >= 44 ? [x, cy, sw, rest] : null;
  return L;
}

export function squareRect(L, sq, orientation) {
  const [bx, by] = L.board, s = L.sq;
  const f = sq & 7, r = sq >> 3;
  const col = orientation === "w" ? f : 7 - f;
  const row = orientation === "w" ? r : 7 - r;
  return [bx + col * s, by + row * s, s, s];
}

export function squareAt(L, x, y, orientation) {
  const [bx, by, board] = L.board;
  if (!(x >= bx && x < bx + board && y >= by && y < by + board)) return null;
  let col = Math.floor((x - bx) / L.sq), row = Math.floor((y - by) / L.sq);
  if (orientation === "b") { col = 7 - col; row = 7 - row; }
  return row * 8 + col;
}

export function piecePlacer(L, sq, orientation, pieceH = 1.07) {
  const [rx, ry, s] = squareRect(L, sq, orientation);
  const size = s * pieceH;
  return [rx + (s - size) / 2, ry + s - 0.058 * s - 0.96 * size, size];
}

// ------------------------------------------------------------------ panels ----
function panel(cv, [x, y, w, h], radius = 14, top = "#211A16", bottom = "#141010",
              edge = "#332821", alpha = 1) {
  cv.gradBox = [x, y, x + w, y + h];
  cv.rect(x, y, w, h, ["lin", [0, 0], [0.12, 1],
    [[0, top, alpha], [1, bottom, alpha]]], radius);
  cv.rect(x + 0.5, y + 0.5, w - 1, h - 1, ["solid", edge, 0.55 * alpha], radius);
  cv.line(x + radius, y + 1.2, x + w - radius, y + 1.2, "#ffffff", 1.0, 0.05 * alpha);
}

function newSurface(w, h) {
  const dpr = window.devicePixelRatio || 1;
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.ceil(w * dpr));
  canvas.height = Math.max(1, Math.ceil(h * dpr));
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  const cv = new Canvas2D(ctx, w, h);
  cv._sprites = new Map();
  return { canvas, cv };
}

// ------------------------------------------------------------------ chrome ----
function drawBackdrop(cv, w, h, L) {
  cv.gradBox = [0, 0, w, h];
  const full = [["M", 0, 0], ["L", w, 0], ["L", w, h], ["L", 0, h], ["Z"]];
  cv.fill(full, ["lin", [0.1, 0], [0.7, 1],
    [[0, T.bg_top, 1], [0.5, "#131110", 1], [1, T.bg_bot, 1]]]);
  const [fx, fy, fw, fh] = L.frame;
  const cx = (fx + fw / 2) / w, cy = (fy + fh / 2) / h;
  cv.fill(full, ["rad", [cx, cy], 1.45,
    [[0, "#E8C070", 0.075], [0.5, "#E8C070", 0.028], [1, "#E8C070", 0]]]);
  cv.fill(full, ["rad", [0.5, 0.5], 1.25,
    [[0, "#000000", 0], [0.62, "#000000", 0], [1, "#000000", 0.22]]]);
}

function drawBoardStatic(cv, L, view) {
  const [fx, fy, fw, fh] = L.frame;
  const [bx, by, board] = L.board;
  const sq = L.sq, fwp = L.frameW;

  cv.gradBox = [fx, fy, fx + fw, fy + fh];
  cv.fill(roundRect(fx - 6, fy - 4, fw + 12, fh + 16, 22), ["solid", "#000000", 0.34]);
  cv.fill(roundRect(fx - 16, fy + 8, fw + 32, fh + 30, 32), ["solid", "#000000", 0.18]);

  cv.fill(roundRect(fx, fy, fw, fh, 16), ["lin", [0.1, 0], [0.55, 1],
    [[0, T.frame_a, 1], [0.42, "#261B14", 1], [1, T.frame_b, 1]]]);
  cv.stroke(roundRect(fx, fy, fw, fh, 16), T.gold_soft, 1.1, 0.42);
  cv.stroke([["M", fx + 14, fy + 2], ["L", fx + fw - 14, fy + 2]], "#FFEFD4", 1.6, 0.13);
  cv.stroke([["M", fx + 14, fy + fh - 2], ["L", fx + fw - 14, fy + fh - 2]], "#000000", 1.6, 0.35);

  const pin = Math.max(2.4, fwp * 0.105);
  [[fx + fwp * 0.46, fy + fwp * 0.46], [fx + fw - fwp * 0.46, fy + fwp * 0.46],
   [fx + fwp * 0.46, fy + fh - fwp * 0.46], [fx + fw - fwp * 0.46, fy + fh - fwp * 0.46]]
    .forEach(([px, py]) => {
      cv.fill(ellipse(px, py + pin * 0.28, pin, pin), ["solid", "#000000", 0.30]);
      cv.fill(ellipse(px, py, pin, pin), ["rad", [0.36, 0.30], 0.75,
        [[0, "#F2DCA0", 0.95], [0.55, "#B9902F", 0.95], [1, "#6B5220", 0.95]]]);
    });

  cv.gradBox = [bx, by, bx + board, by + board];
  cv.fill([["M", bx, by], ["L", bx + board, by], ["L", bx + board, by + board],
    ["L", bx, by + board], ["Z"]], ["solid", T.dark_b, 1]);
  const lightPaint = ["lin", [0, 0], [0.30, 1],
    [[0, "#F8ECD3", 1], [0.55, "#EDDCB8", 1], [1, "#DFCBA4", 1]]];
  const darkPaint = ["lin", [0, 0], [0.30, 1],
    [[0, "#96674A", 1], [0.55, "#7C5233", 1], [1, "#5B3E27", 1]]];
  for (let r = 0; r < 8; r++) {
    for (let f = 0; f < 8; f++) {
      const x = bx + f * sq, y = by + r * sq;
      cv.fill([["M", x, y], ["L", x + sq, y], ["L", x + sq, y + sq], ["L", x, y + sq], ["Z"]],
        (f + r) % 2 === 0 ? lightPaint : darkPaint);
    }
  }
  cv.fill([["M", bx, by], ["L", bx + board, by], ["L", bx + board, by + board],
    ["L", bx, by + board], ["Z"]], ["rad", [0.14, 0.08], 1.32,
    [[0, "#FFF7E4", 0.085], [0.5, "#FFF7E4", 0.02], [1, "#000000", 0.055]]]);
  cv.stroke(roundRect(bx - 1, by - 1, board + 2, board + 2, 2), "#000000", 3.2, 0.28);

  cv.gradBox = [fx, fy, fx + fw, fy + fh];
  const label = "#D8C7A6";
  for (let i = 0; i < 8; i++) {
    const f = view.orientation === "w" ? i : 7 - i;
    const labSize = Math.max(9, sq * 0.16);
    tracked(cv, bx + i * sq + sq / 2, by + board + fwp * 0.14, FILES[f],
      labSize, label, sq * 0.02, "mt", "bold", "sans", 0.62);
    const rank = view.orientation === "w" ? 8 - i : i + 1;
    tracked(cv, bx - fwp * 0.44, by + i * sq + sq / 2 + sq * 0.015, String(rank),
      labSize, label, 0, "rm", "bold", "sans", 0.62);
  }
}

function drawBoardOverlays(cv, L, view) {
  const cell = (sq) => squareRect(L, sq, view.orientation);
  const fillCell = (sq, paint, alpha = 1) => {
    const [x, y, w] = cell(sq);
    cv.fill([["M", x, y], ["L", x + w, y], ["L", x + w, y + w], ["L", x, y + w], ["Z"]],
      paint, alpha);
    return [x, y, w];
  };

  if (view.lastMove) {
    for (const sq of view.lastMove) {
      const [x, y, w] = fillCell(sq, ["solid", T.gold_hi, 0.18]);
      cv.stroke(roundRect(x + 1.2, y + 1.2, w - 2.4, w - 2.4, 4), T.gold_hi, 1.3, 0.42);
    }
  }
  if (view.checkSq != null) {
    const [x, y, w] = cell(view.checkSq);
    const k = 0.55 + 0.45 * (view.checkPulse ?? 1);
    cv.gradBox = [x, y, x + w, y + w];
    cv.fill([["M", x, y], ["L", x + w, y], ["L", x + w, y + w], ["L", x, y + w], ["Z"]],
      ["rad", [0.5, 0.48], 0.70,
        [[0, "#E2563A", 0.86 * k], [0.5, "#E2563A", 0.44 * k], [1, "#E2563A", 0]]]);
    cv.stroke(roundRect(x + 2, y + 2, w - 4, w - 4, 5), "#E0684A", 2.2,
      0.25 + 0.45 * (view.checkPulse ?? 1));
  }
  if (view.hoverSq != null && view.selected == null) fillCell(view.hoverSq, ["solid", "#FFFFFF", 0.05]);

  // touch feedback: a square flashes when a finger lands on it. iOS has no
  // Vibration API, so this is the feedback that always works.
  const fx = view.pressFx;
  if (fx && fx.sq != null && fx.k > 0.01) {
    const [x, y, w] = cell(fx.sq);
    cv.fill([["M", x, y], ["L", x + w, y], ["L", x + w, y + w], ["L", x, y + w], ["Z"]],
      ["solid", "#FFFFFF", 0.20 * fx.k]);
    cv.stroke(roundRect(x + 2.5, y + 2.5, w - 5, w - 5, 6), T.gold_hi, 2.4, 0.55 * fx.k);
  }

  if (view.selected != null) {
    const [x, y, w] = fillCell(view.selected, ["solid", T.gold_hi, 0.15]);
    cv.gradBox = [x, y, x + w, y + w];
    cv.fill([["M", x, y], ["L", x + w, y], ["L", x + w, y + w], ["L", x, y + w], ["Z"]],
      ["rad", [0.5, 0.5], 0.58,
        [[0, T.gold_hi, 0.16], [0.7, T.gold_hi, 0.05], [1, T.gold_hi, 0]]]);
    cv.stroke(roundRect(x + 2, y + 2, w - 4, w - 4, 5), "#FFF4D2", 1.4, 0.55);
    cv.stroke(roundRect(x + 2.6, y + 2.6, w - 5.2, w - 5.2, 4.6), T.gold_hi, 2.2, 0.85);
  }

  for (const mv of view.legal || []) {
    const [x, y, w] = cell(mv.to);
    const cx = x + w / 2, cy = y + w / 2;
    const target = view.state.squares[mv.to];
    if (target || mv.ep) {
      cv.stroke(ellipse(cx, cy, w * 0.345, w * 0.345), "#1A120B", 5.0, 0.28);
      cv.stroke(ellipse(cx, cy, w * 0.345, w * 0.345), "#FFF3D4", 2.4, 0.70);
    } else {
      cv.fill(ellipse(cx, cy, w * 0.105, w * 0.105), ["solid", "#1A120B", 0.26]);
      cv.fill(ellipse(cx, cy, w * 0.086, w * 0.086), ["solid", "#FFF8E6", 0.62]);
    }
  }
  if (view.promotion && view.promotion.sq != null) {
    const [x, y, w] = cell(view.promotion.sq);
    cv.stroke(roundRect(x + 3, y + 3, w - 6, w - 6, 6), T.gold_hi, 2.0, 0.85);
  }
}

function drawBoardPieces(cv, L, view) {
  const anim = view.anim;
  const moving = new Set();
  if (anim) {
    moving.add(anim.frm); moving.add(anim.to);
    if (anim.rookFrm != null) { moving.add(anim.rookFrm); moving.add(anim.rookTo); }
  }
  const canMove = !view.result && !view.thinking &&
    (view.mode !== "ai" || view.state.turn === "w");
  for (let sq = 0; sq < 64; sq++) {
    const p = view.state.squares[sq];
    if (!p || moving.has(sq)) continue;
    const [x, y, size] = piecePlacer(L, sq, view.orientation);
    const glow = (canMove && view.hoverSq === sq &&
      (p === p.toUpperCase()) === (view.state.turn === "w")) ? 1 : 0;
    drawPiece(cv, p, x, y, size, { glow });
  }
  if (!anim) return;
  const t = anim.t, ease = 1 - Math.pow(1 - t, 3);
  const [x0, y0, size] = piecePlacer(L, anim.frm, view.orientation);
  const [x1, y1] = piecePlacer(L, anim.to, view.orientation);
  const x = x0 + (x1 - x0) * ease, y = y0 + (y1 - y0) * ease;
  const lift = 16 * (1 - Math.pow(Math.abs(2 * t - 1), 1.5)) * (size / 100) * 2.6;
  drawPiece(cv, anim.letter, x, y, size, { lift });
  if (anim.rookFrm != null) {
    const [rx0, ry0, rs] = piecePlacer(L, anim.rookFrm, view.orientation);
    const [rx1, ry1] = piecePlacer(L, anim.rookTo, view.orientation);
    const rlift = 10 * (1 - Math.pow(Math.abs(2 * t - 1), 1.5)) * (rs / 100) * 2.2;
    drawPiece(cv, anim.rookLetter, rx0 + (rx1 - rx0) * ease, ry0 + (ry1 - ry0) * ease, rs,
      { lift: rlift });
  }
}

// ----------------------------------------------------------------- sidebar ----
function material(view, color) {
  let mine = 0, theirs = 0;
  for (const p of view.state.squares) {
    if (!p) continue;
    const v = VALUE[p.toUpperCase()] || 0;
    if ((p === p.toUpperCase()) === (color === "w")) mine += v; else theirs += v;
  }
  return Math.max(0, mine - theirs);
}

function button(cv, rect, label, hover, pressed) {
  const [x, y, w, h] = rect;
  let top = "#2A2120", bot = "#1A1413";
  if (pressed) { top = "#171311"; bot = "#0F0C0B"; }
  else if (hover) { top = "#342823"; bot = "#1F1815"; }
  panel(cv, [x, y, w, h], 11, top, bot, hover ? T.gold_soft : T.panel_edge);
  if (hover && !pressed) {
    cv.gradBox = [x, y, x + w, y + h];
    cv.fill([["M", x, y], ["L", x + w, y], ["L", x + w, y + h], ["L", x, y + h], ["Z"]],
      ["rad", [0.5, 1], 0.9, [[0, T.gold_hi, 0.10], [1, T.gold_hi, 0]]]);
    cv.stroke([["M", x + 12, y + h - 2], ["L", x + w - 12, y + h - 2]], T.gold_hi, 1.4, 0.55);
  }
  cv.text(x + w / 2, y + h / 2, label, 12, hover ? T.text : T.text_dim, "mm");
}

function evalBar(cv, [x, y, w, h], cp) {
  cv.rect(x, y, w, h, ["solid", "#070605", 0.55], h / 2);
  const share = 1 / (1 + Math.pow(10, -Math.max(-900, Math.min(900, cp)) / 400));
  const ww = Math.max(h * 1.2, Math.min(w - h * 1.2, w * share));
  if (cp >= 0) {
    cv.rect(x, y, ww, h, ["lin", [0, 0], [0, 1], [[0, "#F2EAD8", 0.95], [1, "#C9B894", 0.95]]], h / 2);
  } else {
    cv.rect(x + ww, y, w - ww, h, ["lin", [0, 0], [0, 1], [[0, "#3A3A40", 0.95], [1, "#17171A", 0.95]]], h / 2);
  }
  cv.stroke(roundRect(x, y, w, h, h / 2), "#000000", 1.0, 0.5);
  cv.line(x + w / 2, y - 1, x + w / 2, y + h + 1, T.gold, 1.0, 0.5);
}

// ------------------------------------------------------------- toggles ------
function drawToggle(cv, rect, kind, on) {
  if (!rect) return;
  const [x, y, w, h] = rect;
  const cx = x + w / 2, cy = y + h / 2;
  cv.rect(x, y, w, h, ["solid", "#000000", 0.30], 7);
  cv.stroke(roundRect(x + 0.5, y + 0.5, w - 1, h - 1, 7),
    on ? T.gold_soft : "#3A302A", 1, on ? 0.95 : 0.7);
  const ink = on ? T.gold_hi : T.text_faint;
  if (kind === "sound") {
    cv.fill([["M", cx - 6, cy - 3], ["L", cx - 3.2, cy - 3], ["L", cx + 0.8, cy - 6.6],
      ["L", cx + 0.8, cy + 6.6], ["L", cx - 3.2, cy + 3], ["L", cx - 6, cy + 3], ["Z"]],
      ["solid", ink, 0.95]);
    if (on) {
      cv.stroke([["M", cx + 3.6, cy - 3.6], ["C", cx + 6.4, cy - 1.8, cx + 6.4, cy + 1.8,
        cx + 3.6, cy + 3.6]], ink, 1.3, 0.9);
      cv.stroke([["M", cx + 6, cy - 6.2], ["C", cx + 9.8, cy - 3.2, cx + 9.8, cy + 3.2,
        cx + 6, cy + 6.2]], ink, 1.1, 0.55);
    } else {
      cv.line(cx + 2.4, cy - 5, cx + 8, cy + 5, ink, 1.5, 0.95);
    }
  } else {
    cv.stroke(roundRect(cx - 3.6, cy - 6, 7.2, 12, 2), ink, 1.4, 0.95);
    cv.stroke([["M", cx - 7.4, cy - 3], ["C", cx - 9.4, cy - 1, cx - 9.4, cy + 1,
      cx - 7.4, cy + 3]], ink, 1.2, on ? 0.85 : 0.45);
    cv.stroke([["M", cx + 7.4, cy - 3], ["C", cx + 9.4, cy - 1, cx + 9.4, cy + 1,
      cx + 7.4, cy + 3]], ink, 1.2, on ? 0.85 : 0.45);
  }
}

function drawToggles(cv, L, view) {
  drawToggle(cv, L.soundChip, "sound", view.soundOn !== false);
  if (L.showHaptics) drawToggle(cv, L.hapticsChip, "vibrate", view.hapticsOn !== false);
}

// --------------------------------------------------------- status wording ----
const CHECK_INK = "#ED7A5C";

/** Caption for an empty move list: name the side that is actually to move.
 *  A loaded FEN can have black to move and a composed mate has no plies at
 *  all, so a fixed "white to start" contradicted the turn card above it. */
export function noMovesNote(view) {
  if (view.result) return "No moves were played.";
  return `No moves yet — ${view.state.turn === "w" ? "white" : "black"} to start.`;
}

/** One source of truth for the headline both layouts display. */
function statusText(view) {
  const name = view.state.turn === "w" ? "White" : "Black";
  const chip = view.mode === "human" ? "2 PLAYERS"
    : (MODE_NAME[view.difficulty] || "Club").toUpperCase();
  let headline, sub, col, tag = chip;
  if (view.result) {
    return { headline: view.resultHeadline || "Game over",
             sub: view.resultDetail || view.subtitle, col: T.gold_hi, chip: null };
  }
  if (view.inCheck) {
    headline = `${name} is in check`;
    const n = view.checkReplies || 0;
    sub = `${n} legal repl${n === 1 ? "y" : "ies"} — ` +
      (view.checkAllKing ? "the king must move" : "move the king, block, or capture");
    col = CHECK_INK;
  } else if (view.thinking) {
    headline = "Thinking"; sub = "searching…"; col = T.text_dim;
  } else {
    headline = `${name} to move`;
    sub = view.subtitle || `Move ${view.state.fullmove}`;
    col = T.text;
  }
  if (view.hint) { sub = view.hint; tag = null; }
  return { headline, sub, col, chip: tag };
}

function drawSidebarStatic(cv, L, view) {
  const [sx, sy, sw] = L.sidebar;
  tracked(cv, sx + 2, sy + 2, "CHESS", 27, T.text, 5.5, "lt", "bold", "serif");
  tracked(cv, sx + 3, sy + 40, "OBSIDIAN  &  IVORY", 9.5, T.gold, 3.2, "lt");
  cv.line(sx, sy + 54, sx + sw, sy + 54, T.gold_soft, 1.0, 0.30);
  cv.line(sx, sy + 54.8, sx + sw, sy + 54.8, "#000000", 1.0, 0.40);
  const lx = sx + sw - 5, ly = sy + 54;
  cv.fill([["M", lx, ly - 3.4], ["L", lx + 3.4, ly], ["L", lx, ly + 3.4], ["L", lx - 3.4, ly], ["Z"]],
    ["solid", T.gold, 0.75]);
  panel(cv, L.turn, 14);
  const [mx, my, mw] = L.moves;
  panel(cv, [mx - 8, my - 8, mw + 16, L.moves[3] + 2], 12, "#181310", "#12100E", "#2A211B");
  panel(cv, L.diff, 11, "#171310", "#100D0C");
}

function drawSidebarDynamic(cv, L, view) {
  const [sx, sy, sw, sh] = L.sidebar;
  cv.gradBox = [sx, sy, sx + sw, sy + sh];

  const [tx, ty, tw, th] = L.turn;
  const mover = view.state.turn;
  drawPiece(cv, mover === "w" ? "K" : "k", tx + 12, ty + 11, 54, { shadow: false });

  const { headline, sub, col, chip } = statusText(view);

  let size = 16.5;
  const limit = tw - 90;
  while (size > 11.5 && cv.measure(headline, size, "bold", "sans")[0] > limit) size -= 0.5;
  cv.text(tx + 76, ty + 20, headline, size, col, "lt", "bold");
  cv.text(tx + 76, ty + 42, sub, 10.8, view.hint ? T.gold_hi : T.text_faint, "lt");
  if (chip) {
    const cw = cv.measure(chip, 8.6, "bold", "sans")[0] + 14;
    cv.rect(tx + tw - cw - 10, ty + 12, cw, 16, ["solid", T.gold, 0.14], 8);
    tracked(cv, tx + tw - cw / 2 - 10, ty + 16.5, chip, 8.6, T.gold_hi, 1.2, "mt", "bold");
  }

  const cp = view.evalCp || 0;
  evalBar(cv, [tx, ty + th + 7, tw - 44, 6], cp);
  let label = (cp >= 0 ? "+" : "−") + (Math.abs(cp) / 100).toFixed(1);
  if (Math.abs(cp) >= 9000) label = cp > 0 ? "#" : "−#";
  cv.text(tx + tw, ty + th + 4.5, label, 9.5, T.text_faint, "rt");

  const [px, py, pw] = L.players;
  let rows = [["b", py], ["w", py + 58]];
  if (view.orientation === "b") rows = [["w", py], ["b", py + 58]];
  const adv = { w: material(view, "w"), b: material(view, "b") };
  for (const [color, ry] of rows) {
    const isTurn = color === view.state.turn && !view.result;
    cv.rect(px, ry, pw, 50, ["solid", "#241C18", isTurn ? 0.85 : 0.35], 10);
    if (isTurn) cv.rect(px, ry, 2.6, 50, ["solid", T.gold, 0.9], 1.3);
    cv.text(px + 14, ry + 15, color === "w" ? "White" : "Black", 13,
      isTurn ? T.text : T.text_dim, "lt", "bold");
    const taken = color === "w" ? view.capturedWhite : view.capturedBlack;
    taken.slice(0, 8).forEach((letter, i) => {
      drawPiece(cv, letter, px + 60 + i * 15, ry + 14, 21, { shadow: false, alpha: 0.9 });
    });
    if (adv[color] > 0) cv.text(px + pw - 12, ry + 15, `+${adv[color]}`, 12, T.gold_hi, "rt", "bold");
  }

  const [mx, my, mw, mh] = L.moves;
  cv.text(mx + 2, my - 2, "MOVES", 9.5, T.text_faint, "lt");
  const moves = view.movesSan || [];
  const pairs = [];
  for (let i = 0; i < moves.length; i += 2) pairs.push([moves[i], moves[i + 1] || ""]);
  if (pairs.length) {
    const chipText = String(moves.length);
    const cw2 = cv.measure(chipText, 9, "bold", "sans")[0] + 12;
    cv.rect(mx + mw - cw2, my - 5, cw2, 15, ["solid", "#000000", 0.35], 7);
    cv.text(mx + mw - cw2 / 2, my - 3.5, chipText, 9, T.text_faint, "mt", "bold");
  }
  const listY = my + 20, rowH = 26;
  const rowsFit = Math.max(1, Math.floor((mh - 24) / rowH));
  if (!pairs.length) {
    cv.text(mx + 2, listY + 4, noMovesNote(view), 12, T.text_faint, "lt");
    [["New game", "N"], ["Undo", "U"], ["Flip board", "F"]].forEach(([lbl, key], i) => {
      const hy = listY + 42 + i * 22;
      cv.text(mx + 2, hy, lbl, 11, T.text_faint, "lt", "normal", "sans", 0.75);
      const kw = cv.measure(key, 9.5, "bold", "sans")[0] + 12;
      cv.rect(mx + mw - kw - 2, hy - 2, kw, 15, ["solid", "#FFFFFF", 0.05], 5);
      cv.text(mx + mw - kw / 2 - 2, hy + 2, key, 9.5, T.text_faint, "mt", "bold", "sans", 0.9);
    });
  } else {
    const show = pairs.slice(-rowsFit);
    const startNo = pairs.length - show.length + 1;
    show.forEach(([wmv, bmv], i) => {
      const ry = listY + i * rowH;
      const isLast = i === show.length - 1;
      if (isLast) {
        cv.rect(mx - 6, ry - 3, mw + 12, rowH - 1, ["solid", T.gold_hi, 0.10], 7);
        cv.rect(mx - 6, ry - 3, 2.4, rowH - 1, ["solid", T.gold, 0.85], 1.2);
      } else if (i % 2 === 0) {
        cv.rect(mx - 6, ry - 3, mw + 12, rowH - 1, ["solid", "#FFFFFF", 0.016], 7);
      }
      cv.text(mx + 4, ry + 3, `${startNo + i}.`, 11.5, T.text_faint, "lt");
      cv.text(mx + 32, ry + 3, wmv, 12.4, isLast ? T.text : T.text_dim, "lt",
        isLast ? "bold" : "normal");
      if (bmv) cv.text(mx + mw * 0.55, ry + 3, bmv, 12.4, isLast ? T.text : T.text_dim, "lt",
        isLast ? "bold" : "normal");
    });
  }

  for (const id of ["new", "undo", "flip"]) {
    const labels = { new: "New game", undo: "Undo", flip: "Flip" };
    button(cv, L.buttons[id], labels[id], view.hoverButton === id, view.pressedButton === id);
  }
  drawToggles(cv, L, view);

  const [dx, dy, dw, dh] = L.diff;
  const segW = dw / DIFF_LABELS.length;
  const isHuman = view.mode === "human";
  DIFF_LABELS.forEach(([key, label], i) => {
    const rx = dx + i * segW;
    const sel = key === "human" ? isHuman : (!isHuman && view.difficulty === key);
    if (sel) {
      cv.rect(rx + 3, dy + 3, segW - 6, dh - 6, ["solid", T.gold, 0.15], 8);
      cv.stroke([["M", rx + 10, dy + dh - 5], ["L", rx + segW - 10, dy + dh - 5]],
        T.gold_hi, 1.6, 0.7);
    }
    const hovered = view.hoverButton === `diff:${key}`;
    tracked(cv, rx + segW / 2, dy + dh / 2 - 6, label.toUpperCase(), 9.6,
      sel ? T.gold_hi : hovered ? T.text : T.text_faint, 1.4, "mt", sel ? "bold" : "normal");
  });
}

// ------------------------------------------------------------ phone layouts ----
function drawCompactStatic(cv, L, view) {
  panel(cv, L.topBar, 12);
  panel(cv, L.diff, 10, "#171310", "#100D0C");
  if (L.players) panel(cv, L.players, 10, "#1E1814", "#141110", "#2E241D");

}

function drawCompactDiff(cv, L, view, fs) {
  const [dx, dy, dw, dh] = L.diff;
  const segW = dw / DIFF_LABELS.length;
  const isHuman = view.mode === "human";
  DIFF_LABELS.forEach(([key, label], i) => {
    const rx = dx + i * segW;
    const sel = key === "human" ? isHuman : (!isHuman && view.difficulty === key);
    if (sel) {
      cv.rect(rx + 3, dy + 3, segW - 6, dh - 6, ["solid", T.gold, 0.16], 8);
      cv.stroke([["M", rx + 10, dy + dh - 4], ["L", rx + segW - 10, dy + dh - 4]],
        T.gold_hi, 1.6, 0.7);
    }
    const hovered = view.hoverButton === `diff:${key}`;
    tracked(cv, rx + segW / 2, dy + dh / 2 - fs(5), label.toUpperCase(), fs(9.5),
      sel ? T.gold_hi : hovered ? T.text : T.text_faint, 1.3, "mt", sel ? "bold" : "normal");
  });
}

/** Two compact player rows: name, pieces taken, material swing, turn marker. */
function drawCompactPlayers(cv, L, view, fs) {
  const [px, py, pw, ph] = L.players;
  const rowH = Math.round(ph / 2);
  let rows = [["b", py], ["w", py + rowH]];
  if (view.orientation === "b") rows = [["w", py], ["b", py + rowH]];
  const adv = { w: material(view, "w"), b: material(view, "b") };
  for (const [color, ry] of rows) {
    const isTurn = color === view.state.turn && !view.result;
    if (isTurn) {
      cv.rect(px + 1, ry + 1, pw - 2, rowH - 3, ["solid", "#241C18", 0.9], 8);
      cv.rect(px + 1, ry + 1, 2.4, rowH - 3, ["solid", T.gold, 0.9], 1.2);
    }
    cv.text(px + 10, ry + rowH * 0.26, color === "w" ? "White" : "Black", fs(11),
      isTurn ? T.text : T.text_dim, "lt", "bold");
    const taken = color === "w" ? view.capturedWhite : view.capturedBlack;
    const glyph = rowH * 0.66;
    taken.slice(0, 9).forEach((letter, i) => {
      drawPiece(cv, letter, px + 58 + i * (glyph * 0.62), ry + rowH * 0.14, glyph,
        { shadow: false, alpha: 0.9 });
    });
    if (adv[color] > 0) {
      cv.text(px + pw - 10, ry + rowH * 0.26, `+${adv[color]}`, fs(10.5),
        T.gold_hi, "rt", "bold");
    }
  }
}

function drawCompactMoves(cv, L, view, fs) {
  const [mx, my, mw, mh] = L.moves;
  const moves = view.movesSan || [];
  const rowH = Math.max(18, Math.round(fs(20)));
  const rowsFit = Math.max(1, Math.floor((mh - 14) / rowH));
  const pairs = [];
  for (let i = 0; i < moves.length; i += 2) pairs.push([moves[i], moves[i + 1] || ""]);

  // A card that grows with the game instead of a tall empty panel.
  const shown = Math.min(rowsFit, Math.max(1, pairs.length));
  const cardH = Math.min(mh, 12 + shown * rowH);
  panel(cv, [mx, my, mw, cardH], 12, "#181310", "#12100E", "#2A211B");
  const listY = my + 8;

  if (!pairs.length) {
    cv.text(mx + 10, listY + fs(3), "No moves yet", fs(11), T.text_faint, "lt");
    return;
  }
  const show = pairs.slice(-rowsFit);
  const startNo = pairs.length - show.length + 1;
  show.forEach(([wmv, bmv], i) => {
    const ry = listY + i * rowH;
    const isLast = i === show.length - 1;
    if (isLast) {
      cv.rect(mx + 1, ry - 2, mw - 2, rowH - 1, ["solid", T.gold_hi, 0.10], 6);
      cv.rect(mx + 1, ry - 2, 2.2, rowH - 1, ["solid", T.gold, 0.85], 1.1);
    }
    cv.text(mx + 10, ry + 1, `${startNo + i}.`, fs(10.5), T.text_faint, "lt");
    cv.text(mx + 10 + fs(22), ry + 1, wmv, fs(11.5), isLast ? T.text : T.text_dim, "lt",
      isLast ? "bold" : "normal");
    if (bmv) cv.text(mx + mw * 0.55, ry + 1, bmv, fs(11.5),
      isLast ? T.text : T.text_dim, "lt", isLast ? "bold" : "normal");
  });
}

function drawCompactDynamic(cv, L, view, scale) {
  const fs = (n) => Math.max(9, Math.round(n * scale));
  const [tx, ty, tw, th] = L.topBar;
  const { headline, sub, col, chip } = statusText(view);

  const icon = Math.round(th * 0.66);
  drawPiece(cv, view.state.turn === "w" ? "K" : "k", tx + 6,
    ty + (th - icon) / 2 + 1, icon, { shadow: false });

  // The sound / haptics toggles own the top-right corner of this bar (see
  // layout()): the strength chip, the eval bar and the text must stop short of
  // them or they paint straight over the speaker icon.
  const togglesW = L.showHaptics ? 70 : 42;
  const right = tx + tw - togglesW;

  const textX = tx + icon + 16;
  const barW = Math.min(78, Math.round(tw * 0.26));
  const availW = Math.max(24, right - textX - barW - 8);
  let size = fs(15);
  while (size > fs(11) && cv.measure(headline, size, "bold")[0] > availW) size -= 0.5;
  cv.text(textX, ty + th * 0.30, headline, size, col, "lt", "bold");
  const subSize = fs(9.5);
  let subText = sub || "";
  while (subText.length > 4 && cv.measure(subText, subSize)[0] > availW) {
    subText = subText.slice(0, -2);
  }
  cv.text(textX, ty + th * 0.66, subText, subSize, view.hint ? T.gold_hi : T.text_faint, "lt");

  const barBox = [right - barW - 6, ty + th - 13, barW, 5];
  evalBar(cv, barBox, view.evalCp || 0);
  L.evalBox = barBox;
  if (chip) {
    const chipSize = fs(7.6);
    const chipW = cv.measure(chip, chipSize, "bold", "sans")[0] + (chip.length - 1);
    tracked(cv, right - 4, ty + 7, chip, chipSize, T.gold_hi, 1.0, "rt", "bold");
    L.chipBox = [right - 4 - chipW, ty + 7, chipW, chipSize];
  } else {
    L.chipBox = null;
  }

  for (const id of ["new", "undo", "flip"]) {
    button(cv, L.buttons[id], L.buttons[id].label || id, view.hoverButton === id,
      view.pressedButton === id);
  }
  drawCompactDiff(cv, L, view, fs);
  drawToggles(cv, L, view);
  if (L.players) drawCompactPlayers(cv, L, view, fs);
  if (L.moves) drawCompactMoves(cv, L, view, fs);
}

function drawPromotion(cv, L, view) {
  const [bx, by, board] = L.board;
  const cw = Math.min(308, board - 12), ch = Math.round(cw * 0.376);
  const cx = bx + board / 2 - cw / 2, cy = by + board / 2 - ch / 2;
  cv.fill([["M", bx, by], ["L", bx + board, by], ["L", bx + board, by + board],
    ["L", bx, by + board], ["Z"]], ["solid", "#0A0705", 0.58]);
  cv.fill(roundRect(cx - 10, cy - 10, cw + 20, ch + 20, 22), ["solid", "#000000", 0.35]);
  panel(cv, [cx, cy, cw, ch], 16, "#241C18", "#151111", "#4A3A2C");
  tracked(cv, cx + cw / 2, cy + 13, "PROMOTE TO", 9, T.text_dim, 2.2, "mt", "bold");
  const rects = {};
  const color = view.promotion.color;
  const size = Math.round(cw * 0.185);
  const step = size + Math.round(cw * 0.045);
  const ox0 = cx + Math.round((cw - (4 * step * 1.0)) / 2) + Math.round(step * 0.1);
  "QRBN".split("").forEach((letter, i) => {
    const ox = ox0 + i * step,
          oy = cy + Math.round((ch - size) / 2) + Math.round(ch * 0.06);
    if (view.hoverButton === `promo:${letter}`) {
      cv.rect(ox - 6, oy - 5, size + 12, size + 12, ["solid", T.gold, 0.16], 11);
      cv.stroke(roundRect(ox - 6, oy - 5, size + 12, size + 12, 11), T.gold_hi, 1.2, 0.6);
    }
    drawPiece(cv, color === "w" ? letter : letter.toLowerCase(), ox, oy, size, { shadow: false });
    rects[letter] = [ox - 8, oy - 6, size + 16, size + 14];
  });
  view.promotion.rects = rects;
}

// -------------------------------------------------------------------- frame ----
export function paintApp(ctx, w, h, view, surfaceStore) {
  const dpr = window.devicePixelRatio || 1;
  ctx.save();
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  const L = layout(w, h, view.hapticsAvailable !== false);
  const key = `chrome|${w}x${h}|${view.orientation}|${L.mode}|${L.showHaptics}`;
  let chrome = surfaceStore.get(key);
  if (!chrome) {
    chrome = newSurface(w, h);
    drawBackdrop(chrome.cv, w, h, L);
    drawBoardStatic(chrome.cv, L, view);
    if (L.compact) drawCompactStatic(chrome.cv, L, view);
    else drawSidebarStatic(chrome.cv, L, view);
    surfaceStore.set(key, chrome);
  }
  ctx.drawImage(chrome.canvas, 0, 0, w, h);

  const cv = new Canvas2D(ctx, w, h);
  cv._sprites = view._sprites || (view._sprites = new Map());
  drawBoardOverlays(cv, L, view);
  drawBoardPieces(cv, L, view);
  if (L.compact) {
    const scale = Math.max(0.72, Math.min(1.15, L.sq / 58));
    drawCompactDynamic(cv, L, view, scale);
  } else {
    drawSidebarDynamic(cv, L, view);
  }
  if (view.promotion) drawPromotion(cv, L, view);
  ctx.restore();
  return L;
}
