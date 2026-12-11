// Sound for the browser build, synthesised with the Web Audio API.
//
// No audio files are shipped: every cue is generated from oscillators and a
// short noise burst, which keeps the app a handful of tiny text files and means
// it works offline with nothing to download. Call unlock() from a user gesture
// (browsers refuse to start audio otherwise).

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
// The ambient soundtrack: a slow, endless D-minor wash (Dm - Bb - F - C at
// 60 bpm) built from warm detuned pads, a soft bass root and a sparse melody
// wandering the D natural minor scale. Like the cues above it is synthesised
// live — nothing is downloaded — and it lives on its own gain node, so the
// sound-effects toggle and the music toggle never interfere with each other.

const MUSIC_KEY = "chess.music";
const MUSIC_LEVEL = 0.5;        // overall soundtrack level, well under the cues
const BEAT = 1.0;               // 60 bpm
const CHORD_BEATS = 8;
const CHORD_DUR = CHORD_BEATS * BEAT;

// Dm - Bb - F - C: pensive, never quite resolving, so it loops without a seam.
const CHORDS = [
  { pad: [146.83, 174.61, 220.00, 293.66], bass: 73.42 },   // D minor
  { pad: [116.54, 146.83, 174.61, 233.08], bass: 58.27 },   // B-flat
  { pad: [174.61, 220.00, 261.63], bass: 87.31 },           // F
  { pad: [130.81, 164.81, 196.00], bass: 65.41 },           // C
];
// D natural minor, from D4 up to D5
const SCALE = [293.66, 329.63, 349.23, 392.00, 440.00, 466.16, 523.25, 587.33];
const MELODY_SLOTS = [0.5, 2.0, 3.5, 5.0, 6.5];   // beats within a chord

/** Same deterministic linear congruential generator the desktop build uses,
 *  so the melody wanders the same way in both builds. */
function lcg(seed) {
  let state = seed & 0x7fffffff;
  return () => {
    state = (1103515245 * state + 12345) & 0x7fffffff;
    return state / 0x7fffffff;
  };
}

export class Music {
  constructor(sound, enabled = true) {
    this.sound = sound;
    this.enabled = enabled;
    this.playing = false;
    this._gain = null;
    this._timer = 0;
    this._nextChord = 0;
    this._chordIdx = 0;
    this._rng = lcg(0x5eed);
  }

  static storedPreference() {
    try {
      const raw = window.localStorage.getItem(MUSIC_KEY);
      return raw === null ? true : raw === "1";
    } catch (err) {
      return true;                       // private mode: just default to on
    }
  }

  persist() {
    try { window.localStorage.setItem(MUSIC_KEY, this.enabled ? "1" : "0"); }
    catch (err) { /* storage disabled — preference lives for this session */ }
  }

  /** Fade the soundtrack in. Safe to call repeatedly, and safe to call before
   *  a user gesture: it simply will not sound until the AudioContext runs. */
  start() {
    if (!this.enabled || this.playing) return false;
    const ctx = this.sound.ensureContext();
    if (!ctx) return false;
    if (ctx.state === "suspended") ctx.resume();
    if (!this._gain) {
      this._gain = ctx.createGain();
      this._gain.gain.value = 0.0001;
      this._gain.connect(ctx.destination);
    }
    const t = ctx.currentTime + 0.05;
    const g = this._gain.gain;
    g.cancelScheduledValues(t);
    g.setValueAtTime(Math.max(0.0001, g.value), t);
    g.linearRampToValueAtTime(MUSIC_LEVEL, t + 2.5);
    this._nextChord = t + 0.15;
    this._chordIdx = 0;
    this.playing = true;
    this._timer = setInterval(() => this._tick(), 250);
    this._tick();
    return true;
  }

  stop() {
    if (!this.playing) return;
    this.playing = false;
    clearInterval(this._timer);
    this._timer = 0;
    const ctx = this.sound.ctx;
    const gain = this._gain;
    this._gain = null;
    if (!ctx || !gain) return;
    const t = ctx.currentTime;
    const g = gain.gain;
    g.cancelScheduledValues(t);
    g.setValueAtTime(Math.max(0.0001, g.value), t);
    g.linearRampToValueAtTime(0.0001, t + 1.2);
    setTimeout(() => { try { gain.disconnect(); } catch (err) { /* already gone */ } }, 1600);
  }

