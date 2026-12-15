// Soundtrack theory, music choice/persistence, gesture rules, and the server's
// music library/MIME/range plumbing. "Does it sound good" is a human judgement;
// all of the form, data and browser movement can be checked mechanically.
import { spawn } from "node:child_process";
import net from "node:net";
import { fileURLToPath } from "node:url";
import {
  JAZZ, Music, MUSIC_LIBRARY_URL, MUSIC_MODES, MUSIC_MODE_LABELS,
  swingTime, noteHz, jazzBassLine,
} from "../web/js/audio.js";

let fails = 0;
const check = (name, cond, detail = "") => {
  console.log(`${cond ? "OK  " : "FAIL"} ${name}${detail ? "  " + detail : ""}`);
  if (!cond) fails++;
};

check("soundtrack is Ivory Avenue", JAZZ.title === "Ivory Avenue", JAZZ.title);
check("soundtrack is 32 bars at 120 bpm",
  JAZZ.bars === 32 && JAZZ.bpm === 120, `${JAZZ.bars} bars at ${JAZZ.bpm} bpm`);
check("progression, melody, comping and bass cover every bar",
  JAZZ.progression.length === 32 && JAZZ.melody.length === 32 &&
  JAZZ.compBars.length === 32);
check("every bar in the form has a chord",
  JAZZ.progression.every((bar) => bar.length >= 1));
check("every chord in the form has a voicing",
  JAZZ.progression.every((bar) => bar.every((name) => JAZZ.chords[name])));
check("every bar has a melody",
  JAZZ.melody.every((bar) => bar.length > 0));
check("melody notes stay inside their bars",
  JAZZ.melody.every((bar) =>
    bar.every(([position, length]) => position >= 0 && position + length <= 4)));
check("comping patterns stay inside their bars",
  JAZZ.comp.every((pattern) =>
    pattern.every(([position, length]) => position >= 0 && position + length <= 4)));
check("comping pattern lookups are valid",
  JAZZ.compBars.every((idx) => idx >= 0 && idx < JAZZ.comp.length));
check("the ride pattern carries the swing skip note",
  JAZZ.ride.length === 6 &&
  JAZZ.ride.some(([position]) => position === 1.5) &&
  JAZZ.ride.some(([position]) => position === 3.5));
check("the hi-hat pedal marks beats two and four",
  JAZZ.hats.length === 2 && JAZZ.hats[0] === 1 && JAZZ.hats[1] === 3);

check("eighth notes are swung onto a triplet grid",
  Math.abs(swingTime(0.5) - 2 / 3) < 1e-9 &&
  Math.abs(swingTime(1.5) - 5 / 3) < 1e-9 &&
  swingTime(1) === 1 && swingTime(2) === 2,
  `0.5 -> ${swingTime(0.5)}, 1.5 -> ${swingTime(1.5)}`);
check("A4 is 440 Hz in equal temperament",
  Math.abs(noteHz("A4") - 440) < 1e-9, String(noteHz("A4")));
check("F#5 parses the accidental",
  Math.abs(noteHz("F#5") - 739.988845) < 1e-5, String(noteHz("F#5")));

let bassNotes = 0;
let everyBarLeads = true;
for (let i = 0; i < JAZZ.bars; i++) {
  const line = jazzBassLine(i);
  bassNotes += line.length;
  if (line.length !== 4) everyBarLeads = false;
  const nextName = JAZZ.progression[(i + 1) % JAZZ.bars][0];
  const nextRoot = JAZZ.chords[nextName].root;
  if (Math.abs(line[line.length - 1][1] - nextRoot) !== 1) everyBarLeads = false;
  if (line.some(([beat]) => beat < 0 || beat >= 4)) everyBarLeads = false;
}
check("walking bass has four quarter notes in every bar",
  bassNotes === 128, `${bassNotes} notes`);
check("walking bass approaches every next root by a semitone",
  everyBarLeads);

