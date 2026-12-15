// Christmas Edition scenery for the browser build.
//
// Only the presentation layer lives here: a snowy pine forest, presents, a
// friendly snowman, fairy lights on the board frame, a night sky and falling
// snow.  scene3d.js owns the board, rules-driven pieces and camera, and simply
// toggles this group when the theme changes.
import * as THREE from "three";

const GROUND_Y = -0.30;
const TAU = Math.PI * 2;

// ---------------------------------------------------------------- helpers ---
function canvasTexture(w, h, draw, srgb = true) {
  const c = document.createElement("canvas");
  c.width = w; c.height = h;
  draw(c.getContext("2d"), w, h);
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function mulberry(seed) {
  return () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function starShape(outer, inner) {
  const shape = new THREE.Shape();
  for (let i = 0; i < 10; i++) {
    const a = Math.PI / 2 + i * Math.PI / 5;
    const r = i % 2 === 0 ? outer : inner;
    const x = Math.cos(a) * r, y = Math.sin(a) * r;
    if (i === 0) shape.moveTo(x, y); else shape.lineTo(x, y);
  }
  shape.closePath();
  return shape;
}

export function starMesh(outer, inner, depth, material) {
  const geo = new THREE.ExtrudeGeometry(starShape(outer, inner), {
    depth, bevelEnabled: false, curveSegments: 1,
  });
  geo.translate(0, 0, -depth / 2);
  return new THREE.Mesh(geo, material);
}

function rod(group, a, b, radius, material) {
  const dir = new THREE.Vector3().subVectors(b, a);
  const len = dir.length();
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, len, 7), material);
  mesh.position.copy(a).add(b).multiplyScalar(0.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
  mesh.castShadow = true;
  group.add(mesh);
  return mesh;
}

function ball(group, x, y, z, r, mat, cast = true) {
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, 14, 10), mat);
  m.position.set(x, y, z);
  m.castShadow = cast;
  group.add(m);
  return m;
}

// --------------------------------------------------------------- textures ---
export function xmasBoardTexture() {
  return canvasTexture(2048, 2048, (ctx, size) => {
    const cell = size / 8;
    const rng = mulberry(20261224);
    for (let r = 0; r < 8; r++) {
      for (let f = 0; f < 8; f++) {
        const light = (f + r) % 2 === 0;
        const x = f * cell, y = r * cell;
        const g = ctx.createLinearGradient(x, y, x + cell, y + cell);
        if (light) {
          g.addColorStop(0, "#DFEAF3");
          g.addColorStop(0.55, "#C5D6E3");
          g.addColorStop(1, "#A9BFCE");
        } else {
          g.addColorStop(0, "#2C7251");
          g.addColorStop(0.55, "#20583F");
          g.addColorStop(1, "#143E2E");
        }
        ctx.fillStyle = g;
        ctx.fillRect(x, y, cell, cell);

        // frosty snow-dust / pine grain inside every square
        ctx.save();
        ctx.beginPath();
        ctx.rect(x, y, cell, cell);
        ctx.clip();
        for (let i = 0; i < 22; i++) {
          const px = x + rng() * cell, py = y + rng() * cell;
          const rr = 1 + rng() * 3.2;
          ctx.fillStyle = light
            ? `rgba(255,255,255,${0.12 + rng() * 0.24})`
            : `rgba(170,220,190,${0.05 + rng() * 0.09})`;
          ctx.beginPath(); ctx.arc(px, py, rr, 0, TAU); ctx.fill();
        }
        // a small snowflake in the top-left of dark squares
        if (!light) {
          ctx.strokeStyle = "rgba(210,240,225,0.18)";
          ctx.lineWidth = 2.4;
          const cx = x + cell * 0.17, cy = y + cell * 0.17, rad = cell * 0.085;
          for (let a = 0; a < 6; a++) {
            const ang = a * Math.PI / 3;
            ctx.beginPath();
            ctx.moveTo(cx, cy);
            ctx.lineTo(cx + Math.cos(ang) * rad, cy + Math.sin(ang) * rad);
            ctx.stroke();
          }
        }
        ctx.restore();

        const sh = ctx.createRadialGradient(x + cell / 2, y + cell / 2, cell * 0.2,
          x + cell / 2, y + cell / 2, cell * 0.75);
        sh.addColorStop(0, "rgba(0,0,0,0)");
        sh.addColorStop(1, "rgba(0,0,0,0.10)");
        ctx.fillStyle = sh;
        ctx.fillRect(x, y, cell, cell);
      }
    }
    // seams: deep fir instead of walnut
    ctx.strokeStyle = "rgba(5,20,14,0.52)";
    ctx.lineWidth = 2;
    for (let i = 1; i < 8; i++) {
      ctx.beginPath(); ctx.moveTo(i * cell, 0); ctx.lineTo(i * cell, size); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, i * cell); ctx.lineTo(size, i * cell); ctx.stroke();
    }
    // gold inlay and a fine red pinstripe inside it
    ctx.strokeStyle = "rgba(233,187,78,0.72)";
    ctx.lineWidth = 7;
    ctx.strokeRect(cell * 0.06, cell * 0.06, size - cell * 0.12, size - cell * 0.12);
    ctx.strokeStyle = "rgba(190,45,45,0.70)";
    ctx.lineWidth = 3;
    ctx.strokeRect(cell * 0.105, cell * 0.105, size - cell * 0.21, size - cell * 0.21);
  });
}

