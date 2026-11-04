// Canvas 2D backend — the browser twin of cairo_backend.py / canvas.py.
// Consumes the artwork exported from art.py so the pieces cannot drift.
import { ART } from "./art-data.js";

const T = ART.theme;
const LIGHT_BOX = ART.lightBox;
const BODY_DIR = [[0.24, 0.02], [0.76, 1.0]];
export const PAD = 28, SQ_MIN = 44;
const PAD_FRAC = 0.15;

export const FONT_SANS = "'Cantarell','Inter','Ubuntu','DejaVu Sans',system-ui,sans-serif";
export const FONT_SERIF = "'Cormorant Garamond',Georgia,'DejaVu Serif',serif";

// ---------------------------------------------------------------- colour ----
// Accepts #rgb, #rrggbb, #rrggbbaa, rgb()/rgba() and a few CSS names, because
// gradient stop colours arrive through shade() as well as straight from the
// exported palette. Returns [r, g, b, a].
const NAMED = { white: [255, 255, 255, 1], black: [0, 0, 0, 1], red: [255, 0, 0, 1],
  green: [0, 128, 0, 1], blue: [0, 0, 255, 1], transparent: [0, 0, 0, 0] };

function parseColor(value) {
  if (Array.isArray(value)) return value;
  const s = String(value).trim();
  if (s[0] === "#") {
    const h = s.slice(1);
    if (h.length === 3) {
      return [parseInt(h[0] + h[0], 16), parseInt(h[1] + h[1], 16),
              parseInt(h[2] + h[2], 16), 1];
    }
    if (h.length === 6 || h.length === 8) {
      return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16),
              parseInt(h.slice(4, 6), 16),
              h.length === 8 ? parseInt(h.slice(6, 8), 16) / 255 : 1];
    }
  }
  const m = s.match(/^rgba?\(([^)]+)\)$/i);
  if (m) {
    const parts = m[1].split(",").map((v) => parseFloat(v));
    return [parts[0] | 0, parts[1] | 0, parts[2] | 0,
            parts.length > 3 ? parts[3] : 1];
  }
  if (NAMED[s.toLowerCase()]) return NAMED[s.toLowerCase()];
  throw new Error("unparseable colour: " + s);
}

const clamp255 = (v) => Math.max(0, Math.min(255, Math.round(v)));
const hex2 = (v) => clamp255(v).toString(16).padStart(2, "0");

function shade(hex, f) {
  const [r, g, b, a] = parseColor(hex);
  return "#" + hex2(r * f) + hex2(g * f) + hex2(b * f) + (a < 1 ? hex2(a * 255) : "");
}
function rgba(hex, a) {
  const [r, g, b, base] = parseColor(hex);
  return `rgba(${clamp255(r)},${clamp255(g)},${clamp255(b)},` +
    `${Math.max(0, Math.min(1, a * base))})`;
}

// ------------------------------------------------------------ gradients ----
function bodyStops(key, palette) {
  const pal = ART.palettes[palette];
  const factor = key === "body" ? 1.0 : key === "body_lit" ? 1.1 : key === "dark" ? 0.72
    : (pal.slot_factor ?? 0.34);
  return pal.body.map(([t, c]) => [t, shade(c, factor), 1]);
}

function resolvePaint(paint, palette) {
  const kind = paint[0];
  if (["body", "body_lit", "dark", "slot"].includes(kind)) {
    return { kind: "lin", a: BODY_DIR[0], b: BODY_DIR[1], stops: bodyStops(kind, palette) };
  }
  const pal = ART.palettes[palette];
  if (kind === "sheen") {
    const s = pal.sheen;
    return { kind: "rad", c: [0.30, 0.06], r: 0.86, f: [0.30, 0.06], stops: [
      [0, pal.spec, s], [0.30, pal.spec, s * 0.55], [0.62, pal.spec, s * 0.16], [1, pal.spec, 0]] };
  }
  if (kind === "spec") {
    const s = pal.sheen;
    return { kind: "rad", c: [0.37, 0.14], r: 0.30, f: [0.37, 0.14], stops: [
      [0, pal.spec, s * 1.15], [0.40, pal.spec, s * 0.35], [1, pal.spec, 0]] };
  }
  if (kind === "ao") {
    return { kind: "rad", c: [0.74, 0.90], r: 0.72, f: [0.74, 0.90], stops: [
      [0, "#000000", 0.34], [0.50, "#000000", 0.14], [1, "#000000", 0]] };
  }
  if (kind === "shadow") {
    return { kind: "rad", c: [0.50, 0.952], r: 0.42, f: [0.50, 0.952], stops: [
      [0, "#1A1108", 0.46], [0.45, "#1A1108", 0.22], [1, "#1A1108", 0]] };
  }
  if (kind === "solid") return { kind: "solid", color: paint[1], alpha: paint[2] ?? 1 };
  if (kind === "lin") return { kind: "lin", a: paint[1], b: paint[2], stops: paint[3] };
  if (kind === "rad") return { kind: "rad", c: paint[1], r: paint[2], stops: paint[3], f: paint[4] ?? paint[1] };
  throw new Error("unknown paint " + JSON.stringify(paint));
}