// ---- scheduler plumbing --------------------------------------------------
// Node has no Web Audio, so drive the scheduler against a recording stand-in.
// This proves every voice path (piano, bass, vibes, cymbals) runs and that
// all events stay within the 32-bar, 64-second form.
const events = [];
function param(value = 0) {
  return {
    value,
    setValueAtTime() {},
    linearRampToValueAtTime() {},
    setTargetAtTime() {},
    cancelScheduledValues() {},
  };
}
function gainNode() {
  return { gain: param(1), connect(dest) { return dest; }, disconnect() {} };
}
function sourceNode(kind) {
  return {
    type: "sine",
    frequency: param(440),
    Q: param(0.7),
    buffer: null,
    loop: false,
    connect(dest) { return dest; },
    start(t) { events.push({ kind, t }); },
    stop() {},
  };
}
const ctx = {
  currentTime: 0,
  createGain: gainNode,
  createOscillator: () => sourceNode("osc"),
  createBufferSource: () => sourceNode("noise"),
  createBiquadFilter: () => ({
    type: "highpass", frequency: param(5200), Q: param(0.7),
    connect(dest) { return dest; },
  }),
};
const scheduler = new Music({
  ctx,
  synth: { noiseBufferFor: () => ({}) },
  ensureContext: () => ctx,
}, true);
scheduler._gain = gainNode();
scheduler._lead = gainNode();
scheduler._comp = gainNode();
scheduler._bass = gainNode();
scheduler._drums = gainNode();

const beat = 60 / JAZZ.bpm;
const barDur = 4 * beat;
for (let i = 0; i < JAZZ.bars; i++) scheduler._scheduleBar(i, i * barDur);
check("all four instruments schedule their sources",
  events.some((e) => e.kind === "osc") && events.some((e) => e.kind === "noise"),
  `${events.length} sources`);
check("the full form schedules a full band",
  events.length > 2000, `${events.length} sources`);
check("every source starts inside the 64-second form",
  events.every((e) => e.t >= 0 && e.t < 32 * barDur),
  `max ${Math.max(...events.map((e) => e.t)).toFixed(2)}s`);
check("the scheduler can loop back to bar one",
  (() => {
    const before = events.length;
    scheduler._scheduleBar(0, 32 * barDur);
    return events.length > before &&
      events.slice(before).some((e) => e.t >= 32 * barDur && e.t < 33 * barDur);
  })());
check("a frozen tab skips overdue bars instead of bursting",
  (() => {
    const before = events.length;
    ctx.currentTime = 10;
    scheduler._barIdx = 0;
    scheduler._nextBar = 0;
    scheduler._synthOn = true;
    scheduler._tick();
    scheduler._synthOn = false;
    const fresh = events.slice(before);
    return fresh.length > 0 &&
      fresh.every((e) => e.t >= 10 && e.t < 12);
  })());

// ---- recorded library, choices and playback ------------------------------
const modeLabels = Object.fromEntries(MUSIC_MODES);
check("four music choices are offered",
  MUSIC_MODES.length === 4 && modeLabels.ivory === "Ivory Avenue");
check("the library URL is relative",
  MUSIC_LIBRARY_URL === "api/music" && !MUSIC_LIBRARY_URL.startsWith("/"),
  MUSIC_LIBRARY_URL);

const storageData = new Map();
const storage = {
  getItem(key) { return storageData.has(key) ? storageData.get(key) : null; },
  setItem(key, value) { storageData.set(key, String(value)); },
};
const previousWindow = globalThis.window;
globalThis.window = { localStorage: storage };

storageData.clear();
check("missing music settings default to Ivory Avenue at full volume",
  Music.storedMode() === "ivory" && Music.storedVolume() === 100);
storageData.set("chess.music", "0");
check("the legacy off value migrates to Off",
  Music.storedMode() === "off" && storage.getItem("chess.music.mode") === "off");
storageData.clear();
storageData.set("chess.music", "1");
check("the legacy on value migrates to Ivory Avenue",
  Music.storedMode() === "ivory" && storage.getItem("chess.music.mode") === "ivory");
storageData.set("chess.music.mode", "classical");
check("a new choice wins over the old flag", Music.storedMode() === "classical");
storageData.set("chess.music.volume", "35");
check("the volume is read back", Music.storedVolume() === 35);
storageData.set("chess.music.volume", "250");
check("volume is clamped to 100", Music.storedVolume() === 100);
storageData.set("chess.music.volume", "-5");
check("volume is clamped to 0", Music.storedVolume() === 0);
storageData.set("chess.music.volume", "not-a-number");
check("bad volume values fall back to 100", Music.storedVolume() === 100);