export function xmasFrameTexture() {
  return canvasTexture(1024, 1024, (ctx, size) => {
    const g = ctx.createLinearGradient(0, 0, size, size);
    g.addColorStop(0, "#2B5138");
    g.addColorStop(0.45, "#173322");
    g.addColorStop(1, "#0A1B12");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
    const rng = mulberry(7771);
    // subtle painted pine grain
    ctx.save();
    for (let i = 0; i < 110; i++) {
      const y = rng() * size;
      ctx.strokeStyle = `rgba(${12 + rng() * 30},${35 + rng() * 40},${18 + rng() * 24},${0.05 + rng() * 0.12})`;
      ctx.lineWidth = 0.8 + rng() * 2.0;
      ctx.beginPath();
      ctx.moveTo(0, y);
      for (let x = 0; x <= size; x += size / 9) {
        ctx.lineTo(x, y + Math.sin(x * 0.008 + i) * (3 + rng() * 4));
      }
      ctx.stroke();
    }
    ctx.restore();
    // gold pin-stripes around the border
    ctx.strokeStyle = "rgba(238,196,92,0.42)";
    ctx.lineWidth = 5;
    ctx.strokeRect(size * 0.035, size * 0.035, size * 0.93, size * 0.93);
    // tiny snowflakes scattered across the frame
    ctx.strokeStyle = "rgba(235,248,240,0.18)";
    ctx.lineWidth = 2;
    for (let i = 0; i < 42; i++) {
      const cx = rng() * size, cy = rng() * size, rad = 7 + rng() * 12;
      for (let a = 0; a < 6; a++) {
        const ang = a * Math.PI / 3;
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(cx + Math.cos(ang) * rad, cy + Math.sin(ang) * rad);
        ctx.stroke();
      }
    }
  });
}

export function xmasTableTexture() {
  return canvasTexture(1024, 1024, (ctx, size) => {
    const g = ctx.createRadialGradient(size / 2, size / 2, size * 0.03,
      size / 2, size / 2, size * 0.72);
    g.addColorStop(0, "#93AEC5");
    g.addColorStop(0.45, "#6E8FA8");
    g.addColorStop(0.8, "#4C6E88");
    g.addColorStop(1, "#36556E");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
    const rng = mulberry(31415);
    // soft snow drift bands
    for (let i = 0; i < 26; i++) {
      const y = rng() * size, alpha = 0.03 + rng() * 0.06;
      ctx.strokeStyle = `rgba(255,255,255,${alpha})`;
      ctx.lineWidth = 8 + rng() * 30;
      ctx.beginPath();
      ctx.moveTo(0, y);
      for (let x = 0; x <= size; x += size / 7) {
        ctx.lineTo(x, y + Math.sin(x * 0.006 + i) * (8 + rng() * 12));
      }
      ctx.stroke();
    }
    // tiny sparkles
    for (let i = 0; i < 1400; i++) {
      const x = rng() * size, y = rng() * size;
      ctx.fillStyle = `rgba(255,255,255,${0.05 + rng() * 0.2})`;
      ctx.beginPath(); ctx.arc(x, y, 0.7 + rng() * 1.6, 0, TAU); ctx.fill();
    }
  });
}

