// 3D board renderer — Three.js scene, sculpted pieces, studio lighting and
// the input rig (orbit / zoom / drag & drop). The game controller in app.js
// owns the rules; this module owns everything you can see and touch.
import * as THREE from "three";
import { GLTFLoader } from "./vendor/loaders/GLTFLoader.js";
import { RoomEnvironment } from "./vendor/environments/RoomEnvironment.js";
import {
  buildHoliday, starMesh, xmasBoardTexture, xmasFrameTexture, xmasTableTexture,
} from "./christmas3d.js";

const SQ = 1.0;                    // board square size in world units
const BOARD = SQ * 8;
const PIECE_ASSETS = "assets/pieces.glb";
const PIECE_SCALE = 1.45;          // Blender profiles -> real-set proportions
const KINDS = ["P", "N", "B", "R", "Q", "K"];

// Camera framing per theme.  The Christmas scene needs a little more room so
// the snowy forest, presents and fairy lights are visible around the board.
const THEME_VIEW = {
  classic: { radius: 12.2, phi: 0.88 },
  christmas: { radius: 15.2, phi: 0.86 },
};
const THEME_SCENE = {
  classic: { bg: "#0B0908", fogNear: 22, fogFar: 46 },
  christmas: { bg: "#031120", fogNear: 28, fogFar: 70 },
};

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const easeInOutCubic = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const easeOutBack = (t) => {
  const c1 = 1.20158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
};

// square index (chess.js convention: 0 = a8 … 63 = h1) -> world position
function squareToWorld(sq, y = 0) {
  const file = sq & 7;             // 0 = a-file
  const rank = sq >> 3;            // 0 = rank 8 (far side for white)
  return new THREE.Vector3((file - 3.5) * SQ, y, (rank - 3.5) * SQ);
}
function worldToSquare(x, z) {
  const file = Math.floor(x / SQ + 4);
  const rank = Math.floor(z / SQ + 4);
  if (file < 0 || file > 7 || rank < 0 || rank > 7) return null;
  return rank * 8 + file;
}

