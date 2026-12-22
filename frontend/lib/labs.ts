/** The labs, in the order the README introduces them (the Voice Lab came later and is appended). `glyph` is an SVG path (viewBox 0 0 40 16)
 *  showing each lab's own kind of signal; it doubles as the rack's icon. */
export type Lab = { href: string; name: string; purpose: string; glyph: string };

export const LABS: Lab[] = [
  {
    href: "/sound-lab",
    name: "Sound Lab",
    purpose: "Upload or record audio and inspect its waveform, spectrum and spectrogram.",
    glyph: "M0 8 L3 8 L5 3 L7 13 L9 5 L11 11 L13 7 L15 9 L17 2 L19 14 L21 6 L23 10 L25 8 L40 8",
  },
  {
    href: "/music-studio",
    name: "Music Studio",
    purpose: "Turn a recording into notes, chords, key and tempo, then export MIDI or sheet music.",
    glyph: "M2 12 H10 M12 8 H18 M20 10 H26 M28 4 H38",
  },
  {
    href: "/wave-lab",
    name: "Wave Lab",
    purpose: "Build waves from frequency, amplitude and phase, and hear them interfere.",
    glyph: "M0 8 C5 0 5 0 10 8 S15 16 20 8 S25 0 30 8 S35 16 40 8",
  },
  {
    href: "/instrument-lab",
    name: "Instrument Lab",
    purpose: "Describe a sound's timbre, estimate its instrument family, and split it into stems.",
    glyph: "M2 14 V6 M8 14 V3 M14 14 V9 M20 14 V5 M26 14 V11 M32 14 V7 M38 14 V12",
  },
  {
    href: "/emotion-lab",
    name: "Emotion Lab",
    purpose: "Estimate musical mood on the valence–arousal plane, moment by moment.",
    glyph: "M4 12 C10 12 12 4 20 4 S30 12 36 10",
  },
  {
    href: "/visual-universe",
    name: "Visual Universe",
    purpose: "A 3D particle world driven by the music's own features and live spectrum.",
    glyph: "M6 8 m-2 0 a2 2 0 1 0 4 0 a2 2 0 1 0 -4 0 M18 5 m-1 0 a1 1 0 1 0 2 0 a1 1 0 1 0 -2 0 M28 10 m-3 0 a3 3 0 1 0 6 0 a3 3 0 1 0 -6 0 M36 4 m-1 0 a1 1 0 1 0 2 0 a1 1 0 1 0 -2 0",
  },
  {
    href: "/translation-studio",
    name: "Translation Studio",
    purpose: "Translate text and symbols into melodies, then analyse them like any recording.",
    glyph: "M2 4 H12 M2 8 H9 M2 12 H11 M16 8 H22 M20 5 L23 8 L20 11 M28 12 H32 M32 12 V4 M34 10 H38",
  },
  {
    href: "/voice-lab",
    name: "Voice Lab",
    purpose: "Write down what was said, and measure a speaking voice: pitch, intonation, vowels and pace.",
    glyph: "M0 10 C3 7 6 6 9 8 S13 11 15 10 M19 9 C22 5 26 4 29 6 M33 9 C35 7 37 4 40 2",
  },
];

export const VOICE_LAB = LABS[7];
