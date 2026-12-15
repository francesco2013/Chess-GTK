// Sound for the browser build.
//
// Move cues and Ivory Avenue are generated from oscillators and noise with the
// Web Audio API. The recorded jazz and classical tracks are the shared Ogg
// files in assets/music, loaded one at a time through HTMLAudioElement. Call
// unlock()/start() from a user gesture (browsers refuse to start audio
// otherwise); a saved on-mode waits for that gesture.

import { getLanguage, t } from "./i18n.js";

const PREF_KEY = "chess.sound";

const CUES = {
  // quiet wooden tick for picking a piece up
  select: { gain: 0.18, build: (s, t) => { s.noise(t, 0.022, 2400, 0.9); } },
  // piece set down on the board
  move: {
    gain: 0.5,
    build: (s, t) => {
      s.noise(t, 0.046, 1500, 1.0);
      s.tone(t, 152, 0.075, 0.35, "sine", 92);
    },
  },
  // a heavier, lower thud: something was taken
  capture: {
    gain: 0.62,
    build: (s, t) => {
      s.noise(t, 0.085, 820, 1.1);
      s.tone(t, 96, 0.13, 0.5, "sine", 70);
      s.tone(t, 210, 0.06, 0.18, "triangle");
    },
  },
  // two pieces moving: king and rook
  castle: {
    gain: 0.5,
    build: (s, t) => {
      s.noise(t, 0.04, 1500, 0.9);
      s.tone(t, 150, 0.06, 0.3, "sine", 95);
      s.noise(t + 0.085, 0.05, 1700, 0.9);
      s.tone(t + 0.085, 170, 0.07, 0.3, "sine", 110);
    },
  },
  // attention, but not alarming
  check: {
    gain: 0.42,
    build: (s, t) => {
      s.tone(t, 1245, 0.16, 0.5, "triangle");
      s.tone(t + 0.02, 1867, 0.12, 0.22, "sine");
    },
  },
  promote: {
    gain: 0.45,
    build: (s, t) => {
      [523.25, 659.25, 783.99].forEach((hz, i) => {
        s.tone(t + i * 0.085, hz, 0.14, 0.4, "triangle");
      });
    },
  },
  win: {
    gain: 0.5,
    build: (s, t) => {
      [523.25, 659.25, 783.99, 1046.5].forEach((hz, i) => {
        s.tone(t + i * 0.105, hz, 0.3, 0.38, "triangle");
        s.tone(t + i * 0.105, hz * 2, 0.18, 0.08, "sine");
      });
    },
  },
  draw: {
    gain: 0.42,
    build: (s, t) => {
      [440, 349.23].forEach((hz, i) => s.tone(t + i * 0.13, hz, 0.26, 0.35, "triangle"));
    },
  },
  undo: {
    gain: 0.35,
    build: (s, t) => {
      s.tone(t, 420, 0.11, 0.32, "sine", 260);
    },
  },
  // nothing to do there
  reject: {
    gain: 0.3,
    build: (s, t) => { s.tone(t, 180, 0.09, 0.3, "square", 150); },
  },
};

class Synth {
  constructor(ctx, master) {
    this.ctx = ctx;
    this.master = master;
    this.noiseBuffer = null;
  }

  noiseBufferFor(duration) {
    if (this.noiseBuffer && this.noiseBuffer.duration >= duration) return this.noiseBuffer;
    const rate = this.ctx.sampleRate;
    const frames = Math.ceil(rate * Math.max(duration, 0.12));
    const buffer = this.ctx.createBuffer(1, frames, rate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < frames; i++) data[i] = Math.random() * 2 - 1;
    this.noiseBuffer = buffer;
    return buffer;
  }

  noise(start, duration, centre, gain) {
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBufferFor(duration);
    src.playbackRate.value = 1;
    const band = this.ctx.createBiquadFilter();
    band.type = "bandpass";
    band.frequency.value = centre;
    band.Q.value = 1.1;
    const env = this.ctx.createGain();
    env.gain.setValueAtTime(0.0001, start);
    env.gain.exponentialRampToValueAtTime(gain, start + 0.004);
    env.gain.exponentialRampToValueAtTime(0.0001, start + duration);
    src.connect(band).connect(env).connect(this.master);
    src.start(start);
    src.stop(start + duration + 0.02);
  }

  tone(start, hz, duration, gain, type = "sine", endHz = null) {
    const osc = this.ctx.createOscillator();
    osc.type = type;
    osc.frequency.setValueAtTime(hz, start);
    if (endHz) osc.frequency.exponentialRampToValueAtTime(endHz, start + duration);
    const env = this.ctx.createGain();
    env.gain.setValueAtTime(0.0001, start);
    env.gain.exponentialRampToValueAtTime(gain, start + 0.006);
    env.gain.exponentialRampToValueAtTime(0.0001, start + duration);
    osc.connect(env).connect(this.master);
    osc.start(start);
    osc.stop(start + duration + 0.02);
  }
}

export class Sound {
  constructor(enabled = true, volume = 0.5) {
    this.enabled = enabled;
    this.volume = volume;
    this.ctx = null;
    this.synth = null;
    this.played = [];          // last cue names, handy for debugging/tests
  }

  static storedPreference() {
    try {
      const raw = window.localStorage.getItem(PREF_KEY);
      return raw === null ? true : raw === "1";
    } catch (err) {
      return true;                       // private mode: just default to on
    }
  }

  persist() {
    try { window.localStorage.setItem(PREF_KEY, this.enabled ? "1" : "0"); }
    catch (err) { /* storage disabled — preference lives for this session */ }
  }