function skyTexture() {
  // equirect-ish width; the sphere maps it around the whole scene
  return canvasTexture(1024, 512, (ctx, w, h) => {
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, "#01050D");
    g.addColorStop(0.35, "#06142A");
    g.addColorStop(0.62, "#12304A");
    g.addColorStop(0.80, "#31566C");
    g.addColorStop(1, "#516F7E");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);
    const rng = mulberry(8675309);
    for (let i = 0; i < 720; i++) {
      const x = rng() * w, y = Math.pow(rng(), 0.8) * h * 0.78;
      const r = 0.4 + Math.pow(rng(), 3) * 2.1;
      const a = 0.25 + rng() * 0.7;
      ctx.fillStyle = `rgba(232,240,255,${a})`;
      ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
      if (r > 1.7) {
        ctx.strokeStyle = `rgba(232,240,255,${a * 0.45})`;
        ctx.lineWidth = 0.8;
        ctx.beginPath();
        ctx.moveTo(x - 5, y); ctx.lineTo(x + 5, y);
        ctx.moveTo(x, y - 5); ctx.lineTo(x, y + 5);
        ctx.stroke();
      }
    }
    // a soft aurora ribbon low in the sky
    const ag = ctx.createLinearGradient(0, h * 0.28, 0, h * 0.58);
    ag.addColorStop(0, "rgba(67,220,164,0)");
    ag.addColorStop(0.5, "rgba(67,220,164,0.09)");
    ag.addColorStop(1, "rgba(70,150,255,0)");
    ctx.fillStyle = ag;
    ctx.beginPath();
    ctx.moveTo(w * 0.10, h * 0.56);
    ctx.bezierCurveTo(w * 0.28, h * 0.30, w * 0.42, h * 0.48, w * 0.58, h * 0.32);
    ctx.bezierCurveTo(w * 0.70, h * 0.20, w * 0.82, h * 0.42, w * 0.95, h * 0.28);
    ctx.lineTo(w, h * 0.44);
    ctx.bezierCurveTo(w * 0.78, h * 0.56, w * 0.65, h * 0.42, w * 0.52, h * 0.50);
    ctx.bezierCurveTo(w * 0.34, h * 0.62, w * 0.24, h * 0.44, w * 0.03, h * 0.66);
    ctx.closePath();
    ctx.fill();
  });
}

function softDotTexture(inner = "rgba(255,255,255,0.95)") {
  return canvasTexture(64, 64, (ctx, size) => {
    const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    g.addColorStop(0, inner);
    g.addColorStop(0.45, "rgba(255,255,255,0.42)");
    g.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
  }, false);
}

