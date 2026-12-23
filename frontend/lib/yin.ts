/** Live pitch: YIN in an AudioWorklet, plus the steadying the tuner needs.
 *
 *  `yin` must stay self-contained (no imports, no module-level names): the worklet runs it from its
 *  source text, so the browser and the tests run exactly the same detector. */

export type PitchEstimate = { hz: number; clarity: number };

/** YIN (de Cheveigné & Kawahara, 2002) on one frame.
 *  Returns the frequency of the best period in [minHz, maxHz] and its clarity (1 − aperiodicity, 0…1).
 *  `threshold` is the aperiodicity under which the first dip is taken, which avoids octave-down errors. */
export function yin(x: Float32Array, sampleRate: number, minHz: number, maxHz: number, threshold: number): PitchEstimate {
  const n = x.length;
  const tauMin = Math.max(2, Math.floor(sampleRate / maxHz));
  const tauMax = Math.min(Math.floor(sampleRate / minHz), Math.floor(n / 2) - 2);
  if (tauMax <= tauMin) return { hz: 0, clarity: 0 };
  const w = n - tauMax - 1;
  let energy = 0;
  for (let j = 0; j < n; j++) energy += x[j] * x[j];
  if (energy / n < 1e-10) return { hz: 0, clarity: 0 }; // silence (below −100 dBFS)

  // Difference function, then its cumulative-mean normalisation.
  const d = new Float32Array(tauMax + 2);
  for (let tau = 1; tau <= tauMax + 1; tau++) {
    let s = 0;
    for (let j = 0; j < w; j++) {
      const v = x[j] - x[j + tau];
      s += v * v;
    }
    d[tau] = s;
  }
  d[0] = 1;
  let running = 0;
  for (let tau = 1; tau <= tauMax + 1; tau++) {
    running += d[tau];
    d[tau] = running > 0 ? (d[tau] * tau) / running : 1;
  }

  // First dip under the threshold (followed to its bottom), else the deepest dip.
  let best = -1;
  for (let tau = tauMin; tau <= tauMax; tau++) {
    if (d[tau] < threshold) {
      while (tau + 1 <= tauMax && d[tau + 1] < d[tau]) tau++;
      best = tau;
      break;
    }
  }
  if (best < 0) {
    best = tauMin;
    for (let tau = tauMin + 1; tau <= tauMax; tau++) if (d[tau] < d[best]) best = tau;
  }

  // Parabolic interpolation between periods.
  const a = d[best - 1];
  const b = d[best];
  const c = d[best + 1];
  const curve = a - 2 * b + c;
  const shift = curve > 0 ? Math.max(-0.5, Math.min(0.5, (a - c) / (2 * curve))) : 0;
  return { hz: sampleRate / (best + shift), clarity: Math.max(0, Math.min(1, 1 - b)) };
}

/** Name the AudioWorklet processor is registered under. */
export const PROCESSOR = "freewave-pitch";
export const MIN_HZ = 50;
export const MAX_HZ = 2000;
export const THRESHOLD = 0.15;

/** Source of the AudioWorklet module. The input is averaged in pairs above 32 kHz (48 kHz → 24 kHz),
 *  which keeps everything up to 2 kHz and quarters the work. Every `hop` decimated samples it posts
 *  `{ t, hz, clarity, db }` for the last `size` samples: about 47 frames a second at 48 kHz. */
export function workletSource(size = 1024, hop = 512): string {
  return `const yin = ${yin.toString()};
class FreeWavePitch extends AudioWorkletProcessor {
  constructor() {
    super();
    this.factor = sampleRate >= 32000 ? 2 : 1;
    this.rate = sampleRate / this.factor;
    this.ring = new Float32Array(${size});
    this.frame = new Float32Array(${size});
    this.write = 0;
    this.filled = 0;
    this.sinceHop = 0;
    this.acc = 0;
    this.accN = 0;
    this.sumSq = 0;
    this.count = 0;
  }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    for (let i = 0; i < ch.length; i++) {
      const s = ch[i];
      this.sumSq += s * s;
      this.count++;
      this.acc += s;
      if (++this.accN < this.factor) continue;
      this.ring[this.write] = this.acc / this.factor;
      this.acc = 0;
      this.accN = 0;
      this.write = (this.write + 1) % ${size};
      if (this.filled < ${size}) this.filled++;
      if (++this.sinceHop < ${hop} || this.filled < ${size}) continue;
      this.sinceHop = 0;
      for (let k = 0; k < ${size}; k++) this.frame[k] = this.ring[(this.write + k) % ${size}];
      const p = yin(this.frame, this.rate, ${MIN_HZ}, ${MAX_HZ}, ${THRESHOLD});
      const ms = this.sumSq / Math.max(1, this.count);
      this.sumSq = 0;
      this.count = 0;
      this.port.postMessage({
        t: currentTime + i / sampleRate,
        hz: p.hz,
        clarity: p.clarity,
        db: ms > 0 ? 10 * Math.log10(ms) : -120,
      });
    }
    return true;
  }
}
registerProcessor(${JSON.stringify(PROCESSOR)}, FreeWavePitch);
`;
}

/** One analysed frame from the microphone. `hz` is null when nothing steady was heard. */
export type LiveFrame = { t: number; hz: number | null; clarity: number; db: number };

/** A frame counts as pitched when it is clear enough and loud enough. */
export const MIN_CLARITY = 0.8;
export const MIN_DB = -60;

export function toFrame(m: { t: number; hz: number; clarity: number; db: number }): LiveFrame {
  const pitched = m.hz > 0 && m.clarity >= MIN_CLARITY && m.db >= MIN_DB;
  return { t: m.t, hz: pitched ? m.hz : null, clarity: m.clarity, db: m.db };
}

/** The pitch the tuner shows: the median of the pitched frames in the last `windowS` seconds, when at
 *  least half of them are pitched and they agree within a semitone. One stray frame doesn't move the
 *  needle, and a note that has stopped clears it. */
export function steadyPitch(frames: LiveFrame[], now: number, windowS = 0.15): number | null {
  const recent = frames.filter((f) => f.t > now - windowS && f.t <= now + 1e-9);
  const pitched = recent.map((f) => f.hz).filter((h): h is number => h !== null);
  if (!pitched.length || pitched.length * 2 < recent.length) return null;
  const sorted = [...pitched].sort((p, q) => p - q);
  const mid = sorted[Math.floor(sorted.length / 2)];
  const agree = sorted.filter((h) => Math.abs(12 * Math.log2(h / mid)) <= 1);
  return agree.length * 2 >= sorted.length ? mid : null;
}