  /** Must be called from inside a user gesture before anything is audible. */
  unlock() {
    const ctx = this.ensureContext();
    if (!ctx) return false;
    if (ctx.state === "suspended") ctx.resume();
    return true;
  }

  /** Create the shared AudioContext if needed; silent until something resumes
   *  it, so it is safe to call outside a user gesture. */
  ensureContext() {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return null;
    if (!this.ctx) {
      this.ctx = new Ctx();
      const master = this.ctx.createGain();
      master.gain.value = this.volume;
      master.connect(this.ctx.destination);
      this.synth = new Synth(this.ctx, master);
    }
    return this.ctx;
  }

  setEnabled(on) {
    this.enabled = Boolean(on);
    this.persist();
    if (this.enabled) this.unlock();
  }

  toggle() {
    this.setEnabled(!this.enabled);
    return this.enabled;
  }

  play(kind) {
    if (!this.enabled) return false;
    const cue = CUES[kind];
    if (!cue) return false;
    if (!this.unlock()) return false;
    const t = this.ctx.currentTime + 0.001;
    const scale = this.volume / 0.5;
    const before = this.synth.master.gain.value;
    this.synth.master.gain.setValueAtTime(Math.min(1, cue.gain * scale), t);
    cue.build(this.synth, t);
    // restore the steady level for the next cue
    this.synth.master.gain.setValueAtTime(before, t + 0.001);
    this.played.push(kind);
    return true;
  }
}

// ---------------------------------------------------------------- music ----
// "Ivory Avenue": an original, happy 32-bar AABA swing tune in C major.
// The desktop build synthesises the same arrangement in chess_app/sound.py.
//
//  * 120 bpm, with straight eighths swung onto a triplet grid
//  * piano comping through rootless jazz voicings
//  * an upright-style walking bass approaching each new root by a semitone
//  * ride cymbal and hi-hat pedal for the classic "ding, ding-a-ding" pulse
//  * a vibraphone playing the head, whose bridge visits F#dim7
//
// Nothing is sampled or downloaded. The whole tune is scheduled live, one bar
// at a time, and loops forever. It lives on its own gain node, so the
// sound-effects toggle and the music toggle never interfere with each other.

const MUSIC_LEGACY_KEY = "chess.music";
const MUSIC_MODE_KEY = "chess.music.mode";
const MUSIC_VOLUME_KEY = "chess.music.volume";
export const MUSIC_LIBRARY_URL = "api/music";
export const MUSIC_MODES = [
  ["off", "Off"], ["jazz", "Jazz"], ["classical", "Classical"], ["ivory", "Ivory Avenue"],
];
export const MUSIC_MODE_LABELS = Object.fromEntries(MUSIC_MODES);
const MUSIC_MODE_KEYS = MUSIC_MODES.map(([key]) => key);
const MUSIC_GENRES = ["jazz", "classical"];
const MUSIC_DEFAULT_MODE = "ivory";
const MUSIC_LEVEL = 0.9;        // overall soundtrack level, kept under the cues
const JAZZ_BPM = 120;
const BEAT = 60 / JAZZ_BPM;
const BAR_BEATS = 4;
const BAR_DUR = BEAT * BAR_BEATS;

