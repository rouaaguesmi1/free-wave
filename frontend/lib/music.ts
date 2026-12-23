/** Note ↔ frequency math (12-TET), mirrored from backend/app/engines/pitch/notes.py. */
import type { Meter } from "./usr";

export const SHARP_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const PITCH_CLASS: Record<string, number> = {
  C: 0, "C#": 1, DB: 1, D: 2, "D#": 3, EB: 3, E: 4, F: 5, "F#": 6, GB: 6, G: 7, "G#": 8, AB: 8, A: 9,
  "A#": 10, BB: 10, B: 11,
};

export const SPEED_OF_SOUND = 343; // m/s in air at 20 °C

export function midiToFrequency(midi: number, a4 = 440): number {
  return a4 * 2 ** ((midi - 69) / 12);
}

export function frequencyToMidi(freq: number, a4 = 440): number {
  return 69 + 12 * Math.log2(freq / a4);
}

export function midiToName(midi: number): string {
  return `${SHARP_NAMES[((midi % 12) + 12) % 12]}${Math.floor(midi / 12) - 1}`;
}

export function nameToMidi(name: string): number | null {
  const m = /^\s*([A-Ga-g])([#b♯♭]?)(-?\d+)\s*$/.exec(name);
  if (!m) return null;
  const acc = m[2] === "♯" ? "#" : m[2] === "♭" ? "b" : m[2];
  const key = (m[1] + acc).toUpperCase();
  const pc = PITCH_CLASS[key];
  if (pc === undefined) return null;
  const midi = (Number(m[3]) + 1) * 12 + pc;
  return midi >= 0 && midi <= 127 ? midi : null;
}

export type NoteReading = { name: string; midi: number; cents: number };

export function frequencyToNote(freq: number, a4 = 440): NoteReading | null {
  if (!(freq > 0) || !Number.isFinite(freq)) return null;
  const m = frequencyToMidi(freq, a4);
  const nearest = Math.round(m);
  if (nearest < 0 || nearest > 127) return null;
  return { name: midiToName(nearest), midi: nearest, cents: (m - nearest) * 100 };
}

export function wavelength(freq: number): number {
  return SPEED_OF_SOUND / freq;
}

export function isBlackKey(midi: number): boolean {
  return [1, 3, 6, 8, 10].includes(((midi % 12) + 12) % 12);
}

/** Fourier sine-series coefficient b_k of the basic shapes (same as backend synth.fourier_coefficients). */
export function shapeCoefficient(shape: "sine" | "square" | "sawtooth" | "triangle", k: number): number {
  if (k < 1) return 0;
  switch (shape) {
    case "sine":
      return k === 1 ? 1 : 0;
    case "square":
      return k % 2 === 1 ? 4 / (Math.PI * k) : 0;
    case "sawtooth":
      return ((2 / Math.PI) * (k % 2 === 1 ? 1 : -1)) / k;
    case "triangle":
      return k % 2 === 1 ? ((8 / Math.PI ** 2) * (((k - 1) / 2) % 2 === 0 ? 1 : -1)) / k ** 2 : 0;
  }
}

/** Long recordings show this many seconds of piano roll at a time, following the playhead. */
export const ROLL_WINDOW_S = 30;
/** Recordings up to this length are shown whole. */
export const ROLL_WHOLE_UP_TO_S = 45;

/** The time span on show: the whole recording, or the window of ROLL_WINDOW_S holding the playhead. */
export function rollView(duration: number, time: number): { start: number; span: number } {
  if (duration <= ROLL_WHOLE_UP_TO_S) return { start: 0, span: Math.max(duration, 1e-6) };
  const start = Math.min(
    Math.floor(Math.max(0, time) / ROLL_WINDOW_S) * ROLL_WINDOW_S,
    Math.max(0, duration - ROLL_WINDOW_S),
  );
  return { start, span: ROLL_WINDOW_S };
}

type MeterLike = Pick<Meter, "beats_per_bar" | "first_downbeat_s">;

/** Downbeats among the tracked beats: every bar's first beat, counted both ways from the first downbeat. */
export function downbeats(beats: number[], meter: MeterLike | null | undefined): number[] {
  if (!meter || !beats.length) return [];
  let anchor = 0;
  for (let i = 1; i < beats.length; i++) {
    if (Math.abs(beats[i] - meter.first_downbeat_s) < Math.abs(beats[anchor] - meter.first_downbeat_s)) anchor = i;
  }
  return beats.filter((_, i) => (((i - anchor) % meter.beats_per_bar) + meter.beats_per_bar) % meter.beats_per_bar === 0);
}

/**
 * Index of the score bar playing at `t` (0 is the pickup bar when there is one), laid out as the
 * engine lays out the score: the beats of music before the first detected downbeat move bar 1
 * back by whole bars, and the remainder make a pickup bar.
 */
export function barAt(t: number, bpm: number, meter: MeterLike | null | undefined, firstNoteS = 0): number {
  const beat = 60 / (bpm > 0 ? bpm : 120);
  if (!meter) return Math.max(0, Math.floor(t / (4 * beat)));
  const bar = meter.beats_per_bar * beat;
  const before = Math.max(0, Math.ceil((meter.first_downbeat_s - firstNoteS) / beat - 0.25));
  const pickupBeats = before % meter.beats_per_bar;
  const barOne = meter.first_downbeat_s - Math.floor(before / meter.beats_per_bar) * bar;
  const pickup = pickupBeats > 0 ? 1 : 0;
  if (t < barOne) return 0;
  return Math.floor((t - barOne) / bar) + pickup;
}

/** "3/4", or "4/4" when nothing was detected. */
export function timeSignature(meter: Pick<Meter, "numerator" | "denominator"> | null | undefined): string {
  return meter ? `${meter.numerator}/${meter.denominator}` : "4/4";
}