// ------------------------------------------------------------- textures ----
function canvasTexture(size, draw) {
  const c = document.createElement("canvas");
  c.width = c.height = size;
  draw(c.getContext("2d"), size);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

/** Deterministic pseudo-random so the wood grain never shimmers between loads. */
function mulberry(seed) {
  return () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function grain(ctx, size, count, rng, alpha, hue) {
  ctx.save();
  ctx.globalAlpha = alpha;
  for (let i = 0; i < count; i++) {
    const y = rng() * size;
    const w = 0.6 + rng() * 2.2;
    ctx.strokeStyle = hue.replace("$A", String(0.25 + rng() * 0.5));
    ctx.lineWidth = w;
    ctx.beginPath();
    ctx.moveTo(0, y);
    for (let x = 0; x <= size; x += size / 8) {
      ctx.lineTo(x, y + Math.sin(x * 0.01 + i) * (2 + rng() * 5));
    }
    ctx.stroke();
  }
  ctx.restore();
}

function boardTexture() {
  return canvasTexture(2048, (ctx, size) => {
    const cell = size / 8;
    const rng = mulberry(20261208);
    for (let r = 0; r < 8; r++) {
      for (let f = 0; f < 8; f++) {
        const light = (f + r) % 2 === 0;      // a8 (top-left) is light
        const x = f * cell, y = r * cell;
        const g = ctx.createLinearGradient(x, y, x + cell, y + cell);
        if (light) { g.addColorStop(0, "#F7EBD1"); g.addColorStop(1, "#E2CDA4"); }
        else { g.addColorStop(0, "#8C6243"); g.addColorStop(1, "#63432C"); }
        ctx.fillStyle = g;
        ctx.fillRect(x, y, cell, cell);
        // per-square grain, faint
        ctx.save();
        ctx.beginPath();
        ctx.rect(x, y, cell, cell);
        ctx.clip();
        grain(ctx, cell * 2, 26, rng, light ? 0.05 : 0.08,
          light ? "rgba(120,90,50,$A)" : "rgba(40,22,10,$A)");
        ctx.restore();
        // soft inner shading toward the square edges
        const sh = ctx.createRadialGradient(x + cell / 2, y + cell / 2, cell * 0.2,
          x + cell / 2, y + cell / 2, cell * 0.75);
        sh.addColorStop(0, "rgba(0,0,0,0)");
        sh.addColorStop(1, "rgba(0,0,0,0.10)");
        ctx.fillStyle = sh;
        ctx.fillRect(x, y, cell, cell);
      }
    }
    // hairline seams between squares
    ctx.strokeStyle = "rgba(20,12,6,0.35)";
    ctx.lineWidth = 2;
    for (let i = 1; i < 8; i++) {
      ctx.beginPath(); ctx.moveTo(i * cell, 0); ctx.lineTo(i * cell, size); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, i * cell); ctx.lineTo(size, i * cell); ctx.stroke();
    }
    // thin gold inlay just inside the playing surface
    ctx.strokeStyle = "rgba(201,162,39,0.55)";
    ctx.lineWidth = 6;
    ctx.strokeRect(cell * 0.06, cell * 0.06, size - cell * 0.12, size - cell * 0.12);
  });
}

function frameTexture() {
  return canvasTexture(1024, (ctx, size) => {
    const g = ctx.createLinearGradient(0, 0, size, size);
    g.addColorStop(0, "#3A2A1E");
    g.addColorStop(0.5, "#241a12");
    g.addColorStop(1, "#171009");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
    const rng = mulberry(777);
    grain(ctx, size, 90, rng, 0.10, "rgba(90,60,35,$A)");
    grain(ctx, size, 40, rng, 0.08, "rgba(10,6,3,$A)");
  });
}

function tableTexture() {
  return canvasTexture(1024, (ctx, size) => {
    const g = ctx.createRadialGradient(size / 2, size / 2, size * 0.05,
      size / 2, size / 2, size * 0.72);
    g.addColorStop(0, "#221a14");
    g.addColorStop(0.55, "#151009");
    g.addColorStop(1, "#070505");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
    const rng = mulberry(4242);
    grain(ctx, size, 60, rng, 0.05, "rgba(70,50,30,$A)");
  });
}

/** Soft radial glow used for hover / selection / check markers. */
function glowTexture(inner = "rgba(255,255,255,0.9)", outer = "rgba(255,255,255,0)") {
  return canvasTexture(256, (ctx, size) => {
    const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    g.addColorStop(0, inner);
    g.addColorStop(0.55, inner.replace("0.9", "0.35"));
    g.addColorStop(1, outer);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
  });
}

// ------------------------------------------------------------ camera rig ----
class OrbitRig {
  constructor() {
    this.target = new THREE.Vector3(0, 0.32, 0);
    this.theta = 0; this.phi = 0.88; this.radius = 12.2;
    this.tTheta = 0; this.tPhi = 0.88; this.tRadius = 12.2;
    this.defaultPhi = 0.88; this.defaultRadius = 12.2;
    this.minPhi = 0.30; this.maxPhi = 1.42;
    this.minRadius = 6.5; this.maxRadius = 24;
  }
  /** New framing for the active theme.  Optionally jump there immediately. */
  setDefaults(radius, phi, jump = false) {
    this.defaultRadius = radius; this.defaultPhi = phi;
    this.tRadius = radius; this.tPhi = phi;
    if (jump) { this.radius = radius; this.phi = phi; }
  }
  orbit(dx, dy) {
    this.tTheta -= dx * 0.0052;
    this.tPhi = clamp(this.tPhi - dy * 0.0052, this.minPhi, this.maxPhi);
  }
  zoom(delta) {
    this.tRadius = clamp(this.tRadius * Math.exp(delta * 0.0011),
      this.minRadius, this.maxRadius);
  }
  flip() { this.tTheta += Math.PI; }
  reset() {
    // nearest equivalent angle so the camera does not unwind a full circle
    const twoPi = Math.PI * 2;
    const cur = ((this.tTheta % twoPi) + twoPi) % twoPi;
    this.tTheta += (cur < Math.PI ? -cur : twoPi - cur);
    this.tPhi = this.defaultPhi; this.tRadius = this.defaultRadius;
  }
  update(camera, dt) {
    const k = 1 - Math.exp(-dt * 9);
    this.theta += (this.tTheta - this.theta) * k;
    this.phi += (this.tPhi - this.phi) * k;
    this.radius += (this.tRadius - this.radius) * k;
    const sp = Math.sin(this.phi);
    camera.position.set(
      this.target.x + this.radius * sp * Math.sin(this.theta),
      this.target.y + this.radius * Math.cos(this.phi),
      this.target.z + this.radius * sp * Math.cos(this.theta),
    );
    camera.lookAt(this.target);
  }
}

// ------------------------------------------------------------- the scene ----
export class Chess3D {
  /**
   * hooks:
   *   onPick(sq)          — click/tap on a square
   *   onDragStart(sq)     — drag of a movable piece began
   *   onDragOver(sq|null) — square under the dragged piece
   *   onDrop(sq|null)     — drag ended over a square (or off-board)
   *   onHover(sq|null)    — pointer hovering a square (desktop)
   */
  constructor(canvas, hooks = {}, options = {}) {
    this.canvas = canvas;
    this.hooks = hooks;
    this.theme = options.theme === "classic" ? "classic" : "christmas";
    this.rig = new OrbitRig();
    this._textureCache = {};
    this.pieces = new Map();          // sq -> { mesh, letter, color }
    this.pool = new Map();            // "Qw" -> [mesh]
    this.tweens = [];
    this.dragging = null;             // { sq, mesh, origin }
    this.checkSq = null;
    this.selectedSq = null;
    this.hoverSq = null;
    this.clock = new THREE.Clock();
    this._pointers = new Map();       // pointerId -> {x, y, role}
    this._pinchDist = 0;
    this.frameCount = 0;

    this.renderer = new THREE.WebGLRenderer({
      canvas, antialias: true, preserveDrawingBuffer: true,
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.06;

    const sceneCfg = THEME_SCENE[this.theme];
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(sceneCfg.bg);
    this.scene.fog = new THREE.Fog(sceneCfg.bg, sceneCfg.fogNear, sceneCfg.fogFar);

    this.camera = new THREE.PerspectiveCamera(40, 1, 0.1, 120);

    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(this.renderer), 0.04).texture;
    pmrem.dispose();

    this._buildLights();
    this._buildBoard();
    this._buildMarkers();
    this._buildMaterials();
    this._buildHoliday();
    this._bindInput();
    this.setTheme(this.theme, { initial: true });

    this._loadPieces();
    this.resize();
    this._loop = this._loop.bind(this);
    requestAnimationFrame(this._loop);
  }

  // ---- construction -------------------------------------------------------
  /** Per-theme board textures, generated lazily and swapped on theme changes. */
  _getTextures(theme) {
    if (!this._textureCache[theme]) {
      const xmas = theme === "christmas";
      this._textureCache[theme] = {
        board: xmas ? xmasBoardTexture() : boardTexture(),
        frame: xmas ? xmasFrameTexture() : frameTexture(),
        table: xmas ? xmasTableTexture() : tableTexture(),
      };
    }
    return this._textureCache[theme];
  }

  _buildHoliday() {
    this.holiday = buildHoliday();
    this.scene.add(this.holiday.group);
  }

  /**
   * Switch between the original studio scene and the Christmas Edition.
   * Textures, lights, backdrop, camera framing, marker colours and every
   * piece's festive accessories are updated together.
   */
  setTheme(theme, { initial = false } = {}) {
    const next = theme === "classic" ? "classic" : "christmas";
    this.theme = next;
    const xmas = next === "christmas";
    const tex = this._getTextures(next);

    if (this.surface) {
      this.surface.material.map = tex.board;
      this.surface.material.needsUpdate = true;
    }
    if (this.frameMesh) {
      this.frameMesh.material.map = tex.frame;
      this.frameMesh.material.needsUpdate = true;
    }
    if (this.table) {
      this.table.material.map = tex.table;
      this.table.material.color.set(xmas ? 0x98B3CA : 0xffffff);
      this.table.material.needsUpdate = true;
    }

    const cfg = THEME_SCENE[next];
    this.renderer.toneMappingExposure = xmas ? 0.92 : 1.06;
    this.scene.background.set(cfg.bg);
    this.scene.fog.color.set(cfg.bg);
    this.scene.fog.near = cfg.fogNear;
    this.scene.fog.far = cfg.fogFar;

    this._applyLights(xmas);
    if (this.holiday) this.holiday.group.visible = xmas;
    this.rig.setDefaults(THEME_VIEW[next].radius, THEME_VIEW[next].phi, initial);

    if (this.matIvory) this.matIvory.color.set(xmas ? 0xEFE5D2 : 0xEFE0BE);
    if (this.matObsidian) this.matObsidian.color.set(xmas ? 0x1C2521 : 0x201611);

    if (this.dotMat) {
      this.dotMat.color.set(xmas ? 0x9BE7C0 : 0x9fc46a);
      this.ringMat.color.set(xmas ? 0xFFD166 : 0xEBCF82);
      this.lastMarks.forEach((m) => m.material.color.set(xmas ? 0xFFE39A : 0xEBCF82));
    }
    this._syncHolidayPieces();
  }

  _applyLights(xmas) {
    this.keyLight.color.set(xmas ? 0xfff1dc : 0xfff2dd);
    this.keyLight.intensity = xmas ? 1.95 : 2.6;
    this.fillLight.color.set(xmas ? 0x93b9ff : 0xbfd4ff);
    this.fillLight.intensity = xmas ? 0.55 : 0.55;
    this.rimLight.color.set(xmas ? 0xffc27a : 0xffd9a0);
    this.rimLight.intensity = xmas ? 0.85 : 0.95;
    this.hemiLight.color.set(xmas ? 0x9bb7d8 : 0x8a7a66);
    this.hemiLight.groundColor.set(xmas ? 0x1d2c38 : 0x120d0a);
    this.hemiLight.intensity = xmas ? 0.42 : 0.5;
  }

  _syncHolidayPieces() {
    const show = this.theme === "christmas";
    for (const [, entry] of this.pieces) {
      const h = entry.mesh.userData.holiday;
      if (h) h.visible = show;
    }
    for (const list of this.pool.values()) {
      for (const mesh of list) {
        const h = mesh.userData.holiday;
        if (h) h.visible = show;
      }
    }
  }

  _buildLights() {
    const key = new THREE.DirectionalLight(0xfff2dd, 2.6);
    key.position.set(7, 11, 6);
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    key.shadow.camera.left = -8; key.shadow.camera.right = 8;
    key.shadow.camera.top = 8; key.shadow.camera.bottom = -8;
    key.shadow.camera.near = 2; key.shadow.camera.far = 32;
    key.shadow.bias = -0.0004;
    key.shadow.radius = 5;
    this.scene.add(key);
    this.keyLight = key;

    const fill = new THREE.DirectionalLight(0xbfd4ff, 0.55);
    fill.position.set(-6, 5, -5);
    this.scene.add(fill);
    this.fillLight = fill;

    const rim = new THREE.DirectionalLight(0xffd9a0, 0.95);
    rim.position.set(0, 5, -9);
    this.scene.add(rim);
    this.rimLight = rim;

    const hemi = new THREE.HemisphereLight(0x8a7a66, 0x120d0a, 0.5);
    this.scene.add(hemi);
    this.hemiLight = hemi;
  }

  _buildBoard() {
    const tex = this._getTextures(this.theme);
    // playing surface
    const surf = new THREE.Mesh(
      new THREE.PlaneGeometry(BOARD, BOARD),
      new THREE.MeshStandardMaterial({
        map: tex.board, roughness: 0.55, metalness: 0.0,
        envMapIntensity: 0.35,
      }),
    );
    surf.rotation.x = -Math.PI / 2;
    surf.receiveShadow = true;
    surf.name = "surface";
    this.scene.add(surf);
    this.surface = surf;

    // frame: rounded slab with a square hole
    const outer = 4.9, inner = 4.06, rad = 0.55;
    const shape = new THREE.Shape();
    shape.moveTo(-outer + rad, -outer);
    shape.lineTo(outer - rad, -outer);
    shape.quadraticCurveTo(outer, -outer, outer, -outer + rad);
    shape.lineTo(outer, outer - rad);
    shape.quadraticCurveTo(outer, outer, outer - rad, outer);
    shape.lineTo(-outer + rad, outer);
    shape.quadraticCurveTo(-outer, outer, -outer, outer - rad);
    shape.lineTo(-outer, -outer + rad);
    shape.quadraticCurveTo(-outer, -outer, -outer + rad, -outer);
    const hole = new THREE.Path();
    const ir = 0.14;
    hole.moveTo(-inner + ir, -inner);
    hole.lineTo(inner - ir, -inner);
    hole.quadraticCurveTo(inner, -inner, inner, -inner + ir);
    hole.lineTo(inner, inner - ir);
    hole.quadraticCurveTo(inner, inner, inner - ir, inner);
    hole.lineTo(-inner + ir, inner);
    hole.quadraticCurveTo(-inner, inner, -inner, inner - ir);
    hole.lineTo(-inner, -inner + ir);
    hole.quadraticCurveTo(-inner, -inner, -inner + ir, -inner);
    shape.holes.push(hole);
    const frame = new THREE.Mesh(
      new THREE.ExtrudeGeometry(shape, {
        depth: 0.22, bevelEnabled: true, bevelThickness: 0.07,
        bevelSize: 0.07, bevelSegments: 3, curveSegments: 12,
      }),
      new THREE.MeshPhysicalMaterial({
        map: tex.frame, roughness: 0.42, metalness: 0.05,
        clearcoat: 0.5, clearcoatRoughness: 0.3, envMapIntensity: 0.6,
      }),
    );
    frame.rotation.x = -Math.PI / 2;
    frame.position.y = 0.075;         // top of the bevel sits just above the squares
    frame.castShadow = true;
    frame.receiveShadow = true;
    this.scene.add(frame);
    this.frameMesh = frame;

    // table / snowfield
    const table = new THREE.Mesh(
      new THREE.PlaneGeometry(60, 60),
      new THREE.MeshStandardMaterial({
        map: tex.table, roughness: 0.92, metalness: 0,
      }),
    );
    table.rotation.x = -Math.PI / 2;
    table.position.y = -0.30;
    table.receiveShadow = true;
    this.scene.add(table);
    this.table = table;
  }

  _buildMarkers() {
    const mk = (color, opacity, size, y) => {
      const mat = new THREE.MeshBasicMaterial({
        map: glowTexture(), color, transparent: true, opacity,
        depthWrite: false, blending: THREE.AdditiveBlending,
      });
      const m = new THREE.Mesh(new THREE.PlaneGeometry(size, size), mat);
      m.rotation.x = -Math.PI / 2;
      m.position.y = y;
      m.visible = false;
      this.scene.add(m);
      return m;
    };
    this.hoverMark = mk(0xfff3d0, 0.28, 1.0, 0.015);
    this.selectMark = mk(0xEBCF82, 0.5, 1.06, 0.02);
    this.checkMark = mk(0xff5030, 0.55, 1.15, 0.022);

    // legal-move dots and capture rings, rebuilt on demand
    this.dots = new THREE.Group();
    this.scene.add(this.dots);
    this.dotMat = new THREE.MeshBasicMaterial({
      map: glowTexture("rgba(255,255,255,0.95)"), color: 0x9fc46a,
      transparent: true, opacity: 0.85, depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    this.ringMat = new THREE.MeshBasicMaterial({
      map: glowTexture("rgba(255,255,255,0.9)"), color: 0xEBCF82,
      transparent: true, opacity: 0.8, depthWrite: false,
      blending: THREE.AdditiveBlending,
    });

    // last-move tinted squares
    this.lastMarks = [0, 1].map(() => {
      const m = new THREE.Mesh(
        new THREE.PlaneGeometry(0.98, 0.98),
        new THREE.MeshBasicMaterial({
          color: 0xEBCF82, transparent: true, opacity: 0.16, depthWrite: false,
        }),
      );
      m.rotation.x = -Math.PI / 2;
      m.position.y = 0.012;
      m.visible = false;
      this.scene.add(m);
      return m;
    });

    // drag shadow puck: a soft disc that follows the dragged piece
    this.dragPuck = mk(0x000000, 0.4, 1.0, 0.014);
    this.dragPuck.material.blending = THREE.NormalBlending;
    this.dragPuck.material.map = glowTexture("rgba(0,0,0,0.55)");
  }

  _buildMaterials() {
    this.matIvory = new THREE.MeshPhysicalMaterial({
      color: 0xEFE0BE, roughness: 0.26, metalness: 0,
      clearcoat: 0.85, clearcoatRoughness: 0.18, envMapIntensity: 0.8,
    });
    this.matObsidian = new THREE.MeshPhysicalMaterial({
      color: 0x201611, roughness: 0.24, metalness: 0,
      clearcoat: 0.9, clearcoatRoughness: 0.24, envMapIntensity: 0.65,
    });
    // Holiday costume materials (shared by every piece).
    const std = (o) => new THREE.MeshStandardMaterial(o);
    this.decoMats = {
      red: std({ color: 0xC92F35, roughness: 0.55 }),
      fur: std({ color: 0xFFFCF4, roughness: 0.9 }),
      green: std({ color: 0x237A4E, roughness: 0.65 }),
      gold: std({ color: 0xFFD36E, metalness: 0.45, roughness: 0.25,
        emissive: 0x8A5D10, emissiveIntensity: 0.45 }),
      goldRibbon: std({ color: 0xE6B547, metalness: 0.4, roughness: 0.32 }),
      goldGlow: std({ color: 0xFFE08A, metalness: 0.35, roughness: 0.25,
        emissive: 0x996C16, emissiveIntensity: 0.8 }),
      coal: std({ color: 0x17171C, roughness: 0.8 }),
      carrot: std({ color: 0xEC7E1B, roughness: 0.62 }),
      twig: std({ color: 0x6C4627, roughness: 0.95 }),
      berry: std({ color: 0xDF3440, roughness: 0.5 }),
      blue: std({ color: 0x4DA4E4, roughness: 0.4, emissive: 0x0B2B45,
        emissiveIntensity: 0.35 }),
      antler: std({ color: 0x8B5B34, roughness: 0.9 }),
      noseGlow: std({ color: 0xF0363A, roughness: 0.4, emissive: 0xB01018,
        emissiveIntensity: 0.9 }),
    };
  }

  _loadPieces() {
    new GLTFLoader().load(PIECE_ASSETS, (gltf) => {
      this.geo = {};
      gltf.scene.traverse((o) => {
        if (o.isMesh && o.geometry) {
          const name = o.name.toLowerCase();
          for (const k of KINDS) {
            if (name.includes(k === "P" ? "pawn" : k === "N" ? "knight" :
              k === "B" ? "bishop" : k === "R" ? "rook" : k === "Q" ? "queen" : "king")) {
              // Blender profiles stand at ~0.5–0.95 units; real sets put the
              // king ~1.4 squares tall, so grow the geometry to match.
              if (!this.geo[k]) {
                o.geometry.scale(PIECE_SCALE, PIECE_SCALE, PIECE_SCALE);
                o.geometry.computeBoundingBox();
                o.geometry.computeBoundingSphere();
              }
              this.geo[k] = o.geometry;
            }
          }
        }
      });
      this.assetsReady = true;
      if (this.pendingState) this.applyState(this.pendingState, this.pendingAnim);
    }, undefined, (err) => console.error("piece load failed", err));
  }

  // ---- Christmas piece costumes --------------------------------------------
  /** Add a hidden festive costume to a piece mesh (built once per pooled mesh). */
  _addHoliday(mesh, letter, color) {
    const group = new THREE.Group();
    group.name = "holiday";
    mesh.add(group);
    mesh.userData.holiday = group;
    group.visible = this.theme === "christmas";

    const mats = this.decoMats;
    if (!mats) return;
    const dark = color === "b";
    const buttonMat = dark ? mats.gold : mats.coal;
    const red = mats.red, fur = mats.fur, green = mats.green, gold = mats.gold;

    const add = (m, cast = true) => { m.castShadow = cast; group.add(m); return m; };
    const sphere = (x, y, z, r, mat, sx = 1, sy = 1, sz = 1) => {
      const m = new THREE.Mesh(new THREE.SphereGeometry(1, 12, 9), mat);
      m.position.set(x, y, z);
      m.scale.set(r * sx, r * sy, r * sz);
      return add(m);
    };
    const cone = (x, y, z, r, h, mat, rz = 0, rx = 0) => {
      const m = new THREE.Mesh(new THREE.ConeGeometry(1, 1, 16, 1), mat);
      m.position.set(x, y, z);
      m.scale.set(r, h, r);
      m.rotation.set(rx, 0, rz);
      return add(m);
    };
    const torus = (x, y, z, radius, tube, mat, rx = Math.PI / 2) => {
      const m = new THREE.Mesh(new THREE.TorusGeometry(radius, tube, 8, 28), mat);
      m.position.set(x, y, z);
      m.rotation.x = rx;
      return add(m);
    };
    const rod = (a, b, radius, mat) => {
      const dir = new THREE.Vector3().subVectors(b, a);
      const len = dir.length();
      const m = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, len, 7), mat);
      m.position.copy(a).add(b).multiplyScalar(0.5);
      m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
      return add(m);
    };
    const v3 = (x, y, z) => new THREE.Vector3(x, y, z);

    if (letter === "P") {
      // snowman pawn: coal eyes both ways, carrot nose, scarf, twigs, Santa hat
      for (const side of [1, -1]) {
        for (const ex of [-0.064, 0.064]) sphere(ex, 0.515, side * 0.135, 0.029, buttonMat);
        cone(0, 0.49, side * 0.225, 0.042, 0.17, mats.carrot, 0, side * Math.PI / 2);
        for (const [by, bz] of [[0.16, 0.15], [0.25, 0.125], [0.34, 0.11]])
          sphere(0, by, side * bz, 0.028, buttonMat);
        for (const mx of [-0.05, 0, 0.05]) sphere(mx, 0.455, side * 0.142, 0.014, buttonMat);
      }
      torus(0, 0.305, 0, 0.115, 0.035, red);
      const tail = new THREE.Mesh(new THREE.BoxGeometry(0.065, 0.22, 0.03), red);
      tail.position.set(0.095, 0.205, 0.125); tail.rotation.z = 0.10;
      add(tail);
      rod(v3(-0.15, 0.35, 0), v3(-0.34, 0.44, 0.02), 0.017, mats.twig);
      rod(v3(-0.26, 0.40, 0.01), v3(-0.33, 0.52, 0.03), 0.013, mats.twig);
      rod(v3(0.15, 0.35, 0), v3(0.34, 0.43, 0.02), 0.017, mats.twig);
      rod(v3(0.26, 0.395, 0.01), v3(0.32, 0.51, 0.03), 0.013, mats.twig);
      const hat = new THREE.Group();
      hat.position.set(0, 0.705, 0);
      hat.rotation.z = -0.16;
      const hc = new THREE.Mesh(new THREE.ConeGeometry(1, 1, 18, 1), red);
      hc.scale.set(0.158, 0.265, 0.158); hc.position.y = 0.1325; hc.castShadow = true; hat.add(hc);
      const hb = new THREE.Mesh(new THREE.TorusGeometry(0.158, 0.036, 8, 28), fur);
      hb.rotation.x = Math.PI / 2; hb.position.y = 0.015; hb.castShadow = true; hat.add(hb);
      const hp = new THREE.Mesh(new THREE.SphereGeometry(0.052, 12, 9), fur);
      hp.position.y = 0.282; hp.castShadow = true; hat.add(hp);
      group.add(hat);
    } else if (letter === "R") {
      // present-wrapped rook with ribbon bands and a bow
      torus(0, 0.30, 0, 0.145, 0.040, red);
      torus(0, 0.56, 0, 0.155, 0.040, red);
      torus(0, 0.80, 0, 0.245, 0.045, red);
      for (const side of [1, -1]) {
        const strip = new THREE.Mesh(new THREE.BoxGeometry(0.105, 0.72, 0.028), red);
        strip.position.set(0, 0.57, side * 0.20);
        strip.castShadow = true;
        group.add(strip);
      }
      for (const sgn of [-1, 1]) {
        const loop = new THREE.Mesh(new THREE.SphereGeometry(1, 12, 9), red);
        loop.position.set(sgn * 0.145, 1.095, 0);
        loop.scale.set(0.17, 0.075, 0.10); loop.rotation.z = sgn * 0.25;
        loop.castShadow = true; group.add(loop);
      }
      sphere(0, 1.095, 0, 0.062, gold);
      sphere(0, 1.11, 0.055, 0.032, gold);
    } else if (letter === "N") {
      // reindeer knight: branched antlers and a bright red nose
      for (const side of [1, -1]) {
        rod(v3(0.09, 0.92, side * 0.07), v3(0.03, 1.28, side * 0.20), 0.024, mats.antler);
        rod(v3(0.07, 1.06, side * 0.11), v3(-0.055, 1.17, side * 0.26), 0.020, mats.antler);
        rod(v3(0.05, 1.16, side * 0.15), v3(0.125, 1.30, side * 0.27), 0.018, mats.antler);
      }
      sphere(0.335, 0.63, 0, 0.052, mats.noseGlow);
      torus(0, 0.355, 0, 0.19, 0.034, red, Math.PI / 2);
    } else if (letter === "B") {
      // Christmas-tree bishop: tinsel rings, baubles and a gold star
      torus(0, 0.80, 0, 0.188, 0.022, green);
      torus(0, 0.91, 0, 0.154, 0.022, mats.goldRibbon);
      torus(0, 0.99, 0, 0.102, 0.020, green);
      const orn = [mats.berry, mats.gold, mats.blue, mats.berry, mats.gold, mats.blue];
      const rings = [[0.80, 0.20, 5, 0.25], [0.91, 0.165, 4, 0.9], [0.99, 0.112, 3, 0.4]];
      for (const [yy, rr, count, offset] of rings) {
        for (let i = 0; i < count; i++) {
          const a = offset + i * Math.PI * 2 / count;
          sphere(Math.cos(a) * rr, yy, Math.sin(a) * rr, i === 0 ? 0.042 : 0.034, orn[i % orn.length]);
        }
      }
      const st = starMesh(0.115, 0.047, 0.026, gold);
      st.position.y = 1.18;
      add(st);
    } else if (letter === "Q") {
      // angel queen: a golden halo and a berry-red ribbon at the waist
      torus(0, 1.31, 0, 0.25, 0.024, mats.goldGlow);
      torus(0, 0.59, 0, 0.135, 0.030, red);
      for (const sx of [-0.12, 0, 0.12]) sphere(sx, 1.02, 0.18, 0.032, mats.berry);
      sphere(0, 1.31, -0.245, 0.028, mats.goldGlow);
      sphere(0, 1.31, 0.245, 0.028, mats.goldGlow);
    } else if (letter === "K") {
      // Santa king: fur-trimmed red hat, pom-pom and a fluffy beard
      torus(0, 1.13, 0, 0.20, 0.048, fur);
      const hat = new THREE.Group();
      hat.position.set(0, 1.13, 0);
      hat.rotation.z = -0.17;
      const hc = new THREE.Mesh(new THREE.ConeGeometry(1, 1, 20, 1), red);
      hc.scale.set(0.20, 0.46, 0.20); hc.position.y = 0.23; hc.castShadow = true; hat.add(hc);
      const hp = new THREE.Mesh(new THREE.SphereGeometry(0.07, 12, 9), fur);
      hp.position.y = 0.475; hp.castShadow = true; hat.add(hp);
      group.add(hat);
      // fluffy beard on both sides, so the king reads as Santa from any view
      for (const side of [1, -1]) {
        const beard = new THREE.Mesh(new THREE.SphereGeometry(1, 14, 10), fur);
        beard.position.set(0, 0.93, side * 0.135);
        beard.scale.set(0.175, 0.19, 0.055);
        beard.castShadow = true;
        group.add(beard);
      }
      torus(0, 0.60, 0, 0.215, 0.030, red);
      sphere(0, 0.60, 0.22, 0.045, gold);
    }
  }

  // ---- pieces ---------------------------------------------------------------
  _makeMesh(letter, color, sq) {
    const key = letter + color;
    let mesh = (this.pool.get(key) || []).pop();
    if (!mesh) {
      mesh = new THREE.Mesh(this.geo[letter], this.material(color));
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      this._addHoliday(mesh, letter, color);
    }
    mesh.visible = true;
    mesh.scale.setScalar(1);
    mesh.rotation.set(0, letter === "N" ? (color === "w" ? Math.PI / 2 : -Math.PI / 2) : 0, 0);
    const p = squareToWorld(sq);
    mesh.position.copy(p);
    mesh.userData.sq = sq;
    this.scene.add(mesh);
    return mesh;
  }

  material(color) { return color === "w" ? this.matIvory : this.matObsidian; }

  _freeMesh(entry) {
    this.scene.remove(entry.mesh);
    const key = entry.letter + entry.color;
    if (!this.pool.has(key)) this.pool.set(key, []);
    this.pool.get(key).push(entry.mesh);
  }

  /**
   * Reconcile the board with `state`. When `anim` describes the move just
   * played, the moved (and captured) pieces glide instead of teleporting.
   * anim = { letter, frm, to, rookLetter?, rookFrm?, rookTo?, promo? }
   */
  applyState(state, anim = null) {
    if (!this.assetsReady) { this.pendingState = state; this.pendingAnim = anim; return; }
    // A fresh move supersedes any in-flight glide so meshes never double up.
    if (anim) this.finishTweens();
    const wanted = new Map();          // sq -> letter
    for (let sq = 0; sq < 64; sq++) {
      const p = state.squares[sq];
      if (p) wanted.set(sq, p.toUpperCase());
    }

    // remove stale entries not touched by the animation
    const handled = new Set();
    if (anim) { handled.add(anim.frm); handled.add(anim.to); }
    // an en-passant victim sits beside the destination: let _animateMove sink it
    if (anim && anim.capturedAt != null) handled.add(anim.capturedAt);
    for (const [sq, entry] of [...this.pieces]) {
      if (handled.has(sq)) continue;
      if (!wanted.has(sq)) { this._freeMesh(entry); this.pieces.delete(sq); }
    }

    // rebuild / reposition everything the animation does not own
    for (const [sq, letter] of wanted) {
      if (anim && (sq === anim.frm || sq === anim.to)) continue;
      const cur = this.pieces.get(sq);
      const color = state.squares[sq] === state.squares[sq].toUpperCase() ? "w" : "b";
      if (!cur || cur.letter !== letter || cur.color !== color) {
        if (cur) this._freeMesh(cur);
        const mesh = this._makeMesh(letter, color, sq);
        this.pieces.set(sq, { mesh, letter, color });
      } else {
        cur.mesh.position.copy(squareToWorld(sq));
      }
    }

    if (anim) this._animateMove(anim, state);
  }

  _animateMove(anim, state) {
    const { frm, to } = anim;
    const moving = this.pieces.get(frm);
    if (!moving) return;
    // the moved piece now logically lives on `to`
    this.pieces.delete(frm);
    this.pieces.set(to, moving);
    moving.mesh.userData.sq = to;

    const lift = 0.35 + this._dist(frm, to) * 0.16;
    const dur = 0.34;
    // start from wherever the mesh actually is: a dropped piece glides on
    // from the hand instead of snapping back to its square first
    const a = moving.mesh.position.clone();
    const b = squareToWorld(to);
    this._tween(dur, (k) => {
      const e = easeInOutCubic(k);
      moving.mesh.position.lerpVectors(a, b, e);
      moving.mesh.position.y = Math.sin(Math.PI * e) * lift;
    }, () => {
      moving.mesh.position.copy(b);
      this._tween(0.16, (k) => {
        moving.mesh.position.y = Math.sin(Math.PI * k) * 0.045 * (1 - k);
      }, () => { moving.mesh.position.copy(b); });
    });

    // captured piece sinks and shrinks away
    if (anim.capturedAt != null && this.pieces.has(anim.capturedAt)) {
      const cap = this.pieces.get(anim.capturedAt);
      this.pieces.delete(anim.capturedAt);
      const m = cap.mesh;
      this._tween(0.30, (k) => {
        m.scale.setScalar(1 - 0.9 * k);
        m.position.y = -0.25 * k * k;
        m.rotation.z = 0.5 * k;
      }, () => this._freeMesh(cap));
    }

    // rook glides along with castling
    if (anim.rookFrm != null && this.pieces.has(anim.rookFrm)) {
      const rook = this.pieces.get(anim.rookFrm);
      this.pieces.delete(anim.rookFrm);
      this.pieces.set(anim.rookTo, rook);
      rook.mesh.userData.sq = anim.rookTo;
      const a = squareToWorld(anim.rookFrm), b = squareToWorld(anim.rookTo);
      this._tween(dur, (k) => {
        const e = easeInOutCubic(k);
        rook.mesh.position.lerpVectors(a, b, e);
        rook.mesh.position.y = Math.sin(Math.PI * e) * 0.10;
      }, () => rook.mesh.position.copy(b));
    }

    // promotion: the new queen rises out of the pawn's square
    if (anim.promo) {
      const pawn = moving;                       // already moved to `to`
      const newMesh = this._makeMesh(anim.promo, pawn.color === "w" ? "w" : "b", to);
      newMesh.scale.setScalar(0.01);
      this.pieces.set(to, { mesh: newMesh, letter: anim.promo, color: pawn.color });
      this._tween(dur + 0.12, () => {}, () => {
        this._freeMesh(pawn);
        this._tween(0.34, (k) => {
          newMesh.scale.setScalar(Math.max(0.01, easeOutBack(k)));
        }, () => newMesh.scale.setScalar(1));
      });
    }
  }

  _dist(a, b) {
    const pa = squareToWorld(a), pb = squareToWorld(b);
    return Math.hypot(pa.x - pb.x, pa.z - pb.z);
  }

  _tween(dur, update, done) {
    this.tweens.push({ t: 0, dur, update, done });
  }

  /** Jump every running tween to its end state (used before a new move lands).
   *  A done callback may queue follow-up tweens (the promotion pop), so keep
   *  draining until the list is empty. */
  finishTweens() {
    let guard = 0;
    while (this.tweens.length && guard++ < 24) {
      for (const tw of [...this.tweens]) {
        tw.update(1);
        if (tw.done) tw.done();
      }
      this.tweens.length = 0;
    }
  }

  // ---- markers & highlights --------------------------------------------------
  setSelected(sq) {
    this.selectedSq = sq;
    if (sq == null) { this.selectMark.visible = false; return; }
    const p = squareToWorld(sq, 0.02);
    this.selectMark.position.set(p.x, 0.02, p.z);
    this.selectMark.visible = true;
  }

  setLegalMoves(moves) {
    for (const child of [...this.dots.children]) {
      this.dots.remove(child);
      child.geometry.dispose();
    }
    if (!moves) return;
    for (const mv of moves) {
      const isCapture = mv.captured != null;
      const geo = isCapture
        ? new THREE.RingGeometry(0.34, 0.44, 40)
        : new THREE.CircleGeometry(0.115, 24);
      const m = new THREE.Mesh(geo, isCapture ? this.ringMat : this.dotMat);
      m.rotation.x = -Math.PI / 2;
      const p = squareToWorld(mv.to, 0.02);
      m.position.set(p.x, 0.02, p.z);
      this.dots.add(m);
    }
  }

  setLastMove(pair) {
    if (!pair) { this.lastMarks.forEach((m) => { m.visible = false; }); return; }
    pair.forEach((sq, i) => {
      const p = squareToWorld(sq, 0.012);
      this.lastMarks[i].position.set(p.x, 0.012, p.z);
      this.lastMarks[i].visible = true;
    });
  }

  setCheck(sq) {
    this.checkSq = sq;
    if (sq == null) { this.checkMark.visible = false; return; }
    const p = squareToWorld(sq, 0.022);
    this.checkMark.position.set(p.x, 0.022, p.z);
    this.checkMark.visible = true;
  }

  setHover(sq) {
    this.hoverSq = sq;
    if (sq == null || sq === this.selectedSq) { this.hoverMark.visible = false; return; }
    const p = squareToWorld(sq, 0.015);
    this.hoverMark.position.set(p.x, 0.015, p.z);
    this.hoverMark.visible = true;
  }

  /** Pulse the check glow; call every frame with view.checkPulse. */
  setCheckPulse(k) {
    if (this.checkMark.visible) {
      this.checkMark.material.opacity = 0.30 + 0.45 * k;
      const s = 1 + 0.12 * k;
      this.checkMark.scale.setScalar(s);
    }
  }

  setOrientation(orientation) {
    // the rig flips by half a turn; make sure we end on the requested side
    const twoPi = Math.PI * 2;
    const cur = ((this.rig.tTheta % twoPi) + twoPi) % twoPi;
    const want = orientation === "w" ? 0 : Math.PI;
    let delta = want - cur;
    if (delta > Math.PI) delta -= twoPi;
    if (delta < -Math.PI) delta += twoPi;
    this.rig.tTheta += delta;
  }

  resetView() { this.rig.reset(); }

  // ---- input ------------------------------------------------------------------
  _bindInput() {
    const cv = this.canvas;
    this._ray = new THREE.Raycaster();
    this._plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    this._ndc = new THREE.Vector2();

    const toNdc = (ev) => {
      const r = cv.getBoundingClientRect();
      this._ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1,
        -((ev.clientY - r.top) / r.height) * 2 + 1);
    };

    cv.addEventListener("pointerdown", (ev) => {
      cv.setPointerCapture(ev.pointerId);
      toNdc(ev);
      this._pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY, role: null });
      if (this._pointers.size === 2) {
        const [a, b] = [...this._pointers.values()];
        this._pinchDist = Math.hypot(a.x - b.x, a.y - b.y);
        // two fingers always mean camera, cancel any piece drag
        if (this.dragging) this._endDrag(null, true);
        for (const p of this._pointers.values()) p.role = "pinch";
        return;
      }
      const sq = this.pieceAtPointer();
      if (sq != null && this.hooks.onGrab && this.hooks.onGrab(sq)) {
        const p = this._pointers.get(ev.pointerId);
        p.role = "drag";
        p.startX = ev.clientX; p.startY = ev.clientY;
        this._beginDrag(sq);
      } else {
        const p = this._pointers.get(ev.pointerId);
        p.role = "orbit";
        p.moved = 0;
      }
    });

    cv.addEventListener("pointermove", (ev) => {
      const p = this._pointers.get(ev.pointerId);
      toNdc(ev);
      if (!p) {
        // hover feedback (no buttons pressed)
        if (ev.pointerType === "mouse" && this.hooks.onHover) {
          const sq = this.pieceAtPointer() ?? this.squareAtPointer();
          this.hooks.onHover(sq);
        }
        return;
      }
      const dx = ev.clientX - p.x, dy = ev.clientY - p.y;
      p.x = ev.clientX; p.y = ev.clientY;

      if (p.role === "pinch") {
        if (this._pointers.size >= 2) {
          const [a, b] = [...this._pointers.values()];
          const d = Math.hypot(a.x - b.x, a.y - b.y);
          if (this._pinchDist > 0) this.rig.zoom((this._pinchDist - d) * 2.2);
          this._pinchDist = d;
          this.rig.orbit(dx * 0.5, dy * 0.5);
        }
        return;
      }
      if (p.role === "drag") {
        p.moved = (p.moved || 0) + Math.abs(dx) + Math.abs(dy);
        this._moveDrag();
        return;
      }
      if (p.role === "orbit") {
        p.moved = (p.moved || 0) + Math.abs(dx) + Math.abs(dy);
        this.rig.orbit(dx, dy);
      }
    });

    const finish = (ev) => {
      const p = this._pointers.get(ev.pointerId);
      this._pointers.delete(ev.pointerId);
      if (!p) return;
      if (p.role === "drag") {
        toNdc(ev);
        const moved = (p.moved || 0) > 6;
        // drop where the piece *appears* to be: intersect the plane the piece
        // rides at, not the board surface (otherwise the square lands a rank
        // behind the held piece)
        if (moved) this._endDrag(this.squareAtPointerY(0.42), false);
        else this._endDrag(null, false);          // treat as a click
      } else if (p.role === "orbit" && (p.moved || 0) <= 6) {
        toNdc(ev);
        const sq = this.pieceAtPointer() ?? this.squareAtPointer();
        if (sq != null && this.hooks.onPick) this.hooks.onPick(sq);
      }
    };
    cv.addEventListener("pointerup", finish);
    cv.addEventListener("pointercancel", (ev) => {
      const p = this._pointers.get(ev.pointerId);
      if (p && p.role === "drag") this._endDrag(null, true);
      this._pointers.delete(ev.pointerId);
    });

    cv.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      this.rig.zoom(ev.deltaY);
    }, { passive: false });

    cv.addEventListener("dblclick", () => this.rig.reset());
    cv.addEventListener("contextmenu", (ev) => ev.preventDefault());
  }

  pieceAtPointer() {
    if (!this.assetsReady) return null;
    this._ray.setFromCamera(this._ndc, this.camera);
    const meshes = [];
    for (const [, e] of this.pieces) {
      if (!this.dragging || this.dragging.mesh !== e.mesh) meshes.push(e.mesh);
    }
    const hits = this._ray.intersectObjects(meshes, false);
    if (!hits.length) return null;
    const mesh = hits[0].object;
    return mesh.userData.sq ?? null;
  }

  squareAtPointer() { return this.squareAtPointerY(0); }

  squareAtPointerY(y) {
    this._ray.setFromCamera(this._ndc, this.camera);
    this._plane.constant = -y;
    const hit = new THREE.Vector3();
    if (!this._ray.ray.intersectPlane(this._plane, hit)) return null;
    return worldToSquare(hit.x, hit.z);
  }

  _beginDrag(sq) {
    const entry = this.pieces.get(sq);
    if (!entry) return;
    this.dragging = { sq, mesh: entry.mesh, origin: squareToWorld(sq) };
    entry.mesh.position.y = 0.42;
    entry.mesh.scale.setScalar(1.07);
    this.dragPuck.visible = true;
    if (this.hooks.onDragStart) this.hooks.onDragStart(sq);
  }

  _moveDrag() {
    if (!this.dragging) return;
    this._ray.setFromCamera(this._ndc, this.camera);
    const dragPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.42);
    const hit = new THREE.Vector3();
    if (!this._ray.ray.intersectPlane(dragPlane, hit)) return;
    const x = clamp(hit.x, -4.6, 4.6), z = clamp(hit.z, -4.6, 4.6);
    this.dragging.mesh.position.set(x, 0.42, z);
    const sq = worldToSquare(x, z);
    this.dragPuck.position.set(x, 0.014, z);
    if (this.hooks.onDragOver) this.hooks.onDragOver(sq);
  }

  _endDrag(sq, cancelled) {
    const d = this.dragging;
    if (!d) return;
    this.dragging = null;
    this.dragPuck.visible = false;
    if (!cancelled && sq != null && sq !== d.sq && this.hooks.onDrop) {
      this.hooks.onDrop(sq);
      return;                       // the controller plays the move and re-syncs
    }
    // snap back with a little bounce
    const m = d.mesh, from = m.position.clone(), to = d.origin;
    this._tween(0.22, (k) => {
      const e = easeOutBack(k);
      m.position.lerpVectors(from, to, Math.min(1, e));
      m.position.y = from.y * (1 - k) + Math.sin(Math.PI * k) * 0.06;
      m.scale.setScalar(1.07 - 0.07 * k);
    }, () => { m.position.copy(to); m.scale.setScalar(1); });
    if (this.hooks.onDragEnd) this.hooks.onDragEnd();
  }

  // ---- projection helpers (used by the test harness) -------------------------
  // Project the point a user would click for this square: the piece's body
  // when one stands there, otherwise the centre of the playing surface
  // (y=0) — the plane squareAtPointer() raycasts against. Projecting the
  // surface centre of an occupied square can hit the head of a piece one
  // rank nearer under the perspective camera, and projecting the piece
  // height of an empty square lands a rank behind.
  projectSquare(sq) {
    const y = this.pieces.has(sq) ? 0.42 : 0;
    const p = squareToWorld(sq, y).project(this.camera);
    const r = this.canvas.getBoundingClientRect();
    return [r.left + (p.x * 0.5 + 0.5) * r.width,
            r.top + (-p.y * 0.5 + 0.5) * r.height];
  }

  squareUnderClient(clientX, clientY) {
    const r = this.canvas.getBoundingClientRect();
    this._ndc.set(((clientX - r.left) / r.width) * 2 - 1,
      -((clientY - r.top) / r.height) * 2 + 1);
    return this.squareAtPointer();
  }

  // ---- frame loop ---------------------------------------------------------------
  resize() {
    const w = Math.max(1, this.canvas.clientWidth);
    const h = Math.max(1, this.canvas.clientHeight);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    // keep the whole board visible on narrow screens
    this.camera.fov = w < h ? 52 : 40;
    this.camera.updateProjectionMatrix();
  }

  _loop() {
    this.frameCount++;
    const dt = Math.min(0.05, this.clock.getDelta());
    // tweens
    for (let i = this.tweens.length - 1; i >= 0; i--) {
      const tw = this.tweens[i];
      tw.t += dt;
      const k = clamp(tw.t / tw.dur, 0, 1);
      tw.update(k);
      if (k >= 1) { this.tweens.splice(i, 1); if (tw.done) tw.done(); }
    }
    this.rig.update(this.camera, dt);
    if (this.checkMark.visible) {
      const phase = (this.clock.elapsedTime % 2.4) / 2.4;
      this.setCheckPulse(0.5 - 0.5 * Math.cos(2 * Math.PI * phase));
    }
    if (this.holiday && this.holiday.group.visible) {
      this.holiday.update(dt, this.clock.elapsedTime);
    }
    this.renderer.render(this.scene, this.camera);
    requestAnimationFrame(this._loop);
  }

  /** Feed the app's check-pulse phase into the glowing king marker. */
  setPulsePhase(k) { this._checkPulse = k; }
}

export { squareToWorld, worldToSquare };