// The chord table mirrors MUSIC_CHORDS in chess_app/sound.py. `root` is a bass
// MIDI note; `voicing` is the piano's rootless right hand.
export const JAZZ = {
  title: "Ivory Avenue",
  bpm: JAZZ_BPM,
  bars: 32,
  chords: {
    Cmaj7: { root: 36, third: 4, fifth: 7, seventh: 11, voicing: [64, 67, 71, 74] },
    Am7: { root: 33, third: 3, fifth: 7, seventh: 10, voicing: [67, 72, 76] },
    Dm7: { root: 38, third: 3, fifth: 7, seventh: 10, voicing: [65, 69, 72, 76] },
    G7: { root: 43, third: 4, fifth: 7, seventh: 10, voicing: [65, 69, 71, 76] },
    Em7: { root: 40, third: 3, fifth: 7, seventh: 10, voicing: [67, 71, 74, 78] },
    A7: { root: 33, third: 4, fifth: 7, seventh: 10, voicing: [67, 71, 73, 76] },
    Fmaj7: { root: 41, third: 4, fifth: 7, seventh: 11, voicing: [64, 67, 69, 72] },
    "F#dim7": { root: 42, third: 3, fifth: 6, seventh: 9, voicing: [66, 69, 72, 75] },
  },
  // One bar per entry; two names split the bar into two-beat chords.
  // A A' | B | A, with a ii-V turnaround into the top of the loop.
  progression: [
    ["Cmaj7"], ["Am7"], ["Dm7"], ["G7"],
    ["Em7"], ["A7"], ["Dm7"], ["G7"],
    ["Cmaj7"], ["Am7"], ["Dm7"], ["G7"],
    ["Em7", "A7"], ["Dm7", "G7"], ["Cmaj7"], ["Cmaj7"],
    ["Fmaj7"], ["F#dim7"], ["Cmaj7"], ["A7"],
    ["Dm7"], ["G7"], ["Em7", "A7"], ["Dm7", "G7"],
    ["Cmaj7"], ["Am7"], ["Dm7"], ["G7"],
    ["Em7", "A7"], ["Dm7", "G7"], ["Cmaj7"], ["Dm7", "G7"],
  ],
  // [beat within the bar, length in beats, note name] — straight eighths
  // here; swingTime() gives them their lilt when they are scheduled.
  melody: [
    // A
    [[0.0, 0.5, "E5"], [0.5, 0.5, "G5"], [1.0, 1.5, "B5"], [2.5, 0.5, "A5"], [3.0, 1.0, "G5"]],
    [[0.0, 0.5, "E5"], [0.5, 0.5, "C5"], [1.0, 1.0, "A4"], [2.0, 0.5, "C5"], [2.5, 0.5, "E5"], [3.0, 1.0, "G5"]],
    [[0.0, 0.5, "F5"], [0.5, 0.5, "E5"], [1.0, 1.0, "D5"], [2.0, 0.5, "A4"], [2.5, 0.5, "C5"], [3.0, 1.0, "D5"]],
    [[0.0, 1.0, "B4"], [1.0, 0.5, "D5"], [1.5, 0.5, "F5"], [2.0, 1.0, "E5"], [3.0, 1.0, "D5"]],
    [[0.0, 0.5, "G5"], [0.5, 0.5, "E5"], [1.0, 1.0, "B4"], [2.0, 0.5, "D5"], [2.5, 0.5, "E5"], [3.0, 1.0, "G5"]],
    [[0.0, 0.5, "E5"], [0.5, 0.5, "C#5"], [1.0, 1.5, "A4"], [2.5, 0.5, "C#5"], [3.0, 1.0, "E5"]],
    [[0.0, 1.0, "F5"], [1.0, 0.5, "D5"], [1.5, 0.5, "E5"], [2.0, 1.0, "F5"], [3.0, 0.5, "E5"], [3.5, 0.5, "C5"]],
    [[0.0, 1.5, "D5"], [1.5, 0.5, "B4"], [2.0, 0.5, "G4"], [2.5, 0.5, "A4"], [3.0, 0.5, "B4"], [3.5, 0.5, "D5"]],
    // A'
    [[0.0, 0.5, "E5"], [0.5, 0.5, "G5"], [1.0, 1.5, "B5"], [2.5, 0.5, "A5"], [3.0, 1.0, "G5"]],
    [[0.0, 0.5, "E5"], [0.5, 0.5, "C5"], [1.0, 1.0, "A4"], [2.0, 0.5, "C5"], [2.5, 0.5, "E5"], [3.0, 1.0, "G5"]],
    [[0.0, 1.0, "A4"], [1.0, 0.5, "C5"], [1.5, 0.5, "D5"], [2.0, 0.5, "F5"], [2.5, 0.5, "E5"], [3.0, 1.0, "D5"]],
    [[0.0, 1.0, "B4"], [1.0, 0.5, "D5"], [1.5, 0.5, "F5"], [2.0, 1.0, "G5"], [3.0, 0.5, "F5"], [3.5, 0.5, "D5"]],
    [[0.0, 0.5, "E5"], [0.5, 0.5, "G5"], [1.0, 1.0, "B5"], [2.0, 0.5, "A5"], [2.5, 0.5, "G5"], [3.0, 1.0, "E5"]],
    [[0.0, 0.5, "C#5"], [0.5, 0.5, "E5"], [1.0, 1.0, "G5"], [2.0, 0.5, "E5"], [2.5, 0.5, "C#5"], [3.0, 1.0, "A4"]],
    [[0.0, 0.5, "E5"], [0.5, 0.5, "G5"], [1.0, 0.5, "A5"], [1.5, 0.5, "G5"], [2.0, 1.0, "E5"], [3.0, 1.0, "C5"]],
    [[3.0, 0.5, "G5"], [3.5, 0.5, "A5"]],
    // B
    [[0.0, 1.0, "C6"], [1.0, 0.5, "A5"], [1.5, 0.5, "G5"], [2.0, 1.5, "A5"], [3.5, 0.5, "C6"]],
    [[0.0, 0.5, "F#5"], [0.5, 0.5, "A5"], [1.0, 1.0, "C6"], [2.0, 0.5, "A5"], [2.5, 0.5, "F#5"], [3.0, 1.0, "D5"]],
    [[0.0, 0.5, "E5"], [0.5, 0.5, "G5"], [1.0, 1.5, "B5"], [2.5, 0.5, "A5"], [3.0, 1.0, "G5"]],
    [[0.0, 1.0, "E5"], [1.0, 0.5, "C#5"], [1.5, 0.5, "E5"], [2.0, 1.0, "G5"], [3.0, 1.0, "E5"]],
    [[0.0, 0.5, "F5"], [0.5, 0.5, "G5"], [1.0, 1.0, "A5"], [2.0, 0.5, "F5"], [2.5, 0.5, "E5"], [3.0, 1.0, "D5"]],
    [[0.0, 1.0, "B4"], [1.0, 0.5, "D5"], [1.5, 0.5, "F5"], [2.0, 1.0, "E5"], [3.0, 1.0, "D5"]],
    [[0.0, 0.5, "E5"], [0.5, 0.5, "G5"], [1.0, 1.0, "B5"], [2.0, 0.5, "C#5"], [2.5, 0.5, "E5"], [3.0, 1.0, "G5"]],
    [[0.0, 1.0, "F5"], [1.0, 0.5, "E5"], [1.5, 0.5, "D5"], [2.0, 1.0, "B4"], [3.0, 0.5, "D5"], [3.5, 0.5, "F5"]],
    // A, home again
    [[0.0, 0.5, "E5"], [0.5, 0.5, "G5"], [1.0, 1.5, "B5"], [2.5, 0.5, "A5"], [3.0, 1.0, "G5"]],
    [[0.0, 0.5, "E5"], [0.5, 0.5, "C5"], [1.0, 0.5, "A4"], [1.5, 0.5, "C5"], [2.0, 0.5, "E5"], [2.5, 0.5, "G5"], [3.0, 1.0, "E5"]],
    [[0.0, 0.5, "F5"], [0.5, 0.5, "E5"], [1.0, 1.0, "D5"], [2.0, 0.5, "A4"], [2.5, 0.5, "C5"], [3.0, 1.0, "D5"]],
    [[0.0, 1.0, "B4"], [1.0, 0.5, "D5"], [1.5, 0.5, "F5"], [2.0, 1.0, "E5"], [3.0, 1.0, "D5"]],
    [[0.0, 0.5, "G5"], [0.5, 0.5, "E5"], [1.0, 1.0, "B4"], [2.0, 0.5, "D5"], [2.5, 0.5, "C#5"], [3.0, 1.0, "A4"]],
    [[0.0, 1.0, "D5"], [1.0, 0.5, "F5"], [1.5, 0.5, "A5"], [2.0, 0.5, "G5"], [2.5, 0.5, "F5"], [3.0, 1.0, "D5"]],
    [[0.0, 2.0, "E5"], [2.0, 1.0, "G5"], [3.0, 1.0, "C5"]],
    [[0.0, 1.0, "A4"], [1.0, 0.5, "C5"], [1.5, 0.5, "D5"], [2.0, 0.5, "F5"], [2.5, 0.5, "E5"], [3.0, 1.0, "D5"]],
  ],
  // Piano comping rhythms [beat, length] and the pattern used by each bar.
  comp: [
    [[0.0, 0.75], [1.5, 0.4], [3.0, 0.8]],
    [[0.0, 1.0], [2.0, 0.5], [3.0, 0.75]],
    [[0.5, 0.5], [1.5, 0.75], [2.5, 0.4], [3.5, 0.4]],
    [[0.0, 0.5], [1.0, 0.75], [2.5, 0.5], [3.5, 0.4]],
    [[0.0, 1.5], [2.5, 0.5], [3.5, 0.4]],
    [[0.0, 0.5], [1.5, 0.5], [2.0, 0.75], [3.5, 0.4]],
    [[1.0, 0.75], [2.5, 0.5], [3.0, 0.75]],
    [[0.0, 0.75], [2.5, 0.75]],
  ],
  compBars: [
    0, 2, 1, 3, 0, 2, 1, 4,                // A
    2, 0, 4, 3, 1, 2, 5, 4,                // A'
    0, 1, 2, 3, 4, 5, 6, 7,                // B
    0, 2, 1, 3, 0, 2, 6, 7,                // A / turnaround
  ],
  ride: [[0.0, 1.0], [1.0, 0.78], [1.5, 0.58],
         [2.0, 0.9], [3.0, 0.78], [3.5, 0.58]],
  hats: [1.0, 3.0],
};