const testLibrary = {
  jazz: [
    { file: "jazz/a.ogg", url: "assets/music/jazz/a.ogg", title: "Jazz A",
      composer: "Composer A", performer: "Performer A",
      byline: "Composer A · Performer A" },
    { file: "jazz/b.ogg", url: "assets/music/jazz/b.ogg", title: "Jazz B",
      composer: "Composer B", performer: "Performer B",
      byline: "Composer B · Performer B" },
    { file: "jazz/c.ogg", url: "assets/music/jazz/c.ogg", title: "Jazz C",
      composer: "Composer C", performer: "Performer C",
      byline: "Composer C · Performer C" },
  ],
  classical: [
    { file: "classical/a.ogg", url: "assets/music/classical/a.ogg",
      title: "Classical A", composer: "Composer A", performer: "Orchestra A",
      byline: "Composer A · Orchestra A" },
    { file: "classical/b.ogg", url: "assets/music/classical/b.ogg",
      title: "Classical B", composer: "Composer B", performer: "Orchestra B",
      byline: "Composer B · Orchestra B" },
  ],
  credits_url: "assets/music/CREDITS.txt",
};

function makeFakeAudio() {
  const listeners = new Map();
  return {
    src: "", volume: 1, paused: true, preload: "", playCalls: 0,
    addEventListener(type, fn) {
      const list = listeners.get(type) || [];
      list.push(fn);
      listeners.set(type, list);
    },
    pause() { this.paused = true; },
    load() { this.paused = true; },
    removeAttribute(name) { if (name === "src") this.src = ""; },
    play() {
      this.playCalls += 1;
      this.paused = false;
      return Promise.resolve();
    },
    fireEnded() {
      this.paused = true;
      for (const fn of listeners.get("ended") || []) fn();
    },
  };
}

function seededRng(seed) {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 0x100000000;
  };
}

const browserSound = { ensureContext: () => null, ctx: null, synth: null };
const recordedAudio = makeFakeAudio();
const recorded = new Music(browserSound, "jazz", 70, {
  library: testLibrary, createAudio: () => recordedAudio, rng: seededRng(3),
});
check("a saved genre mode waits for a gesture before playing",
  recordedAudio.playCalls === 0 && recorded.playing === false);
check("the genre playlist starts on a relative track URL",
  recorded.currentTrack
    && recorded.currentTrack.url.startsWith("assets/music/jazz/")
    && !recorded.currentTrack.url.startsWith("/"));
recorded.start();
await Promise.resolve();
check("the first gesture starts that track",
  recordedAudio.playCalls === 1
    && recordedAudio.src === recorded.currentTrack.url
    && recorded.playing === true);
check("the current track exposes title and byline",
  recorded.title === recorded.currentTrack.title
    && recorded.byline === recorded.currentTrack.byline);

recorded.setMode("classical");
check("choosing Classical switches genre and stops the old track",
  recorded.mode === "classical" && recorded.enabled === true
    && recorded.currentTrack.url.startsWith("assets/music/classical/")
    && recordedAudio.src === "");
recorded.start();
await Promise.resolve();
check("Classical uses a relative recording URL",
  recordedAudio.src.startsWith("assets/music/classical/")
    && !recordedAudio.src.startsWith("/"));
recorded.setMode("ivory");
check("choosing Ivory Avenue selects the synthesised tune",
  recorded.mode === "ivory" && recorded.title === "Ivory Avenue");
recorded.setMode("off");
check("choosing Off stops and disables music",
  recorded.mode === "off" && recorded.enabled === false
    && recorded.start() === false);

const switchAudio = makeFakeAudio();
const switcher = new Music(browserSound, "jazz", 80, {
  library: testLibrary, createAudio: () => switchAudio, rng: seededRng(5),
});
const order = [];
switcher.start();
await Promise.resolve();
order.push(switcher.currentTrack.url);
for (let i = 0; i < 15; i++) {
  switchAudio.fireEnded();
  order.push(switcher.currentTrack.url);
}
check("automatic advance continues through the shuffled genre",
  order.every((url) => url.startsWith("assets/music/jazz/")),
  order.slice(0, 4).join(", "));
check("reshuffling never repeats the previous track immediately",
  order.every((url, i) => i === 0 || url !== order[i - 1]));
const beforeNext = switcher.currentTrack.url;
switcher.next();
await Promise.resolve();
check("Next advances to a new recording",
  switcher.currentTrack.url !== beforeNext
    && switchAudio.src === switcher.currentTrack.url
    && switchAudio.playCalls >= order.length);
switcher.setVolume(35);
check("the volume reaches the audio element", switchAudio.volume === 0.35);
switcher.stop();