// ------------------------------------------------------------- tree / gift ---
function makeTree(height, rng, mats) {
  const g = new THREE.Group();
  const trunkH = height * 0.17;
  const trunk = new THREE.Mesh(
    new THREE.CylinderGeometry(height * 0.035, height * 0.055, trunkH, 8), mats.trunk);
  trunk.position.y = trunkH / 2;
  trunk.castShadow = true;
  g.add(trunk);

  const tiers = [
    { r: 0.34, h: 0.35, y: 0.20 },
    { r: 0.27, h: 0.34, y: 0.39 },
    { r: 0.20, h: 0.33, y: 0.57 },
    { r: 0.125, h: 0.31, y: 0.73 },
  ];
  tiers.forEach((tier, i) => {
    const green = new THREE.Mesh(
      new THREE.ConeGeometry(height * tier.r, height * tier.h, 11, 1),
      i % 2 ? mats.fir : mats.firDark);
    green.position.y = trunkH + height * tier.y;
    green.castShadow = true;
    green.receiveShadow = true;
    g.add(green);
    // thick snow cap hugging the top of each bough
    const cap = new THREE.Mesh(
      new THREE.ConeGeometry(height * tier.r * 0.74, height * tier.h * 0.50, 11, 1),
      mats.snow);
    cap.position.y = green.position.y + height * tier.h * 0.25;
    cap.castShadow = true;
    g.add(cap);
  });
  // gold star on top
  const top = trunkH + height * 0.89;
  const star = starMesh(height * 0.095, height * 0.040, height * 0.022, mats.star);
  star.position.set(0, top + height * 0.085, 0);
  g.add(star);
  const glow = new THREE.Sprite(new THREE.SpriteMaterial({
    map: mats.glowMap, color: 0xffd98a, transparent: true, opacity: 0.55,
    depthWrite: false, blending: THREE.AdditiveBlending, fog: false,
  }));
  glow.position.copy(star.position);
  glow.scale.setScalar(height * 0.45);
  g.add(glow);

  // baubles on the lower boughs
  const cols = [mats.red, mats.gold, mats.blue, mats.berry, mats.goldLight];
  for (let i = 0; i < 10; i++) {
    const tier = i < 6 ? tiers[0] : tiers[1];
    const a = (i % 6) * Math.PI / 3 + (i < 6 ? 0.35 : 0.8);
    const rr = height * tier.r * (i < 6 ? 0.76 : 0.66);
    const yy = trunkH + height * tier.y - height * tier.h * 0.05 + (i % 3) * height * 0.035;
    const b = new THREE.Mesh(new THREE.SphereGeometry(height * 0.034, 10, 8),
      cols[i % cols.length]);
    b.position.set(Math.cos(a) * rr, yy, Math.sin(a) * rr);
    b.castShadow = true;
    g.add(b);
  }
  // snow drift at the foot
  const mound = new THREE.Mesh(new THREE.SphereGeometry(height * 0.36, 16, 10),
    mats.snowSoft);
  mound.scale.y = 0.18;
  mound.position.y = 0.02;
  mound.receiveShadow = true;
  g.add(mound);
  return g;
}

function makeGift(w, h, d, boxes, ribbons, rng) {
  const g = new THREE.Group();
  const boxMat = boxes[Math.floor(rng() * boxes.length)];
  const ribbon = ribbons[Math.floor(rng() * ribbons.length)];
  const box = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), boxMat);
  box.position.y = h / 2;
  box.castShadow = true;
  box.receiveShadow = true;
  g.add(box);
  const xRibbon = new THREE.Mesh(new THREE.BoxGeometry(w * 0.16, h * 1.015, d * 1.015), ribbon);
  xRibbon.position.y = h / 2;
  xRibbon.castShadow = true;
  g.add(xRibbon);
  const zRibbon = new THREE.Mesh(new THREE.BoxGeometry(w * 1.015, h * 1.015, d * 0.16), ribbon);
  zRibbon.position.y = h / 2;
  zRibbon.castShadow = true;
  g.add(zRibbon);
  // two bow loops and a knot
  for (const sgn of [-1, 1]) {
    const loop = new THREE.Mesh(new THREE.SphereGeometry(w * 0.18, 12, 8), ribbon);
    loop.scale.set(1.35, 0.50, 0.85);
    loop.position.set(sgn * w * 0.22, h + w * 0.055, 0);
    loop.rotation.z = sgn * 0.30;
    loop.castShadow = true;
    g.add(loop);
  }
  const knot = new THREE.Mesh(new THREE.SphereGeometry(w * 0.085, 10, 8), ribbon);
  knot.position.set(0, h + w * 0.055, 0);
  knot.castShadow = true;
  g.add(knot);
  return g;
}