const NOTE_SEMITONES = {
  C: 0, "C#": 1, Db: 1, D: 2, "D#": 3, Eb: 3, E: 4, F: 5,
  "F#": 6, Gb: 6, G: 7, "G#": 8, Ab: 8, A: 9, "A#": 10, Bb: 10, B: 11,
};

function midiHz(midi) {
  return 440 * 2 ** ((midi - 69) / 12);
}

/** 'F#5' -> frequency in Hz (A4 = 440), matching chess_app/sound.py. */
export function noteHz(name) {
  const pitch = name.length > 2 ? name.slice(0, 2) : name.slice(0, 1);
  const octave = Number(name.slice(pitch.length));
  return midiHz(12 * (octave + 1) + NOTE_SEMITONES[pitch]);
}

/** Map a straight score position (in beats) onto a swing triplet grid. */
export function swingTime(beat) {
  const whole = Math.floor(beat + 1e-9);
  const frac = beat - whole;
  if (frac < 0.5) return whole + frac * (4 / 3);
  return whole + 2 / 3 + (frac - 0.5) * (2 / 3);
}

/** [(chord, start beat, beats)] for a bar of one or two chords. */
function barSegments(chords) {
  if (chords.length === 1) return [[chords[0], 0, BAR_BEATS]];
  return chords.map((name, i) => [
    name, BAR_BEATS * i / chords.length, BAR_BEATS / chords.length]);
}

function chordAt(chords, position) {
  const segments = barSegments(chords);
  for (const [name, start, beats] of segments) {
    if (start <= position && position < start + beats) return name;
  }
  return segments[segments.length - 1][0];
}

function approach(root, target) {
  const below = target - 1, above = target + 1;
  return Math.abs(below - root) <= Math.abs(above - root) ? below : above;
}

/** Four quarter notes of walking bass for one bar: [beat, bass MIDI note]. */
export function jazzBassLine(barIndex) {
  const chords = JAZZ.progression[barIndex];
  const segments = barSegments(chords);
  const following = JAZZ.progression[(barIndex + 1) % JAZZ.bars][0];
  const notes = [];
  segments.forEach(([name, start, beats], i) => {
    const chord = JAZZ.chords[name];
    const nextName = i + 1 < segments.length ? segments[i + 1][0] : following;
    const nextRoot = JAZZ.chords[nextName].root;
    if (beats >= BAR_BEATS) {
      const middle = barIndex % 2 === 0
        ? [chord.third, chord.fifth] : [chord.fifth, chord.third];
      notes.push([start, chord.root], [start + 1, chord.root + middle[0]],
        [start + 2, chord.root + middle[1]],
        [start + 3, approach(chord.root, nextRoot)]);
    } else {
      notes.push([start, chord.root],
        [start + beats / 2, approach(chord.root, nextRoot)]);
    }
  });
  return notes;
}

function clampVolume(value) {
  const number = Math.round(Number(value));
  if (!Number.isFinite(number)) return 100;
  return Math.max(0, Math.min(100, number));
}