// ------------------------------------------------------------------ canvas ----
export class Canvas2D {
  constructor(ctx, width, height) {
    this.ctx = ctx;
    this.width = width;
    this.height = height;
    this.gradBox = [0, 0, width, height];
    this.palette = "white";
    this.sprites = new Map();
    this.scale = window.devicePixelRatio || 1;
  }

  _makeGradient(spec, alpha) {
    const gb = this.gradBox, w = gb[2] - gb[0], h = gb[3] - gb[1];
    let grad;
    if (spec.kind === "lin") {
      const [ax, ay] = spec.a, [bx, by] = spec.b;
      grad = this.ctx.createLinearGradient(gb[0] + ax * w, gb[1] + ay * h,
                                           gb[0] + bx * w, gb[1] + by * h);
    } else {
      const [cx, cy] = spec.c, [fx, fy] = spec.f || spec.c;
      grad = this.ctx.createRadialGradient(
        gb[0] + fx * w, gb[1] + fy * h, 0,
        gb[0] + cx * w, gb[1] + cy * h, Math.max(0.01, spec.r * Math.max(w, h)));
    }
    for (const [t, color, a] of spec.stops) {
      grad.addColorStop(Math.max(0, Math.min(1, t)), rgba(color, a * alpha));
    }
    return grad;
  }

  _path(cmds) {
    const ctx = this.ctx;
    ctx.beginPath();
    for (const c of cmds) {
      switch (c[0]) {
        case "M": ctx.moveTo(c[1], c[2]); break;
        case "L": ctx.lineTo(c[1], c[2]); break;
        case "C": ctx.bezierCurveTo(c[1], c[2], c[3], c[4], c[5], c[6]); break;
        case "Z": ctx.closePath(); break;
      }
    }
  }

  fill(cmds, paint, alpha = 1) {
    if (alpha <= 0.002) return;
    this._path(cmds);
    const spec = resolvePaint(paint, this.palette);
    this.ctx.fillStyle = spec.kind === "solid"
      ? rgba(spec.color, (spec.alpha ?? 1) * alpha)
      : this._makeGradient(spec, alpha);
    this.ctx.fill();
  }

  stroke(cmds, color, width, alpha = 1) {
    if (alpha <= 0.002 || width <= 0) return;
    this._path(cmds);
    this.ctx.strokeStyle = rgba(color, alpha);
    this.ctx.lineWidth = width;
    this.ctx.lineJoin = "round";
    this.ctx.lineCap = "round";
    this.ctx.stroke();
  }

  clip(cmds) { this._path(cmds); this.ctx.clip(); }
  save() { this.ctx.save(); }
  restore() { this.ctx.restore(); }

  rect(x, y, w, h, paint, radius = 0, alpha = 1) {
    this.fill(roundRect(x, y, w, h, radius), paint, alpha);
  }

  line(x0, y0, x1, y1, color, width = 1, alpha = 1) {
    this.stroke([["M", x0, y0], ["L", x1, y1]], color, width, alpha);
  }

  // ---- text ----------------------------------------------------------------
  _font(size, weight, family) {
    const fam = family === "serif" ? FONT_SERIF : family === "mono" ? "monospace" : FONT_SANS;
    return `${weight === "bold" ? "700" : "400"} ${size}px ${fam}`;
  }