function makeSnowman(mats) {
  const g = new THREE.Group();
  const snowMat = mats.snowSoft;
  // three snowballs
  const balls = [[0, 0.52, 0, 0.52], [0, 1.10, 0, 0.38], [0, 1.52, 0, 0.27]];
  for (const [x, y, z, r] of balls) ball(g, x, y, z, r, snowMat);
  // coal buttons and face on the camera-facing side
  for (const [y, z, r] of [[0.48, 0.48, 0.045], [0.67, 0.52, 0.042], [0.84, 0.47, 0.038]])
    ball(g, 0, y, z, r, mats.coal);
  for (const sx of [-0.09, 0.09]) ball(g, sx, 1.57, 0.245, 0.032, mats.coal);
  for (let i = -2; i <= 2; i++)
    ball(g, i * 0.055, 1.44 - Math.abs(i) * 0.015, 0.256, 0.022, mats.coal);
  // carrot nose
  const nose = new THREE.Mesh(new THREE.ConeGeometry(0.060, 0.30, 12), mats.carrot);
  nose.rotation.x = Math.PI / 2;
  nose.position.set(0, 1.50, 0.39);
  g.add(nose);
  // scarf around the neck, with a hanging tail
  const scarf = new THREE.Mesh(new THREE.TorusGeometry(0.27, 0.065, 10, 28), mats.red);
  scarf.rotation.x = Math.PI / 2;
  scarf.position.y = 1.30;
  scarf.castShadow = true;
  g.add(scarf);
  const tail = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.50, 0.055), mats.red);
  tail.position.set(0.19, 1.03, 0.39);
  tail.rotation.z = -0.18;
  tail.castShadow = true;
  g.add(tail);
  // twig arms
  const twigA = new THREE.Vector3(-0.38, 1.02, 0.02), twigB = new THREE.Vector3(-0.90, 1.20, 0.06);
  const twigC = new THREE.Vector3(0.38, 1.02, 0.02), twigD = new THREE.Vector3(0.88, 1.14, 0.06);
  rod(g, twigA, twigB, 0.035, mats.twig);
  rod(g, twigC, twigD, 0.035, mats.twig);
  rod(g, new THREE.Vector3(-0.66, 1.12, 0.04), new THREE.Vector3(-0.84, 1.41, 0.04), 0.026, mats.twig);
  rod(g, new THREE.Vector3(0.64, 1.08, 0.04), new THREE.Vector3(0.84, 1.36, 0.04), 0.026, mats.twig);
  // red winter hat
  const hat = new THREE.Mesh(new THREE.ConeGeometry(0.25, 0.46, 18, 1), mats.red);
  hat.position.set(0.02, 1.94, 0);
  hat.rotation.z = -0.16;
  hat.castShadow = true;
  g.add(hat);
  const brim = new THREE.Mesh(new THREE.TorusGeometry(0.25, 0.055, 10, 26), mats.fur);
  brim.rotation.x = Math.PI / 2;
  brim.position.set(0.01, 1.75, 0);
  g.add(brim);
  ball(g, 0.115, 2.21, 0, 0.075, mats.fur);
  // holly on the hat band
  ball(g, -0.15, 1.85, 0.20, 0.055, mats.greenLeaf);
  ball(g, -0.22, 1.81, 0.13, 0.048, mats.greenLeaf);
  ball(g, -0.18, 1.88, 0.22, 0.036, mats.berry);
  return g;
}