  setEnabled(on) {
    this.enabled = Boolean(on);
    this.persist();
    if (this.enabled) this.start();
    else this.stop();
    return this.enabled;
  }

  toggle() {
    return this.setEnabled(!this.enabled);
  }

  // -- scheduling -----------------------------------------------------------
  // A small look-ahead scheduler: every quarter second it queues whatever
  // chords start within the next ~1.6 s, so timing never depends on timer
  // jitter and the pads can overlap their releases seamlessly.
  _tick() {
    const ctx = this.sound.ctx;
    if (!this.playing || !ctx) return;
    const horizon = ctx.currentTime + 1.6;
    while (this._nextChord < horizon) {
      this._scheduleChord(this._chordIdx % CHORDS.length, this._nextChord);
      this._nextChord += CHORD_DUR;
      this._chordIdx += 1;
    }
  }

  _scheduleChord(idx, t0) {
    const chord = CHORDS[idx];
    for (const hz of chord.pad) this._pad(t0, hz, CHORD_DUR + 2.6);
    this._bass(t0, chord.bass, CHORD_DUR);
    this._melody(t0);
    if (idx % 2 === 1) this._note(t0 + 6 * BEAT, 880.0, 0.013, "sine", 2.4);
  }

  /** Sustained pad voice: two slightly detuned sines beating against each
   *  other, with a slow attack and release so chords melt into one another. */
  _pad(t0, hz, dur) {
    const ctx = this.sound.ctx;
    const attack = 2.2, release = 2.6;
    for (const detune of [0.9985, 1.0015]) {
      const osc = ctx.createOscillator();
      osc.type = "sine";
      osc.frequency.value = hz * detune;
      const env = ctx.createGain();
      env.gain.setValueAtTime(0.0001, t0);
      env.gain.linearRampToValueAtTime(0.05, t0 + attack);
      env.gain.setValueAtTime(0.05, t0 + dur - release);
      env.gain.linearRampToValueAtTime(0.0001, t0 + dur);
      osc.connect(env).connect(this._gain);
      osc.start(t0);
      osc.stop(t0 + dur + 0.05);
    }
  }

  /** Bass root: a soft sine swelled under the pad. */
  _bass(t0, hz, dur) {
    const ctx = this.sound.ctx;
    const osc = ctx.createOscillator();
    osc.type = "sine";
    osc.frequency.value = hz;
    const env = ctx.createGain();
    env.gain.setValueAtTime(0.0001, t0);
    env.gain.linearRampToValueAtTime(0.06, t0 + 0.6);
    env.gain.setValueAtTime(0.06, t0 + dur - 1.4);
    env.gain.linearRampToValueAtTime(0.0001, t0 + dur + 0.6);
    osc.connect(env).connect(this._gain);
    osc.start(t0);
    osc.stop(t0 + dur + 0.7);
  }

  /** Three jittered notes per chord, random-walking the scale so the melody
   *  is never the same twice but always stays inside the harmony. */
  _melody(t0) {
    const rng = this._rng;
    const slots = MELODY_SLOTS.slice();
    const times = [];
    for (let n = 0; n < 3; n++) {
      const i = Math.floor(rng() * slots.length);
      times.push(t0 + slots.splice(i, 1)[0] + (rng() - 0.5) * 0.3);
    }
    times.sort((a, b) => a - b);
    let step = Math.floor(rng() * SCALE.length);
    for (const t of times) {
      step = Math.max(0, Math.min(SCALE.length - 1,
        step + [-2, -1, -1, 0, 1, 1, 2][Math.floor(rng() * 7)]));
      const hz = SCALE[step];
      this._note(t, hz, 0.055, "triangle", 2.6 + rng() * 1.4);
      if (rng() < 0.35) this._note(t, hz * 2, 0.016, "sine", 1.8);
    }
  }

  /** One plucked-but-long note: quick attack, long exponential decay. */
  _note(t, hz, gain, type, decay) {
    const ctx = this.sound.ctx;
    const osc = ctx.createOscillator();
    osc.type = type;
    osc.frequency.value = hz;
    const env = ctx.createGain();
    env.gain.setValueAtTime(0.0001, t);
    env.gain.linearRampToValueAtTime(gain, t + 0.03);
    env.gain.exponentialRampToValueAtTime(0.0001, t + decay);
    osc.connect(env).connect(this._gain);
    osc.start(t);
    osc.stop(t + decay + 0.05);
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
