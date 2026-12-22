/** Voice Lab helpers: word lookup at the playhead, phrase summaries, vowel references, languages. */
import type { Phrase, SpeechSegment, SpokenWord } from "./usr";

/** A word stays highlighted this long after it ends, so short gaps between words don't flicker. */
const WORD_HOLD_S = 0.25;
/** Seeking to a word's start can land a hair before it (media time is rounded), so allow this much. */
const WORD_LEAD_S = 0.02;

/** Index of the word being spoken at `t` (last word starting at or before t), or -1 between words. */
export function wordAt(words: SpokenWord[], t: number): number {
  let lo = 0;
  let hi = words.length - 1;
  let found = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (words[mid].start_s <= t + WORD_LEAD_S) {
      found = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return found >= 0 && t < words[found].end_s + WORD_HOLD_S ? found : -1;
}

/** Whisper splits "l'heure" and "est-ce" into pieces; these join the previous word without a space. */
export function joinsPrevious(text: string): boolean {
  return /^['’\-.,!?;:)\]}%»…]/.test(text);
}

/** Every word of a transcript in order, with the segment each belongs to. */
export function flattenWords(segments: SpeechSegment[]): {
  words: SpokenWord[];
  segmentOf: number[];
} {
  const words: SpokenWord[] = [];
  const segmentOf: number[] = [];
  segments.forEach((s, i) =>
    s.words.forEach((w) => {
      words.push(w);
      segmentOf.push(i);
    }),
  );
  return { words, segmentOf };
}

export function semitones(hz: number, ref: number): number {
  return 12 * Math.log2(hz / ref);
}

/** "2 rising, 5 falling, 1 level" (unvoiced phrases are left out). */
export function contourSummary(phrases: Phrase[]): string {
  const count = { rising: 0, falling: 0, level: 0 };
  for (const p of phrases) if (p.contour !== "unvoiced") count[p.contour] += 1;
  const parts = (["rising", "falling", "level"] as const)
    .filter((k) => count[k] > 0)
    .map((k) => `${count[k]} ${k}`);
  return parts.join(", ") || "none measured";
}

/** Plain-language reading of the pitch variation (standard deviation in semitones). */
export function variationWord(st: number): string {
  if (st < 1.5) return "narrow, close to a monotone";
  if (st < 3) return "moderate";
  if (st < 5) return "wide, expressive";
  return "very wide (or singing)";
}

/**
 * Reference vowels: averages across adult women and men speaking American English
 * (Hillenbrand, Getty, Clark & Wheeler, 1995). Formant positions shift with every vocal tract,
 * so these show where vowels tend to fall, not where a given voice should be.
 */
export const VOWEL_REFERENCES: {
  ipa: string;
  word: string;
  f1: number;
  f2: number;
}[] = [
  { ipa: "i", word: "heed", f1: 390, f2: 2542 },
  { ipa: "ɪ", word: "hid", f1: 455, f2: 2200 },
  { ipa: "ɛ", word: "head", f1: 656, f2: 1929 },
  { ipa: "æ", word: "had", f1: 629, f2: 2151 },
  { ipa: "ʌ", word: "hud", f1: 688, f2: 1313 },
  { ipa: "ɑ", word: "hod", f1: 852, f2: 1442 },
  { ipa: "ɔ", word: "hawed", f1: 717, f2: 1067 },
  { ipa: "ʊ", word: "hood", f1: 494, f2: 1174 },
  { ipa: "u", word: "who'd", f1: 419, f2: 1051 },
];

/** A short list of Whisper's languages (it knows about a hundred); "" means detect automatically. */
export const SPEECH_LANGUAGES: { value: string; label: string }[] = [
  { value: "", label: "Detect automatically" },
  { value: "en", label: "English" },
  { value: "fr", label: "French" },
  { value: "ar", label: "Arabic" },
  { value: "es", label: "Spanish" },
  { value: "de", label: "German" },
  { value: "it", label: "Italian" },
  { value: "pt", label: "Portuguese" },
  { value: "nl", label: "Dutch" },
  { value: "tr", label: "Turkish" },
  { value: "ru", label: "Russian" },
  { value: "zh", label: "Chinese" },
  { value: "ja", label: "Japanese" },
  { value: "ko", label: "Korean" },
  { value: "hi", label: "Hindi" },
];

const LANGUAGE_NAMES: Record<string, string> = Object.fromEntries(
  SPEECH_LANGUAGES.filter((l) => l.value).map((l) => [l.value, l.label]),
);

export function languageName(code: string): string {
  return LANGUAGE_NAMES[code] ?? code;
}
