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
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return false;
    if (!this.ctx) {
      this.ctx = new Ctx();
      const master = this.ctx.createGain();
      master.gain.value = this.volume;
      master.connect(this.ctx.destination);
      this.synth = new Synth(this.ctx, master);
    }
    if (this.ctx.state === "suspended") this.ctx.resume();
    return true;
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
