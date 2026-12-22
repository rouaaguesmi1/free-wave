/** Browser-side note playback with Web Audio. The presets mirror backend synth.INSTRUMENT_PRESETS,
 *  so a preview sounds like the exported WAV. */

import type { NoteEvent } from "./usr";

type Preset = { harmonics: number[]; adsr: [number, number, number, number] };

export const PRESETS: Record<string, Preset> = {
  sine: { harmonics: [1], adsr: [0.01, 0.05, 0.9, 0.05] },
  organ: { harmonics: [1, 0.5, 0, 0.25, 0, 0.12, 0, 0.06], adsr: [0.02, 0, 1, 0.08] },
  piano: { harmonics: [1, 0.45, 0.25, 0.15, 0.1, 0.06, 0.04, 0.02], adsr: [0.005, 0.6, 0.25, 0.2] },
  strings: { harmonics: [1, 0.7, 0.5, 0.35, 0.25, 0.18, 0.12, 0.08], adsr: [0.12, 0.1, 0.85, 0.25] },
  flute: { harmonics: [1, 0.2, 0.08, 0.03], adsr: [0.06, 0.05, 0.9, 0.12] },
  pluck: { harmonics: [1, 0.6, 0.4, 0.3, 0.2, 0.15, 0.1], adsr: [0.003, 0.4, 0.05, 0.3] },
};

let shared: AudioContext | null = null;

/** One AudioContext for the whole app (browsers limit how many may exist). */
export function audioContext(): AudioContext {
  if (!shared || shared.state === "closed") shared = new AudioContext();
  if (shared.state === "suspended") void shared.resume();
  return shared;
}

export function periodicWave(ctx: BaseAudioContext, harmonics: [number, number][]): PeriodicWave {
  // a·sin(kωt + φ) = a·cos φ·sin(kωt) + a·sin φ·cos(kωt)  →  imag[k] = a·cos φ, real[k] = a·sin φ
  const n = harmonics.length + 1;
  const real = new Float32Array(n);
  const imag = new Float32Array(n);
  harmonics.forEach(([amp, phase], i) => {
    real[i + 1] = amp * Math.sin(phase);
    imag[i + 1] = amp * Math.cos(phase);
  });
  return ctx.createPeriodicWave(real, imag, { disableNormalization: true });
}

export type Playback = { stop: () => void; startedAt: number; ctx: AudioContext; offset: number };

export function playNotes(notes: NoteEvent[], instrument = "piano", offset = 0, onEnd?: () => void): Playback {
  const ctx = audioContext();
  const preset = PRESETS[instrument] ?? PRESETS.piano;
  const total = preset.harmonics.reduce((a, b) => a + b, 0);
  const wave = periodicWave(ctx, preset.harmonics.map((a) => [a / total, 0]));
  const master = ctx.createGain();
  master.gain.value = 0.5;
  master.connect(ctx.destination);
  const t0 = ctx.currentTime + 0.05;
  const [attack, decay, sustain, release] = preset.adsr;
  const voices: OscillatorNode[] = [];
  let end = 0;
  for (const n of notes) {
    if (n.end_s <= offset) continue;
    const start = t0 + Math.max(0, n.start_s - offset);
    const stopAt = t0 + (n.end_s - offset);
    const osc = ctx.createOscillator();
    osc.setPeriodicWave(wave);
    osc.frequency.value = n.frequency_hz;
    const g = ctx.createGain();
    const peak = (n.velocity / 127) ** 1.5 * 0.6;
    g.gain.setValueAtTime(0, start);
    g.gain.linearRampToValueAtTime(peak, start + attack);
    g.gain.linearRampToValueAtTime(peak * sustain, start + attack + decay);
    g.gain.setValueAtTime(peak * sustain, Math.max(stopAt, start + attack + decay));
    g.gain.linearRampToValueAtTime(0, Math.max(stopAt, start + attack + decay) + release);
    osc.connect(g).connect(master);
    osc.start(start);
    osc.stop(Math.max(stopAt, start + attack + decay) + release + 0.05);
    voices.push(osc);
    end = Math.max(end, stopAt + release);
  }
  const timer = window.setTimeout(() => onEnd?.(), Math.max(0, (end - ctx.currentTime) * 1000) + 100);
  return {
    ctx,
    startedAt: t0,
    offset,
    stop: () => {
      window.clearTimeout(timer);
      master.gain.setTargetAtTime(0, ctx.currentTime, 0.02);
      voices.forEach((v) => {
        try {
          v.stop(ctx.currentTime + 0.1);
        } catch {
          /* already stopped */
        }
      });
      setTimeout(() => master.disconnect(), 200);
    },
  };
}
