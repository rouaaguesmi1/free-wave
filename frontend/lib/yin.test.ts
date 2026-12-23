import { describe, expect, it } from "vitest";

import { frequencyToNote } from "./music";
import { MAX_HZ, MIN_HZ, PROCESSOR, steadyPitch, THRESHOLD, toFrame, workletSource, yin, type LiveFrame } from "./yin";

const SR = 24000;

function tone(hz: number, n: number, sr = SR, harmonics = 1): Float32Array {
  const x = new Float32Array(n);
  for (let i = 0; i < n; i++)
    for (let k = 1; k <= harmonics; k++) x[i] += Math.sin((2 * Math.PI * hz * k * i) / sr) / k;
  return x;
}

function noise(n: number, seed = 1): Float32Array {
  let s = seed;
  const x = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    s = (s * 16807) % 2147483647;
    x[i] = (s / 2147483647) * 2 - 1;
  }
  return x;
}

describe("yin", () => {
  it.each([82.41, 110, 196, 261.63, 440, 987.77, 1760])("finds %f Hz within 2 cents", (hz) => {
    const p = yin(tone(hz, 1024), SR, MIN_HZ, MAX_HZ, THRESHOLD);
    expect(Math.abs(1200 * Math.log2(p.hz / hz))).toBeLessThan(2);
    expect(p.clarity).toBeGreaterThan(0.95);
  });

  it("reads a sawtooth-like tone at its fundamental, not an octave off", () => {
    const p = yin(tone(110, 1024, SR, 12), SR, MIN_HZ, MAX_HZ, THRESHOLD);
    expect(frequencyToNote(p.hz)?.name).toBe("A2");
  });

  it("reads a tone with a weak fundamental at the fundamental", () => {
    const x = new Float32Array(1024);
    for (let i = 0; i < x.length; i++)
      x[i] = 0.2 * Math.sin((2 * Math.PI * 220 * i) / SR) + Math.sin((2 * Math.PI * 440 * i) / SR) + 0.8 * Math.sin((2 * Math.PI * 660 * i) / SR);
    expect(frequencyToNote(yin(x, SR, MIN_HZ, MAX_HZ, THRESHOLD).hz)?.name).toBe("A3");
  });

  it("gives noise a low clarity and silence nothing", () => {
    expect(yin(noise(1024), SR, MIN_HZ, MAX_HZ, THRESHOLD).clarity).toBeLessThan(0.6);
    expect(yin(new Float32Array(1024), SR, MIN_HZ, MAX_HZ, THRESHOLD)).toEqual({ hz: 0, clarity: 0 });
  });
});

describe("steadyPitch", () => {
  const frames = (hzs: (number | null)[], dt = 0.02): LiveFrame[] => hzs.map((hz, i) => ({ t: i * dt, hz, clarity: hz ? 0.95 : 0.3, db: -20 }));

  it("ignores one stray frame", () => {
    const f = frames([440, 441, 880, 440, 439, 440, 441]);
    expect(steadyPitch(f, 0.12)).toBe(440);
  });

  it("clears when the note stops", () => {
    const f = frames([440, 440, 440, null, null, null, null, null, null, null]);
    expect(steadyPitch(f, 0.18)).toBeNull();
  });

  it("gives nothing while the pitch wanders over more than a semitone", () => {
    const f = frames([440, 494, 392, 523, 349, 466, 415]);
    expect(steadyPitch(f, 0.12)).toBeNull();
  });

  it("drops quiet or unclear frames", () => {
    expect(toFrame({ t: 0, hz: 440, clarity: 0.95, db: -70 }).hz).toBeNull();
    expect(toFrame({ t: 0, hz: 440, clarity: 0.5, db: -20 }).hz).toBeNull();
    expect(toFrame({ t: 0, hz: 440, clarity: 0.95, db: -20 }).hz).toBe(440);
  });
});

describe("worklet", () => {
  /** Run the worklet's own source against stand-ins for the AudioWorkletGlobalScope. */
  function runWorklet(sampleRate: number, input: Float32Array) {
    const posted: { t: number; hz: number; clarity: number; db: number }[] = [];
    let Processor: (new () => { process: (inputs: Float32Array[][]) => boolean }) | null = null;
    class Base {
      port = { postMessage: (m: (typeof posted)[number]) => posted.push(m) };
    }
    const register = (name: string, cls: typeof Processor) => {
      expect(name).toBe(PROCESSOR);
      Processor = cls;
    };
    new Function("AudioWorkletProcessor", "registerProcessor", "sampleRate", "currentTime", workletSource())(Base, register, sampleRate, 0);
    const node = new Processor!();
    for (let i = 0; i + 128 <= input.length; i += 128) node.process([[input.subarray(i, i + 128)]]);
    return posted;
  }

  it("reports A4 from a 48 kHz microphone stream, about 47 times a second", () => {
    const sr = 48000;
    const posted = runWorklet(sr, tone(440, sr, sr).map((v) => 0.5 * v));
    expect(posted.length).toBeGreaterThanOrEqual(44);
    expect(posted.length).toBeLessThanOrEqual(47);
    for (const m of posted) {
      expect(Math.abs(1200 * Math.log2(m.hz / 440))).toBeLessThan(3);
      expect(m.db).toBeCloseTo(10 * Math.log10(0.125), 0); // a sine at 0.5 has mean square 0.125
    }
  });

  it("works at 44.1 kHz and reads silence as nothing", () => {
    const posted = runWorklet(44100, new Float32Array(44100));
    expect(posted.length).toBeGreaterThan(30);
    expect(posted.every((m) => toFrame(m).hz === null)).toBe(true);
  });
});