// ------------------------------------------------------------ whole scene ---
export function buildHoliday() {
  const group = new THREE.Group();
  group.name = "christmas";
  const rng = mulberry(12252026);

  const mats = {
    snow: new THREE.MeshStandardMaterial({ color: 0x9FB9CF, roughness: 0.88, metalness: 0 }),
    snowSoft: new THREE.MeshStandardMaterial({ color: 0x99B4CB, roughness: 0.95 }),
    fir: new THREE.MeshStandardMaterial({ color: 0x1D6445, roughness: 0.92, flatShading: true }),
    firDark: new THREE.MeshStandardMaterial({ color: 0x124A34, roughness: 0.94, flatShading: true }),
    trunk: new THREE.MeshStandardMaterial({ color: 0x52321C, roughness: 0.95 }),
    star: new THREE.MeshStandardMaterial({ color: 0xFFD36E, metalness: 0.45, roughness: 0.25,
      emissive: 0xB57A12, emissiveIntensity: 0.55 }),
    gold: new THREE.MeshStandardMaterial({ color: 0xE8B64A, metalness: 0.5, roughness: 0.3 }),
    goldLight: new THREE.MeshStandardMaterial({ color: 0xFFE39A, metalness: 0.3, roughness: 0.3,
      emissive: 0x8E6415, emissiveIntensity: 0.35 }),
    red: new THREE.MeshStandardMaterial({ color: 0xC93238, roughness: 0.55 }),
    berry: new THREE.MeshStandardMaterial({ color: 0xE24852, roughness: 0.5 }),
    blue: new THREE.MeshStandardMaterial({ color: 0x4EA7E8, roughness: 0.4,
      emissive: 0x0A2D4A, emissiveIntensity: 0.4 }),
    greenLeaf: new THREE.MeshStandardMaterial({ color: 0x2D8954, roughness: 0.7 }),
    coal: new THREE.MeshStandardMaterial({ color: 0x15151A, roughness: 0.8 }),
    carrot: new THREE.MeshStandardMaterial({ color: 0xE87918, roughness: 0.65 }),
    twig: new THREE.MeshStandardMaterial({ color: 0x6D4728, roughness: 0.95 }),
    fur: new THREE.MeshStandardMaterial({ color: 0xFFFDF7, roughness: 0.9 }),
    glowMap: softDotTexture(),
  };
  mats.glowMap.colorSpace = THREE.NoColorSpace;

  // ---- night-sky dome, moon and its glow -------------------------------
  const sky = new THREE.Mesh(
    new THREE.SphereGeometry(68, 40, 20),
    new THREE.MeshBasicMaterial({ map: skyTexture(), side: THREE.BackSide, depthWrite: false,
      fog: false, toneMapped: false }),
  );
  sky.renderOrder = -10;
  group.add(sky);
  const moon = new THREE.Mesh(new THREE.SphereGeometry(1.8, 32, 24),
    new THREE.MeshBasicMaterial({ color: 0xFFF2C4, fog: false, toneMapped: false }));
  moon.position.set(-19, 17, -34);
  group.add(moon);
  const moonGlow = new THREE.Sprite(new THREE.SpriteMaterial({
    map: mats.glowMap, color: 0xFFE9AF, transparent: true, opacity: 0.42,
    depthWrite: false, blending: THREE.AdditiveBlending, fog: false,
  }));
  moonGlow.position.copy(moon.position);
  moonGlow.scale.setScalar(15);
  group.add(moonGlow);

  // ---- a big hero tree and a ring of smaller firs -----------------------
  // Positions are chosen so the whole copse sits inside the default camera
  // framing (the board is 8 squares across; these are all safely beyond it).
  const positions = [
    [0.0, -11.5, 2.5], [-3.8, -9.7, 2.5], [3.8, -9.8, 2.5],
    [-5.3, -7.5, 2.9], [5.4, -7.6, 2.9],
  ];
  for (const [x, z, h] of positions) {
    const tree = makeTree(h, rng, mats);
    tree.position.set(x, GROUND_Y, z);
    tree.rotation.y = rng() * TAU;
    group.add(tree);
  }

  // ---- presents tucked around the trees / board -------------------------
  const boxes = [
    new THREE.MeshStandardMaterial({ color: 0xB5222D, roughness: 0.55 }),
    new THREE.MeshStandardMaterial({ color: 0x1E6A49, roughness: 0.6 }),
    new THREE.MeshStandardMaterial({ color: 0xD9A535, roughness: 0.5 }),
    new THREE.MeshStandardMaterial({ color: 0x2E6BA8, roughness: 0.55 }),
    new THREE.MeshStandardMaterial({ color: 0x7A2E5E, roughness: 0.55 }),
  ];
  const ribbons = [
    new THREE.MeshStandardMaterial({ color: 0xF0C85A, roughness: 0.35, metalness: 0.35 }),
    new THREE.MeshStandardMaterial({ color: 0xFFF8EA, roughness: 0.5 }),
    new THREE.MeshStandardMaterial({ color: 0xC02C36, roughness: 0.45 }),
  ];
  const giftSpots = [
    [-6.2, -6.6, 1.05], [-5.5, -8.8, 0.90], [6.0, -6.7, 1.05],
    [6.5, -8.5, 0.90], [2.6, -9.2, 0.95], [-2.6, -9.0, 0.85],
    [5.9, -4.8, 0.80], [-7.0, -8.0, 0.80],
  ];
  for (const [x, z, s] of giftSpots) {
    const w = s * (0.80 + rng() * 0.28), h = s * (0.62 + rng() * 0.30), d = s * (0.80 + rng() * 0.25);
    const gift = makeGift(w, h, d, boxes, ribbons, rng);
    gift.position.set(x, GROUND_Y, z);
    gift.rotation.y = rng() * TAU;
    group.add(gift);
  }

  // ---- snowman friend in the left foreground ----------------------------
  const snowman = makeSnowman(mats);
  snowman.position.set(-5.9, GROUND_Y, -5.0);
  snowman.rotation.y = 0.28;
  snowman.scale.setScalar(0.95);
  group.add(snowman);

  // ---- soft, low snow drifts around the field ---------------------------
  for (let i = 0; i < 16; i++) {
    const a = rng() * TAU, r = 6.0 + rng() * 6.0;
    const drift = new THREE.Mesh(new THREE.SphereGeometry(0.6 + rng() * 1.2, 14, 8), mats.snowSoft);
    drift.scale.y = 0.16 + rng() * 0.08;
    drift.position.set(Math.cos(a) * r, GROUND_Y + 0.005, Math.sin(a) * r);
    drift.receiveShadow = true;
    group.add(drift);
  }

  // ---- fairy lights and fir garland around the frame --------------------
  const bulbs = [], bulbColors = [], glows = [];
  const palettes = [0xff4b3f, 0xffd166, 0x59d38c, 0x74bfff, 0xff8fbd];
  const R = 4.93;
  const edges = [
    [[-4.72, -R], [4.72, -R]], [[R, -4.72], [R, 4.72]],
    [[4.72, R], [-4.72, R]], [[-R, 4.72], [-R, -4.72]],
  ];
  const wireMat = new THREE.MeshStandardMaterial({ color: 0x123824, roughness: 0.9 });
  edges.forEach(([a, b], edgeIndex) => {
    const pts = [];
    for (let i = 0; i <= 12; i++) {
      const t = i / 12;
      const x = a[0] + (b[0] - a[0]) * t, z = a[1] + (b[1] - a[1]) * t;
      const sag = Math.sin(Math.PI * t) * 0.055;
      pts.push(new THREE.Vector3(x, 0.405 - sag, z));
    }
    const tube = new THREE.Mesh(new THREE.TubeGeometry(
      new THREE.CatmullRomCurve3(pts), 40, 0.018, 5, false), wireMat);
    group.add(tube);
    for (let i = 0; i < 14; i++) {
      const t = (i + 0.5) / 14;
      const x = a[0] + (b[0] - a[0]) * t, z = a[1] + (b[1] - a[1]) * t;
      const sag = Math.sin(Math.PI * t) * 0.055;
      const pos = new THREE.Vector3(x, 0.385 - sag, z);
      bulbs.push(pos);
      bulbColors.push(palettes[(i + edgeIndex * 2) % palettes.length]);
      glows.push(pos.clone());
    }
  });
  const bulbGeo = new THREE.SphereGeometry(0.055, 10, 8);
  const bulbMat = new THREE.MeshBasicMaterial({ toneMapped: false });
  const inst = new THREE.InstancedMesh(bulbGeo, bulbMat, bulbs.length);
  const dummy = new THREE.Object3D();
  bulbs.forEach((p, i) => {
    dummy.position.copy(p);
    dummy.updateMatrix();
    inst.setMatrixAt(i, dummy.matrix);
    inst.setColorAt(i, new THREE.Color(bulbColors[i]));
  });
  inst.instanceMatrix.needsUpdate = true;
  if (inst.instanceColor) inst.instanceColor.needsUpdate = true;
  group.add(inst);
  const glowGeo = new THREE.BufferGeometry().setFromPoints(glows);
  const glowColors = new Float32Array(glows.length * 3);
  glows.forEach((_, i) => {
    const c = new THREE.Color(bulbColors[i]);
    glowColors.set([c.r, c.g, c.b], i * 3);
  });
  glowGeo.setAttribute("color", new THREE.BufferAttribute(glowColors, 3));
  const glowMat = new THREE.PointsMaterial({
    map: mats.glowMap, size: 0.46, sizeAttenuation: true, vertexColors: true,
    transparent: true, opacity: 0.65, depthWrite: false, blending: THREE.AdditiveBlending,
    toneMapped: false,
  });
  const lightGlow = new THREE.Points(glowGeo, glowMat);
  lightGlow.frustumCulled = false;
  group.add(lightGlow);

  // ---- warm and cool local lights ---------------------------------------
  const warm = new THREE.PointLight(0xffb66b, 18, 28, 2);
  warm.position.set(-7.5, 4.2, -6.4);
  group.add(warm);
  const cool = new THREE.PointLight(0x8ab8ff, 12, 34, 2);
  cool.position.set(7.5, 5.0, 2.5);
  group.add(cool);
  const starLight = new THREE.PointLight(0xffd27a, 9, 12, 2);
  starLight.position.set(0.0, 5.0, -11.0);
  group.add(starLight);

  // ---- falling snow ------------------------------------------------------
  const SNOW_N = 1700;
  const snowPos = new Float32Array(SNOW_N * 3);
  const snowBase = new Float32Array(SNOW_N);
  const snowPhase = new Float32Array(SNOW_N);
  const snowDrift = new Float32Array(SNOW_N);
  const snowSpeed = new Float32Array(SNOW_N);
  const snowRange = 19;
  for (let i = 0; i < SNOW_N; i++) {
    snowBase[i] = (rng() - 0.5) * 34;
    snowPos[i * 3] = snowBase[i];
    snowPos[i * 3 + 1] = rng() * snowRange - 0.2;
    snowPos[i * 3 + 2] = (rng() - 0.5) * 34;
    snowPhase[i] = rng() * TAU;
    snowDrift[i] = 0.10 + rng() * 0.28;
    snowSpeed[i] = 0.35 + rng() * 0.65;
  }
  const snowGeo = new THREE.BufferGeometry();
  snowGeo.setAttribute("position", new THREE.BufferAttribute(snowPos, 3));
  const snowMat = new THREE.PointsMaterial({
    map: mats.glowMap, color: 0xffffff, size: 0.085, sizeAttenuation: true,
    transparent: true, opacity: 0.88, depthWrite: false, alphaTest: 0.02,
  });
  const snow = new THREE.Points(snowGeo, snowMat);
  snow.frustumCulled = false;
  group.add(snow);

  const update = (dt, elapsed) => {
    // gentle twinkle on the fairy-light halos
    glowMat.opacity = 0.58 + 0.12 * Math.sin(elapsed * 2.2);
    // falling snow; it wraps around the whole field
    for (let i = 0; i < SNOW_N; i++) {
      const j = i * 3;
      snowPos[j + 1] -= snowSpeed[i] * dt;
      if (snowPos[j + 1] < -0.2) snowPos[j + 1] = snowRange - 0.2;
      snowPos[j] = snowBase[i] + Math.sin(elapsed * 0.55 + snowPhase[i]) * snowDrift[i];
    }
    snowGeo.attributes.position.needsUpdate = true;
  };

  return { group, update };
}
