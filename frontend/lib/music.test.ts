import { describe, expect, it } from "vitest";

import { encodeWav } from "./wav";
import {
  barAt,
  downbeats,
  frequencyToNote,
  midiToFrequency,
  midiToName,
  nameToMidi,
  rollView,
  shapeCoefficient,
  timeSignature,
  wavelength,
} from "./music";
import { formatDuration, formatHz } from "./format";

// README §4.3 reference table
const REFERENCE: [string, number][] = [
  ["C4", 261.63], ["D4", 293.66], ["E4", 329.63], ["F4", 349.23], ["G4", 392.0], ["A4", 440.0], ["B4", 493.88],
  ["C5", 523.25],
];

describe("note math", () => {
  it.each(REFERENCE)("%s = %f Hz", (name, freq) => {
    expect(midiToFrequency(nameToMidi(name)!)).toBeCloseTo(freq, 2);
    expect(frequencyToNote(freq)!.name).toBe(name);
  });

  it("handles accidentals and the MIDI range", () => {
    expect(nameToMidi("C#4")).toBe(61);
    expect(nameToMidi("Bb3")).toBe(58);
    expect(nameToMidi("F♯2")).toBe(42);
    expect(nameToMidi("H4")).toBeNull();
    expect(nameToMidi("C12")).toBeNull();
    expect(midiToName(0)).toBe("C-1");
  });

  it("reports cents and rejects nonsense", () => {
    expect(frequencyToNote(445)!.cents).toBeCloseTo(19.56, 1);
    expect(frequencyToNote(0)).toBeNull();
    expect(frequencyToNote(Number.NaN)).toBeNull();
  });

  it("computes wavelength from v = f·λ", () => {
    expect(wavelength(343)).toBeCloseTo(1);
  });

  it("matches the backend Fourier coefficients", () => {
    expect(shapeCoefficient("square", 1)).toBeCloseTo(4 / Math.PI);
    expect(shapeCoefficient("square", 2)).toBe(0);
    expect(shapeCoefficient("triangle", 3)).toBeCloseTo(-8 / (9 * Math.PI ** 2));
    expect(shapeCoefficient("sawtooth", 2)).toBeCloseTo(-1 / Math.PI);
  });
});

describe("wav encoding", () => {
  it("writes a valid 16-bit mono header", async () => {
    const blob = encodeWav(new Float32Array([0, 1, -1, 0.5]), 8000);
    const view = new DataView(await blob.arrayBuffer());
    const tag = (o: number) => String.fromCharCode(...[0, 1, 2, 3].map((i) => view.getUint8(o + i)));
    expect(tag(0)).toBe("RIFF");
    expect(tag(8)).toBe("WAVE");
    expect(view.getUint32(24, true)).toBe(8000);
    expect(view.getUint32(40, true)).toBe(8);
    expect(view.getInt16(46, true)).toBe(32767);
    expect(view.getInt16(48, true)).toBe(-32768);
  });
});

describe("formatting", () => {
  it("formats durations and frequencies", () => {
    expect(formatDuration(75.4)).toBe("1:15");
    expect(formatHz(440)).toBe("440 Hz");
    expect(formatHz(2500)).toBe("2.5 kHz");
    expect(formatHz(10000)).toBe("10 kHz");
  });
});

describe("piano roll window", () => {
  it("shows short recordings whole", () => {
    expect(rollView(40, 12)).toEqual({ start: 0, span: 40 });
  });
  it("pages long recordings in 30 s windows that hold the playhead", () => {
    expect(rollView(3600, 0)).toEqual({ start: 0, span: 30 });
    expect(rollView(3600, 75)).toEqual({ start: 60, span: 30 });
    expect(rollView(3600, 1799.9)).toEqual({ start: 1770, span: 30 });
  });
  it("keeps the last window full", () => {
    expect(rollView(100, 95)).toEqual({ start: 70, span: 30 });
    expect(rollView(100, 500)).toEqual({ start: 70, span: 30 });
  });
});

describe("meter", () => {
  const waltz = { beats_per_bar: 3, first_downbeat_s: 0.5 };

  it("marks every bar's first beat, counted back from the first downbeat", () => {
    const beats = [0, 0.5, 1, 1.5, 2, 2.5, 3];
    expect(downbeats(beats, waltz)).toEqual([0.5, 2]);
    expect(downbeats(beats, null)).toEqual([]);
  });

  it("finds the score bar at a time, counting a pickup bar as bar 0", () => {
    // 3/4 at 120 BPM, a one-beat pickup from 0 s, bar 1 at 0.5 s, 1.5 s per bar
    expect(barAt(0.2, 120, waltz, 0)).toBe(0);
    expect(barAt(0.6, 120, waltz, 0)).toBe(1);
    expect(barAt(2.1, 120, waltz, 0)).toBe(2);
    // Detected downbeat a bar late: the score still starts on the earlier one
    expect(barAt(0.1, 120, { beats_per_bar: 4, first_downbeat_s: 2.0 }, 0)).toBe(0);
    expect(barAt(2.1, 120, { beats_per_bar: 4, first_downbeat_s: 2.0 }, 0)).toBe(1);
    // No meter: 4/4 from the start of the recording
    expect(barAt(4.1, 120, null)).toBe(2);
  });

  it("names the time signature", () => {
    expect(timeSignature({ numerator: 6, denominator: 8 })).toBe("6/8");
    expect(timeSignature(null)).toBe("4/4");
  });
});