function normaliseMode(value) {
  return MUSIC_MODE_KEYS.includes(value) ? value : MUSIC_DEFAULT_MODE;
}

/** A shuffled order that never puts the previous track first again. */
class ShuffleList {
  constructor(tracks, rng = Math.random) {
    this.tracks = tracks.slice();
    this.rng = rng;
    this.lastId = null;
    this.order = [];
    this.index = 0;
    this._reshuffle();
  }

  _id(track) {
    return track ? (track.url || track.file || track.title) : null;
  }

  _reshuffle() {
    const order = this.tracks.slice();
    for (let i = order.length - 1; i > 0; i--) {
      const j = Math.floor(this.rng() * (i + 1));
      [order[i], order[j]] = [order[j], order[i]];
    }
    if (order.length > 1 && this.lastId !== null
        && this._id(order[0]) === this.lastId) {
      [order[0], order[1]] = [order[1], order[0]];
    }
    this.order = order;
    this.index = 0;
  }

  get current() {
    return this.order.length ? this.order[this.index] : null;
  }

  advance() {
    const id = this._id(this.current);
    if (id !== null) this.lastId = id;
    if (this.index + 1 < this.order.length) this.index += 1;
    else this._reshuffle();
    return this.current;
  }
}

export class Music {
  constructor(sound, mode = MUSIC_DEFAULT_MODE, volume = 100, options = {}) {
    if (typeof mode === "boolean") mode = mode ? "ivory" : "off";
    this.sound = sound;
    this.mode = normaliseMode(mode);
    this.lastMode = this.mode !== "off" ? this.mode : "ivory";
    this.volume = clampVolume(volume);
    this.library = null;
    this.libraryError = "";
    this.libraryUrl = options.libraryUrl || MUSIC_LIBRARY_URL;
    this.creditsUrl = "assets/music/CREDITS.txt";
    this.onChange = options.onChange || null;
    this._rng = options.rng || Math.random;
    this._createAudio = options.createAudio || null;
    this._playlists = {};
    this.currentTrack = null;
    this._audio = null;
    this._currentUrl = "";
    this._libraryPromise = null;
    this._pendingStart = false;

    this._synthOn = false;
    this._gain = null;
    this._lead = null;
    this._comp = null;
    this._bass = null;
    this._drums = null;
    this._lfo = null;
    this._timer = 0;
    this._nextBar = 0;
    this._barIdx = 0;

    if (options.library) this._installLibrary(options.library);
  }

  static _storage() {
    try {
      return typeof window !== "undefined" ? window.localStorage : null;
    } catch (err) {
      return null;
    }
  }

  /** The new mode key, migrating the old boolean "chess.music" value. */
  static storedMode() {
    const storage = Music._storage();
    if (!storage) return MUSIC_DEFAULT_MODE;
    let raw = null;
    try { raw = storage.getItem(MUSIC_MODE_KEY); } catch (err) { raw = null; }
    if (MUSIC_MODE_KEYS.includes(raw)) return raw;
    let legacy = null;
    try { legacy = storage.getItem(MUSIC_LEGACY_KEY); } catch (err) { legacy = null; }
    if (legacy !== null && legacy !== undefined) {
      const migrated = legacy === "0" ? "off" : "ivory";
      try { storage.setItem(MUSIC_MODE_KEY, migrated); } catch (err) { /* ignore */ }
      return migrated;
    }
    return MUSIC_DEFAULT_MODE;
  }

  static storedVolume() {
    const storage = Music._storage();
    if (!storage) return 100;
    let raw = null;
    try { raw = storage.getItem(MUSIC_VOLUME_KEY); } catch (err) { raw = null; }
    if (raw === null || raw === undefined) return 100;
    return clampVolume(raw);
  }

  static storedPreference() {
    return Music.storedMode() !== "off";
  }

  get enabled() {
    return this.mode !== "off";
  }

  get playing() {
    if (this.mode === "ivory") return this._synthOn;
    if (MUSIC_GENRES.includes(this.mode)) {
      return Boolean(this._audio && !this._audio.paused);
    }
    return false;
  }

  get title() {
    const language = getLanguage();
    if (this.mode === "off") return t("music.off", {}, language);
    if (this.mode === "ivory") return JAZZ.title;
    if (this.libraryError) return t("music.unavailable", {}, language);
    if (!this.library) return t("music.loading", {}, language);
    if (!this.currentTrack) {
      const label = (MUSIC_MODE_LABELS[this.mode]
        ? t(`music.mode.${this.mode}`, {}, language)
        : t("music.fallback", {}, language)).toLowerCase();
      return t("music.no_tracks", { genre: label }, language);
    }
    return this.currentTrack.title || t("music.untitled", {}, language);
  }

  get byline() {
    const language = getLanguage();
    if (this.mode === "off") return "";
    if (this.mode === "ivory") return t("music.byline.synth", {}, language);
    if (this.libraryError) return t("music.library_error_byline", {}, language);
    if (!this.library) return t("music.loading_short", {}, language);
    const track = this.currentTrack;
    if (!track) return "";
    if (track.byline) return track.byline;
    return [track.composer, track.performer].filter(Boolean).join(" · ");
  }

  get canNext() {
    return MUSIC_GENRES.includes(this.mode)
      && Boolean(this.library && this.library[this.mode]
        && this.library[this.mode].length);
  }

  persist() {
    try {
      const storage = Music._storage();
      storage.setItem(MUSIC_MODE_KEY, this.mode);
      storage.setItem(MUSIC_LEGACY_KEY, this.mode === "off" ? "0" : "1");
      storage.setItem(MUSIC_VOLUME_KEY, String(this.volume));
    } catch (err) { /* storage disabled — preference lives for this session */ }
  }

