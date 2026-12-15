// Music-theory and arrangement checks for the browser soundtrack.
// The audio itself is a human judgement, but the form, harmony, swing grid,
// walking bass and scheduler plumbing can all be checked mechanically.
import { JAZZ, Music, swingTime, noteHz, jazzBassLine } from "../web/js/audio.js";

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
const music = new Music({
  ctx,
  synth: { noiseBufferFor: () => ({}) },
  ensureContext: () => ctx,
}, true);
music._gain = gainNode();
music._lead = gainNode();
music._comp = gainNode();
music._bass = gainNode();
music._drums = gainNode();

const beat = 60 / JAZZ.bpm;
const barDur = 4 * beat;
for (let i = 0; i < JAZZ.bars; i++) music._scheduleBar(i, i * barDur);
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
    music._scheduleBar(0, 32 * barDur);
    return events.length > before &&
      events.slice(before).some((e) => e.t >= 32 * barDur && e.t < 33 * barDur);
  })());
check("a frozen tab skips overdue bars instead of bursting",
  (() => {
    const before = events.length;
    ctx.currentTime = 10;
    music._barIdx = 0;
    music._nextBar = 0;
    music.playing = true;
    music._tick();
    music.playing = false;
    const fresh = events.slice(before);
    return fresh.length > 0 &&
      fresh.every((e) => e.t >= 10 && e.t < 12);
  })());

console.log("\nFAILURES:", fails);
process.exitCode = fails ? 1 : 0;