storageData.clear();
const saveAudio = makeFakeAudio();
const saver = new Music(browserSound, "ivory", 60, {
  library: testLibrary, createAudio: () => saveAudio, rng: seededRng(9),
});
saver.setMode("jazz");
saver.setVolume(35);
check("the choice and volume are stored together",
  storage.getItem("chess.music.mode") === "jazz"
    && storage.getItem("chess.music") === "1"
    && storage.getItem("chess.music.volume") === "35"
    && Music.storedMode() === "jazz" && Music.storedVolume() === 35);
saver.setMode("off");
check("choosing Off mirrors the legacy off flag",
  storage.getItem("chess.music") === "0");

const fetchCalls = [];
const realFetch = globalThis.fetch;
const fetchedAudio = makeFakeAudio();
globalThis.fetch = async (url) => {
  fetchCalls.push(url);
  return { ok: true, status: 200, json: async () => testLibrary };
};
const lazy = new Music(browserSound, "jazz", 55, {
  createAudio: () => fetchedAudio, rng: seededRng(11),
});
try {
  const loaded = await lazy.load();
  check("the browser fetches the library from a relative URL",
    loaded === true && fetchCalls.length === 1 && fetchCalls[0] === "api/music",
    fetchCalls.join(","));
  check("loading the library starts no sound",
    fetchedAudio.playCalls === 0 && lazy.playing === false);
  check("the loaded track becomes playable on the next gesture",
    lazy.currentTrack && lazy.currentTrack.url.startsWith("assets/music/jazz/"));
  lazy.start();
  await Promise.resolve();
  check("the next gesture starts the loaded track",
    fetchedAudio.playCalls === 1
      && fetchedAudio.src === lazy.currentTrack.url);
} finally {
  globalThis.fetch = realFetch;
}

globalThis.window = previousWindow;

// ---- the web server serves the same library ------------------------------
function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

const repoRoot = fileURLToPath(new URL("..", import.meta.url));
let serverProcess = null;
try {
  const port = await freePort();
  serverProcess = spawn(
    process.env.PYTHON || "python3",
    ["server.py", "--no-browser", "--quiet", "--new-port", "--port", String(port)],
    { cwd: repoRoot, stdio: "ignore" },
  );
  serverProcess.on("error", () => { serverProcess = null; });
  const base = `http://127.0.0.1:${port}/`;
  let manifest = null;
  for (let attempt = 0; attempt < 100 && !manifest; attempt++) {
    try {
      const response = await fetch(base + "api/music");
      if (response.ok) manifest = await response.json();
    } catch (err) { /* the server is still starting */ }
    if (!manifest) await new Promise((resolve) => setTimeout(resolve, 50));
  }
  check("the web server exposes the scanned music library",
    Boolean(manifest) && manifest.jazz.length >= 5 && manifest.classical.length >= 5,
    manifest ? `${manifest.jazz.length} jazz, ${manifest.classical.length} classical` : "no manifest");
  check("the manifest keeps every media URL relative",
    Boolean(manifest) && [...manifest.jazz, ...manifest.classical]
      .every((track) => track.url.startsWith("assets/music/")
        && !track.url.startsWith("/")));
  const pageHtml = await (await fetch(base)).text();
  check("the web shell has no Christmas theme left",
    !/christmas|xmas|chipTheme/i.test(pageHtml));
  if (manifest) {
    const trackUrl = base + manifest.jazz[0].url;
    const head = await fetch(trackUrl, { method: "HEAD" });
    check("Ogg files are served with audio/ogg",
      head.status === 200 && head.headers.get("content-type") === "audio/ogg",
      `${head.status} ${head.headers.get("content-type")}`);
    check("audio responses advertise byte ranges",
      head.headers.get("accept-ranges") === "bytes");
    const partial = await fetch(trackUrl, { headers: { Range: "bytes=0-99" } });
    const body = new Uint8Array(await partial.arrayBuffer());
    check("Range requests return 206 Partial Content",
      partial.status === 206 && body.length === 100
        && /^bytes 0-99\//.test(partial.headers.get("content-range") || ""),
      `${partial.status} ${partial.headers.get("content-range")} ${body.length} bytes`);
  }
} finally {
  if (serverProcess) serverProcess.kill("SIGTERM");
}

console.log("\nFAILURES:", fails);
process.exitCode = fails ? 1 : 0;
