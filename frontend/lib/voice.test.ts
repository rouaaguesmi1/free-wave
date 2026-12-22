import { describe, expect, it } from "vitest";

import type { Phrase, SpeechSegment, SpokenWord } from "./usr";
import {
  contourSummary,
  flattenWords,
  joinsPrevious,
  languageName,
  semitones,
  variationWord,
  wordAt,
} from "./voice";

const word = (text: string, start_s: number, end_s: number): SpokenWord => ({
  text,
  start_s,
  end_s,
  confidence: 0.9,
});
const words = [
  word("the", 0.5, 0.7),
  word("sound", 0.75, 1.2),
  word("travels", 2.0, 2.6),
];

describe("wordAt", () => {
  it("finds the word being spoken", () => {
    expect(wordAt(words, 0.6)).toBe(0);
    expect(wordAt(words, 0.75)).toBe(1);
    expect(wordAt(words, 2.3)).toBe(2);
  });

  it("holds a word briefly after it ends, then lets go", () => {
    expect(wordAt(words, 1.35)).toBe(1);
    expect(wordAt(words, 1.6)).toBe(-1);
  });

  it("tolerates a seek that lands just before a word's start", () => {
    expect(wordAt(words, 1.99)).toBe(2);
  });

  it("returns -1 before the first word and for an empty transcript", () => {
    expect(wordAt(words, 0.1)).toBe(-1);
    expect(wordAt([], 1)).toBe(-1);
  });
});

describe("joinsPrevious", () => {
  it("joins elisions, hyphenated pieces and punctuation, not ordinary words", () => {
    expect(["'heure", "-ce", "?", ","].map(joinsPrevious)).toEqual([
      true,
      true,
      true,
      true,
    ]);
    expect(["que", "Can", "été"].map(joinsPrevious)).toEqual([
      false,
      false,
      false,
    ]);
  });
});

describe("flattenWords", () => {
  it("keeps the order and remembers each word's segment", () => {
    const segments = [
      {
        start_s: 0.5,
        end_s: 1.2,
        text: "The sound",
        confidence: 0.9,
        words: words.slice(0, 2),
      },
      {
        start_s: 2.0,
        end_s: 2.6,
        text: "travels",
        confidence: 0.9,
        words: words.slice(2),
      },
    ] as SpeechSegment[];
    const flat = flattenWords(segments);
    expect(flat.words.map((w) => w.text)).toEqual(["the", "sound", "travels"]);
    expect(flat.segmentOf).toEqual([0, 0, 1]);
  });
});

describe("phrase and pitch wording", () => {
  const phrase = (contour: Phrase["contour"]) =>
    ({
      start_s: 0,
      end_s: 1,
      median_hz: null,
      final_slope_st_per_s: null,
      contour,
    }) as Phrase;

  it("counts phrase endings and leaves out unvoiced phrases", () => {
    expect(
      contourSummary([
        phrase("falling"),
        phrase("rising"),
        phrase("falling"),
        phrase("unvoiced"),
      ]),
    ).toBe("1 rising, 2 falling");
    expect(contourSummary([phrase("unvoiced")])).toBe("none measured");
  });

  it("measures semitones and names the variation", () => {
    expect(semitones(440, 220)).toBeCloseTo(12);
    expect(variationWord(1)).toMatch(/monotone/);
    expect(variationWord(3.5)).toMatch(/expressive/);
  });

  it("names known languages and passes unknown codes through", () => {
    expect(languageName("fr")).toBe("French");
    expect(languageName("sw")).toBe("sw");
  });
});