  _notify() {
    if (typeof this.onChange === "function") {
      try { this.onChange(); } catch (err) { /* UI errors never stop audio */ }
    }
  }

  // -- library --------------------------------------------------------------
  _installLibrary(data) {
    const source = data || {};
    this.library = {
      jazz: Array.isArray(source.jazz) ? source.jazz.slice() : [],
      classical: Array.isArray(source.classical) ? source.classical.slice() : [],
    };
    this.creditsUrl = source.credits_url || "assets/music/CREDITS.txt";
    this.libraryError = "";
    this._playlists = {};
    this._setCurrentForMode();
    this._notify();
  }

  /** Fetch the server-scanned library once. No sound starts here. */
  load() {
    if (this.library) return Promise.resolve(true);
    if (this._libraryPromise) return this._libraryPromise;
    if (typeof fetch !== "function") {
      this.library = { jazz: [], classical: [] };
      this.libraryError = "fetch unavailable";
      this._notify();
      return Promise.resolve(false);
    }
    this._libraryPromise = fetch(this.libraryUrl, { cache: "no-store" })
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json();
      })
      .then((data) => {
        this._installLibrary(data);
        if (this._pendingStart && MUSIC_GENRES.includes(this.mode)) {
          this._pendingStart = false;
          this._startRecorded();
        }
        return true;
      })
      .catch((err) => {
        this.library = { jazz: [], classical: [] };
        this.libraryError = err && err.message ? err.message : String(err);
        this.currentTrack = null;
        this._notify();
        return false;
      });
    return this._libraryPromise;
  }

  _ensurePlaylist(genre) {
    if (this._playlists[genre]) return this._playlists[genre];
    if (!this.library) return null;
    const tracks = this.library[genre] || [];
    if (!tracks.length) return null;
    const playlist = new ShuffleList(tracks, this._rng);
    this._playlists[genre] = playlist;
    return playlist;
  }

  _setCurrentForMode() {
    if (MUSIC_GENRES.includes(this.mode)) {
      const playlist = this._ensurePlaylist(this.mode);
      this.currentTrack = playlist ? playlist.current : null;
    } else {
      this.currentTrack = null;
    }
  }

  // -- choices --------------------------------------------------------------
  setMode(mode) {
    const next = normaliseMode(mode);
    if (next === this.mode) return this.mode;
    this._stopCurrent();
    if (this.mode !== "off") this.lastMode = this.mode;
    this.mode = next;
    this._setCurrentForMode();
    this.persist();
    this._notify();
    return this.mode;
  }

  setVolume(value) {
    this.volume = clampVolume(value);
    if (this.mode === "ivory" && this._gain) {
      const ctx = this.sound.ctx;
      if (ctx) {
        const target = Math.max(0.0001, MUSIC_LEVEL * this.volume / 100);
        const t = ctx.currentTime + 0.02;
        const gain = this._gain.gain;
        gain.cancelScheduledValues(t);
        gain.setValueAtTime(Math.max(0.0001, gain.value), t);
        gain.linearRampToValueAtTime(target, t + 0.2);
      }
    }
    if (this._audio) this._audio.volume = this.volume / 100;
    this.persist();
    this._notify();
    return this.volume;
  }

  setEnabled(on) {
    if (on) {
      if (this.mode === "off") this.setMode(this.lastMode);
      this.start();
    } else {
      if (this.mode !== "off") this.lastMode = this.mode;
      this.setMode("off");
      this.stop();
    }
    return this.enabled;
  }

  toggle() {
    return this.setEnabled(!this.enabled);
  }

  /** A user gesture entry point; starts whichever source the mode selects. */
  start() {
    if (this.mode === "off") return false;
    if (this.mode === "ivory") return this._startSynth();
    if (MUSIC_GENRES.includes(this.mode)) return this._startRecorded();
    return false;
  }

  stop() {
    this._stopSynth();
    this._stopRecorded();
    this._notify();
  }

  next() {
    if (!MUSIC_GENRES.includes(this.mode)) return false;
    const playlist = this._ensurePlaylist(this.mode);
    if (!playlist) return false;
    const active = this.playing;
    playlist.advance();
    this.currentTrack = playlist.current;
    if (active) this._startRecorded();
    this._notify();
    return this.currentTrack !== null;
  }

  // -- synthesised Ivory Avenue --------------------------------------------
  _startSynth() {
    if (this._synthOn) return true;
    const ctx = this.sound.ensureContext();
    if (!ctx) return false;
    if (ctx.state === "suspended") ctx.resume();
    if (!this._gain) {
      this._gain = ctx.createGain();
      this._gain.gain.value = 0.0001;
      this._gain.connect(ctx.destination);
      const bus = () => {
        const gain = ctx.createGain();
        gain.gain.value = 1;
        gain.connect(this._gain);
        return gain;
      };
      this._lead = bus();
      this._comp = bus();
      this._bass = bus();
      this._drums = bus();
      const lfo = ctx.createOscillator();
      lfo.type = "sine";
      lfo.frequency.value = 4.8;
      const depth = ctx.createGain();
      depth.gain.value = 0.07;
      lfo.connect(depth).connect(this._lead.gain);
      lfo.start();
      this._lfo = lfo;
    }
    const t = ctx.currentTime + 0.05;
    const target = Math.max(0.0001, MUSIC_LEVEL * this.volume / 100);
    const gain = this._gain.gain;
    gain.cancelScheduledValues(t);
    gain.setValueAtTime(Math.max(0.0001, gain.value), t);
    gain.linearRampToValueAtTime(target, t + 2.5);
    this._nextBar = t + 0.15;
    this._barIdx = 0;
    this._synthOn = true;
    this._timer = setInterval(() => this._tick(), 250);
    this._tick();
    this._notify();
    return true;
  }

  _stopSynth() {
    if (!this._synthOn && !this._gain && !this._timer) return;
    this._synthOn = false;
    clearInterval(this._timer);
    this._timer = 0;
    const ctx = this.sound.ctx;
    const gain = this._gain;
    const lfo = this._lfo;
    this._gain = null;
    this._lead = null;
    this._comp = null;
    this._bass = null;
    this._drums = null;
    this._lfo = null;
    if (!ctx || !gain) {
      if (lfo) {
        try { lfo.stop(); } catch (err) { /* already stopped */ }
      }
      return;
    }
    const t = ctx.currentTime;
    const g = gain.gain;
    g.cancelScheduledValues(t);
    g.setValueAtTime(Math.max(0.0001, g.value), t);
    g.linearRampToValueAtTime(0.0001, t + 1.2);
    setTimeout(() => {
      try { gain.disconnect(); } catch (err) { /* already gone */ }
      try { lfo.stop(); } catch (err) { /* already stopped */ }
    }, 1600);
  }

  // -- recorded jazz / classical ------------------------------------------
  _makeAudio() {
    if (!this._audio) {
      const audio = this._createAudio ? this._createAudio() : new Audio();
      audio.preload = "auto";
      audio.volume = this.volume / 100;
      audio.addEventListener("ended", () => this._onEnded(audio));
      this._audio = audio;
    }
    return this._audio;
  }

  _startRecorded() {
    if (!MUSIC_GENRES.includes(this.mode)) return false;
    if (!this.library) {
      this._pendingStart = true;
      this.load();
      return false;
    }
    const playlist = this._ensurePlaylist(this.mode);
    if (!playlist) {
      this.currentTrack = null;
      this._notify();
      return false;
    }
    if (!this.currentTrack) this.currentTrack = playlist.current;
    const track = this.currentTrack;
    if (!track || !track.url) return false;
    if (this._audio && this._currentUrl === track.url && !this._audio.paused) {
      return true;
    }
    let audio;
    try {
      audio = this._makeAudio();
    } catch (err) {
      this.libraryError = err && err.message ? err.message : String(err);
      return false;
    }
    if (this._currentUrl !== track.url) {
      try { audio.pause(); } catch (err) { /* not playing */ }
      audio.src = track.url;
      this._currentUrl = track.url;
    }
    audio.volume = this.volume / 100;
    let play = null;
    try {
      play = audio.play();
    } catch (err) {
      this._pendingStart = true;
      this._notify();
      return false;
    }
    if (play && typeof play.catch === "function") {
      play.catch(() => {
        this._pendingStart = true;
        this._notify();
      });
    }
    this._notify();
    return true;
  }

  _stopRecorded() {
    const audio = this._audio;
    if (audio) {
      try { audio.pause(); } catch (err) { /* already paused */ }
      try {
        if (typeof audio.removeAttribute === "function") audio.removeAttribute("src");
        else audio.src = "";
        if (typeof audio.load === "function") audio.load();
      } catch (err) { /* ignore a detached element */ }
    }
    this._currentUrl = "";
    this._pendingStart = false;
  }

  _stopCurrent() {
    this._stopSynth();
    this._stopRecorded();
  }

  _onEnded(audio) {
    if (audio !== this._audio) return;
    if (!MUSIC_GENRES.includes(this.mode)) return;
    const playlist = this._ensurePlaylist(this.mode);
    if (!playlist) return;
    playlist.advance();
    this.currentTrack = playlist.current;
    this._startRecorded();
  }

  // -- scheduling -----------------------------------------------------------
  // A small look-ahead scheduler: every quarter second it queues any bar that
  // starts within the next ~1.6 s. The 32-bar form then repeats seamlessly;
  // note tails simply ring across the bar (and loop) boundary.
  _tick() {
    const ctx = this.sound.ctx;
    if (!this._synthOn || !ctx || !this._gain) return;
    // If the tab was frozen, skip the bars that are wholly in the past
    // instead of dumping a burst of overdue notes into the audio graph.
    if (this._nextBar < ctx.currentTime - 0.25) {
      const missed = Math.ceil((ctx.currentTime - this._nextBar) / BAR_DUR);
      this._nextBar += missed * BAR_DUR;
      this._barIdx += missed;
    }
    const horizon = ctx.currentTime + 1.6;
    while (this._nextBar < horizon) {
      this._scheduleBar(this._barIdx % JAZZ.bars, this._nextBar);
      this._nextBar += BAR_DUR;
      this._barIdx += 1;
    }
  }

  _scheduleBar(idx, t0) {
    const chords = JAZZ.progression[idx];
    for (const [position, accent] of JAZZ.ride) {
      this._ride(t0 + swingTime(position) * BEAT, 0.052 * accent);
    }
    for (const position of JAZZ.hats) {
      this._hat(t0 + swingTime(position) * BEAT, 0.023);
    }
    for (const [position, length] of JAZZ.comp[JAZZ.compBars[idx]]) {
      const start = t0 + swingTime(position) * BEAT;
      const dur = (swingTime(position + length) - swingTime(position)) * BEAT;
      const accent = position === 0.0 || position === 2.0 ? 1.0 : 0.8;
      const chord = JAZZ.chords[chordAt(chords, position)];
      for (const midi of chord.voicing) {
        this._voice(start, midiHz(midi), dur, 0.040 * accent,
          [[1, 1, 2.6], [2.002, 0.38, 3.9], [3.006, 0.14, 5.4]],
          0.003, 1 / 28, 0.35, this._comp);
      }
    }
    for (const [position, midi] of jazzBassLine(idx)) {
      this._voice(t0 + swingTime(position) * BEAT, midiHz(midi),
        0.92 * BEAT, 0.17, [[1, 1, 2.1], [2, 0.34, 3.2], [3, 0.10, 4.6]],
        0.003, 1 / 20, 0.30, this._bass);
    }
    for (const [position, length, note] of JAZZ.melody[idx]) {
      const start = t0 + swingTime(position) * BEAT;
      const dur = (swingTime(position + length) - swingTime(position)) * BEAT;
      this._voice(start, noteHz(note), dur, 0.125,
        [[1, 1, 2.4], [4, 0.18, 4.4], [10, 0.05, 6.5]],
        0.006, 1 / 14, 0.60, this._lead);
    }
  }

  /** Partials of one struck tone: an attack, natural decay, then a release
   *  starting at `dur` so notes ring and hand over to the next one cleanly. */
  _voice(t, hz, dur, gain, partials, attack, releaseTc, tail, destination) {
    const ctx = this.sound.ctx;
    for (const [ratio, amp, decay] of partials) {
      const osc = ctx.createOscillator();
      osc.type = "sine";
      osc.frequency.value = hz * ratio;
      const env = ctx.createGain();
      env.gain.setValueAtTime(0.0001, t);
      env.gain.linearRampToValueAtTime(Math.max(0.0001, gain * amp), t + attack);
      env.gain.setTargetAtTime(0.0001, t + attack, 1 / decay);
      env.gain.setTargetAtTime(0.0001, t + dur, releaseTc);
      osc.connect(env).connect(destination);
      osc.start(t);
      osc.stop(t + dur + tail);
    }
  }

  /** One inharmonic partial of a cymbal's ping. */
  _ping(t, hz, gain, decay, destination) {
    const ctx = this.sound.ctx;
    const osc = ctx.createOscillator();
    osc.type = "sine";
    osc.frequency.value = hz;
    const env = ctx.createGain();
    env.gain.setValueAtTime(0.0001, t);
    env.gain.linearRampToValueAtTime(Math.max(0.0001, gain), t + 0.002);
    env.gain.setTargetAtTime(0.0001, t + 0.002, 1 / decay);
    osc.connect(env).connect(destination);
    osc.start(t);
    osc.stop(t + 0.28);
  }

  /** Ride cymbal: a high-passed noise wash under three clustered partials. */
  _ride(t, gain) {
    const ctx = this.sound.ctx;
    const wash = ctx.createBufferSource();
    wash.buffer = this.sound.synth.noiseBufferFor(0.56);
    wash.loop = true;
    const highpass = ctx.createBiquadFilter();
    highpass.type = "highpass";
    highpass.frequency.value = 5200;
    highpass.Q.value = 0.7;
    const env = ctx.createGain();
    env.gain.setValueAtTime(0.0001, t);
    env.gain.linearRampToValueAtTime(gain * 0.16, t + 0.002);
    env.gain.setTargetAtTime(0.0001, t + 0.002, 1 / 17);
    wash.connect(highpass).connect(env).connect(this._drums);
    wash.start(t, Math.random() * 0.4);
    wash.stop(t + 0.45);
    for (const [hz, amp, decay] of [[3180, 0.42, 24], [4670, 0.30, 29], [6890, 0.18, 35]]) {
      this._ping(t, hz, gain * amp, decay, this._drums);
    }
  }

  /** Short, bright closed hi-hat pedal. */
  _hat(t, gain) {
    const ctx = this.sound.ctx;
    const src = ctx.createBufferSource();
    src.buffer = this.sound.synth.noiseBufferFor(0.56);
    src.loop = true;
    const highpass = ctx.createBiquadFilter();
    highpass.type = "highpass";
    highpass.frequency.value = 7000;
    highpass.Q.value = 0.7;
    const env = ctx.createGain();
    env.gain.setValueAtTime(0.0001, t);
    env.gain.linearRampToValueAtTime(gain * 0.55, t + 0.002);
    env.gain.setTargetAtTime(0.0001, t + 0.002, 1 / 55);
    src.connect(highpass).connect(env).connect(this._drums);
    src.start(t, Math.random() * 0.4);
    src.stop(t + 0.18);
  }
}

// --------------------------------------------------------------- haptics ----
// Vibration patterns, in milliseconds: [on, off, on, ...]. Android honours
// these; iOS Safari has no Vibration API, which is why every tap also gets a
// visible response (the press flash) rather than relying on the buzz alone.
export const HAPTICS = {
  select: [7],
  move: [12],
  capture: [14, 26, 18],
  castle: [10, 38, 10],
  check: [22, 40, 22],
  promote: [10, 28, 10, 28, 14],
  win: [28, 46, 28, 46, 60],
  draw: [18, 36, 18],
  undo: [8, 26, 8],
  reject: [36],
};

export class Haptics {
  constructor(enabled = true) {
    this.enabled = enabled;
    this.available = typeof navigator !== "undefined" &&
      typeof navigator.vibrate === "function";
    this.last = null;
  }

  bump(kind) {
    if (!this.enabled || !this.available) return false;
    const pattern = HAPTICS[kind];
    if (!pattern) return false;
    try {
      navigator.vibrate(pattern);
      this.last = kind;
      return true;
    } catch (err) {
      return false;
    }
  }

  toggle() {
    this.enabled = !this.enabled;
    return this.enabled;
  }
}