  measure(text, size, weight = "normal", family = "sans") {
    const ctx = this.ctx;
    const prev = ctx.font;
    ctx.font = this._font(size, weight, family);
    const m = ctx.measureText(text || " ");
    ctx.font = prev;
    const width = m.width;
    let height = size * 0.72;
    if (m.actualBoundingBoxAscent != null) {
      height = m.actualBoundingBoxAscent + m.actualBoundingBoxDescent;
    }
    return [width, height];
  }

  text(x, y, str, size, color, anchor = "lt", weight = "normal", family = "sans", alpha = 1) {
    if (!str || alpha <= 0.002) return;
    const ctx = this.ctx;
    ctx.font = this._font(size, weight, family);
    ctx.textBaseline = "alphabetic";
    ctx.fillStyle = rgba(color, alpha);
    const m = ctx.measureText(str);
    const w = m.width;
    let dx = 0;
    if (anchor[0] === "m") dx = -w / 2;
    else if (anchor[0] === "r") dx = -w;
    let dy = 0;
    if (anchor[1] === "t") dy = m.actualBoundingBoxAscent || size * 0.72;
    else if (anchor[1] === "m") dy = ((m.actualBoundingBoxAscent || size * 0.72) -
      (m.actualBoundingBoxDescent || size * 0.28)) / 2;
    ctx.fillText(str, x + dx, y + dy);
  }
}

export function roundRect(x, y, w, h, r) {
  if (!r) return [["M", x, y], ["L", x + w, y], ["L", x + w, y + h], ["L", x, y + h], ["Z"]];
  const rr = Math.min(r, w / 2, h / 2);
  return [["M", x + rr, y], ["L", x + w - rr, y],
    ["C", x + w - rr * 0.45, y, x + w, y + rr * 0.45, x + w, y + rr],
    ["L", x + w, y + h - rr],
    ["C", x + w, y + h - rr * 0.45, x + w - rr * 0.45, y + h, x + w - rr, y + h],
    ["L", x + rr, y + h],
    ["C", x + rr * 0.45, y + h, x, y + h - rr * 0.45, x, y + h - rr],
    ["L", x, y + rr],
    ["C", x, y + rr * 0.45, x + rr * 0.45, y, x + rr, y], ["Z"]];
}

export const ellipse = (cx, cy, rx, ry) => {
  const k = 0.5522847498307936, kx = rx * k, ky = ry * k;
  return [["M", cx - rx, cy],
    ["C", cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry],
    ["C", cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy],
    ["C", cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry],
    ["C", cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy], ["Z"]];
};

export const trackedWidth = (cv, str, size, tracking, weight, family) =>
  str.split("").reduce((sum, ch) => sum + cv.measure(ch, size, weight, family)[0], 0) +
  tracking * Math.max(0, str.length - 1);

export function tracked(cv, x, y, str, size, color, tracking = 0, anchor = "lt",
                        weight = "normal", family = "sans", alpha = 1) {
  if (!str) return 0;
  const widths = str.split("").map((ch) => cv.measure(ch, size, weight, family)[0]);
  const total = widths.reduce((a, b) => a + b, 0) + tracking * (str.length - 1);
  let cx = x;
  if (anchor[0] === "m") cx -= total / 2;
  else if (anchor[0] === "r") cx -= total;
  widths.forEach((w, i) => {
    if (str[i] !== " ") cv.text(cx, y, str[i], size, color, "l" + anchor[1], weight, family, alpha);
    cx += w + tracking;
  });
  return total;
}

// ------------------------------------------------------------------ pieces ----
function paintShadow(cv, x, y, size, lift, alpha) {
  const s = size / 100;
  const h = Math.min(1, Math.abs(lift) / (size * 0.45));
  const sag = 1 - h, grow = 1 + 0.35 * h;
  const tf = (px, py) => [x + px * s, y + py * s];
  cv.gradBox = [x, y, x + size, y + size];
  const mapped = (cmds) => cmds.map((c) => c[0] === "Z" ? ["Z"]
    : [c[0], ...c.slice(1).reduce((acc, v, i) => {
        if (i % 2 === 0) { const p = tf(v, c[i + 2]); acc.push(p[0], p[1]); }
        return acc;
      }, [])]);
  cv.fill(mapped(ellipse(50, 97.4, 28 * grow, 7.4 * grow)), ["shadow"], alpha * sag * 0.34);
  cv.fill(mapped(ellipse(50, 96.8, 19.5 * grow, 4.8 * grow)), ["shadow"], alpha * sag * 0.55);
}

