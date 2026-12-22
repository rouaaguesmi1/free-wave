"""Text and symbols → music. Deterministic, explainable mappings.

Each scheme returns note events **and** a mapping table (token → note → duration), so a
user can see exactly how every character became a sound. The mapping is reproducible:
the same text, scheme, scale and tempo always produce the same music.

Schemes
-------
letters    a–z → scale degrees (a = degree 1 of the base octave, climbing through the scale).
           Vowels last a quarter note, consonants an eighth, capitals are accented.
           Space = eighth rest, punctuation = quarter rest, digits = degree n.
syllables  Words are split into vowel-group syllables, one note per syllable. Pitch comes from
           a stable hash of the syllable, length from its size. Sentences end on the tonic (a cadence).
ascii      Character code modulo the scale span gives the degree. Dense and machine-like.
"""

from __future__ import annotations

import re
import zlib
from dataclasses import dataclass
from typing import Literal

from app.engines.pitch.notes import midi_to_frequency, midi_to_name, name_to_midi
from app.schemas.usr import NoteEvent

SCALES: dict[str, list[int]] = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "pentatonic_major": [0, 2, 4, 7, 9],
    "pentatonic_minor": [0, 3, 5, 7, 10],
    "blues": [0, 3, 5, 6, 7, 10],
    "chromatic": list(range(12)),
}
Scheme = Literal["letters", "syllables", "ascii"]
VOWELS = set("aeiouyàâäéèêëîïôöùûü")
PUNCT_REST = set(".,;:!?—-")


@dataclass
class Step:
    token: str
    degree: int | None  # None → rest
    beats: float
    accent: bool = False
    cadence: bool = False


def degree_to_midi(degree: int, tonic_midi: int, scale: list[int]) -> int:
    octave, idx = divmod(degree, len(scale))
    return tonic_midi + 12 * octave + scale[idx]


def _letters(text: str, span: int) -> list[Step]:
    steps = []
    for ch in text:
        low = ch.lower()
        if "a" <= low <= "z":
            steps.append(Step(ch, (ord(low) - 97) % span, 1.0 if low in VOWELS else 0.5, accent=ch.isupper()))
        elif ch.isdigit():
            steps.append(Step(ch, int(ch) % span, 0.5))
        elif ch.isspace():
            if steps and steps[-1].token != " ":
                steps.append(Step(" ", None, 0.5))
        elif ch in PUNCT_REST:
            steps.append(Step(ch, None, 1.0))
        elif ch.isalpha():  # accented / non-latin letters: stable degree from the code point
            steps.append(Step(ch, ord(ch) % span, 1.0 if low in VOWELS else 0.5))
    return steps


_V = "aeiouyàâäéèêëîïôöùûü"
_SYLLABLE_RE = re.compile(rf"[^{_V}]*[{_V}]+", re.IGNORECASE)


def syllables(word: str) -> list[str]:
    """Rough orthographic syllables: (consonants)(vowel group); trailing consonants join the last one."""
    parts = _SYLLABLE_RE.findall(word)
    if not parts:
        return [word] if word else []
    trailing = word[sum(len(p) for p in parts):]
    parts[-1] += trailing
    return parts


def _syllables(text: str, span: int) -> list[Step]:
    steps: list[Step] = []
    for token in re.findall(r"[\w'’]+|[.!?]+|[,;:—-]", text):
        if token[0] in ".!?":
            if steps and steps[-1].degree is not None:
                steps[-1].degree = 0  # resolve the phrase on the tonic
                steps[-1].beats = max(steps[-1].beats, 2.0)
                steps[-1].cadence = True
            steps.append(Step(token, None, 1.0))
            continue
        if token in {",", ";", ":", "—", "-"}:
            steps.append(Step(token, None, 0.5))
            continue
        parts = syllables(token.lower())
        for i, syl in enumerate(parts):
            beats = 0.5 if len(syl) <= 2 else 1.0 if len(syl) <= 4 else 1.5
            if i == len(parts) - 1:
                beats += 0.5  # word endings breathe
            degree = zlib.crc32(syl.encode("utf-8")) % span
            steps.append(Step(syl, degree, beats, accent=(i == 0 and token[0].isupper())))
    return steps


def _ascii(text: str, span: int) -> list[Step]:
    return [Step(ch, None if ch.isspace() else ord(ch) % span, 0.5) for ch in text]


def text_to_notes(text: str, *, scheme: Scheme = "letters", scale: str = "major", tonic: str = "C4",
                  bpm: float = 100.0, octaves: int = 2) -> tuple[list[NoteEvent], list[dict]]:
    if scale not in SCALES:
        raise ValueError(f"Unknown scale '{scale}'. Available: {', '.join(SCALES)}")
    intervals = SCALES[scale]
    tonic_midi = name_to_midi(tonic)
    span = len(intervals) * max(1, octaves)
    steps = {"letters": _letters, "syllables": _syllables, "ascii": _ascii}[scheme](text, span)
    return steps_to_notes(steps, tonic_midi, intervals, bpm)


def steps_to_notes(steps: list[Step], tonic_midi: int, intervals: list[int], bpm: float) -> tuple[list[NoteEvent], list[dict]]:
    beat_s = 60.0 / bpm
    t = 0.0
    notes: list[NoteEvent] = []
    mapping: list[dict] = []
    for st in steps:
        dur = st.beats * beat_s
        if st.degree is None:
            mapping.append({"token": st.token, "note": None, "beats": st.beats, "start_s": round(t, 4)})
        else:
            midi = max(0, min(127, degree_to_midi(st.degree, tonic_midi, intervals)))
            notes.append(NoteEvent(
                start_s=round(t, 4), end_s=round(t + dur * 0.95, 4), midi=midi, name=midi_to_name(midi),
                frequency_hz=round(midi_to_frequency(midi), 3), velocity=112 if st.accent or st.cadence else 84,
                confidence=1.0,
            ))
            mapping.append({"token": st.token, "note": midi_to_name(midi), "beats": st.beats,
                            "start_s": round(t, 4), "degree": st.degree + 1})
        t += dur
    return notes, mapping


def symbols_to_notes(sequence: str, mapping: dict[str, str | None], *, bpm: float = 100.0,
                     beats: float = 0.5, separator: str | None = None) -> tuple[list[NoteEvent], list[dict]]:
    """User-defined alphabet: each symbol maps to a note name (e.g. 'A4') or None for a rest."""
    tokens = sequence.split(separator) if separator else list(sequence)
    beat_s = 60.0 / bpm
    t = 0.0
    notes, table = [], []
    for tok in tokens:
        if tok == "" or tok not in mapping:
            table.append({"token": tok, "note": None, "beats": beats, "start_s": round(t, 4), "unmapped": tok != ""})
            t += beats * beat_s
            continue
        target = mapping[tok]
        if target:
            midi = name_to_midi(target)
            notes.append(NoteEvent(start_s=round(t, 4), end_s=round(t + beats * beat_s * 0.95, 4), midi=midi,
                                   name=midi_to_name(midi), frequency_hz=round(midi_to_frequency(midi), 3),
                                   velocity=90, confidence=1.0))
        table.append({"token": tok, "note": target, "beats": beats, "start_s": round(t, 4)})
        t += beats * beat_s
    return notes, table