function paintGlow(cv, x, y, size, lift, glow) {
  const s = size / 100;
  const tf = (px, py) => [x + px * s, y + py * s - lift];
  cv.gradBox = [x, y, x + size, y + size];
  const cmds = ellipse(50, 54, 44, 50).map((c) => c[0] === "Z" ? ["Z"]
    : [c[0], ...c.slice(1).reduce((acc, v, i) => {
        if (i % 2 === 0) { const p = tf(v, c[i + 2]); acc.push(p[0], p[1]); }
        return acc;
      }, [])]);
  cv.fill(cmds, ["rad", [0.5, 0.54], 0.50,
    [[0, T.gold_hi, 0.26 * glow], [0.6, T.gold_hi, 0.09 * glow], [1, T.gold_hi, 0]]]);
}

function paintBody(cv, letter, x, y, size, lift, alpha) {
  const s = size / 100;
  const palName = letter === letter.toUpperCase() ? "white" : "black";
  const pal = ART.palettes[palName];
  cv.palette = palName;
  const tf = (c) => c[0] === "Z" ? ["Z"]
    : [c[0], ...c.slice(1).reduce((acc, v, i) => {
        if (i % 2 === 0) acc.push(x + v * s, y + c[i + 2] * s - lift);
        return acc;
      }, [])];
  const union = [];
  cv.gradBox = [x, y - lift, x + size, y - lift + size];
  for (const part of ART.pieces[letter.toUpperCase()]) {
    const cmds = part.cmds.map(tf);
    union.push(...cmds);
    if (part.paint) cv.fill(cmds, part.paint, (part.alpha ?? 1) * alpha);
    if (part.stroke) {
      const [key, w] = part.stroke;
      const color = key === "edge" ? pal.edge : pal.slot_stroke;
      cv.stroke(cmds, color, Math.max(0.6, w * s), (key === "edge" ? 0.8 : 0.6) * alpha);
    }
  }
  cv.save();
  cv.clip(union);
  const box = [["M", x, y - lift], ["L", x + size, y - lift],
    ["L", x + size, y - lift + size], ["L", x, y - lift + size], ["Z"]];
  cv.fill(box, ["sheen"], alpha);
  cv.fill(box, ["spec"], alpha);
  cv.fill(box, ["ao"], alpha);
  cv.restore();
}

/** Static pieces are baked into an offscreen canvas: one drawImage per frame. */
function pieceSprite(letter, size, shadow) {
  const key = `${letter}|${size.toFixed(1)}|${shadow ? 1 : 0}`;
  const pad = size * PAD_FRAC;
  const dim = size + 2 * pad;
  const px = Math.ceil(dim * (window.devicePixelRatio || 1));
  if (this._sprites?.has(key)) return this._sprites.get(key);
  const canvas = document.createElement("canvas");
  canvas.width = px;
  canvas.height = px;
  const ctx = canvas.getContext("2d");
  const scale = px / dim;
  ctx.scale(scale, scale);
  const cv = new Canvas2D(ctx, dim, dim);
  if (shadow) paintShadow(cv, pad, pad, size, 0, 1);
  paintBody(cv, letter, pad, pad, size, 0, 1);
  const sprite = { canvas, pad, dim };
  if (this._sprites) this._sprites.set(key, sprite);
  return sprite;
}

export function drawPiece(cv, letter, x, y, size, opts = {}) {
  const { lift = 0, alpha = 1, shadow = true, glow = 0 } = opts;
  if (alpha <= 0.004) return;
  if (glow > 0) paintGlow(cv, x, y, size, lift, glow);
  if (Math.abs(lift) < 0.01) {
    const sprite = pieceSprite.call(cv, letter, size, shadow);
    cv.ctx.save();
    cv.ctx.globalAlpha = alpha;
    cv.ctx.drawImage(sprite.canvas, x - sprite.pad, y - sprite.pad, sprite.dim, sprite.dim);
    cv.ctx.restore();
    return;
  }
  if (shadow) paintShadow(cv, x, y, size, lift, alpha);
  paintBody(cv, letter, x, y, size, lift, alpha);
}
