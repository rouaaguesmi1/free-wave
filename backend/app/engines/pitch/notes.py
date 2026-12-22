"""Frequency ↔ MIDI ↔ note-name conversion in 12-tone equal temperament.

    f(m) = a4 · 2^((m − 69) / 12)        m = 69 + 12 · log2(f / a4)

MIDI 60 = C4 = 261.63 Hz and MIDI 69 = A4 = 440 Hz (scientific pitch notation).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

SHARP_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
_PITCH_CLASS = {
    "C": 0, "B#": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4, "FB": 4, "E#": 5, "F": 5,
    "F#": 6, "GB": 6, "G": 7, "G#": 8, "AB": 8, "A": 9, "A#": 10, "BB": 10, "B": 11, "CB": 11,
}
_NOTE_RE = re.compile(r"^\s*([A-Ga-g])([#b♯♭]?)(-?\d+)\s*$")


@dataclass(frozen=True)
class NoteInfo:
    name: str
    midi: int
    cents: float  # deviation of the input frequency from the nearest tempered note
    frequency_hz: float  # exact tempered frequency of `midi`


def midi_to_frequency(midi: float, a4_hz: float = 440.0) -> float:
    return a4_hz * 2.0 ** ((midi - 69.0) / 12.0)


def frequency_to_midi(frequency_hz: float, a4_hz: float = 440.0) -> float:
    if frequency_hz <= 0:
        raise ValueError("frequency must be positive")
    return 69.0 + 12.0 * math.log2(frequency_hz / a4_hz)


def midi_to_name(midi: int, *, flats: bool = False) -> str:
    names = FLAT_NAMES if flats else SHARP_NAMES
    return f"{names[midi % 12]}{midi // 12 - 1}"


def name_to_midi(name: str) -> int:
    match = _NOTE_RE.match(name)
    if not match:
        raise ValueError(f"Invalid note name '{name}' (expected e.g. 'A4', 'C#3', 'Bb2')")
    letter, accidental, octave = match.groups()
    accidental = {"♯": "#", "♭": "b"}.get(accidental, accidental)
    key = (letter.upper() + accidental.upper()) if accidental else letter.upper()
    if key not in _PITCH_CLASS:
        raise ValueError(f"Invalid note name '{name}'")
    pc = _PITCH_CLASS[key]
    octave_i = int(octave)
    # B#4 is enharmonically C5 and Cb4 is B3: adjust the octave accordingly.
    if key == "B#":
        octave_i += 1
    if key == "CB":
        octave_i -= 1
    midi = (octave_i + 1) * 12 + pc
    if not 0 <= midi <= 127:
        raise ValueError(f"Note '{name}' is outside the MIDI range")
    return midi


def frequency_to_note(frequency_hz: float, *, a4_hz: float = 440.0, flats: bool = False) -> NoteInfo | None:
    if not frequency_hz or frequency_hz <= 0 or not math.isfinite(frequency_hz):
        return None
    m = frequency_to_midi(frequency_hz, a4_hz)
    nearest = int(round(m))
    if not 0 <= nearest <= 127:
        return None
    return NoteInfo(
        name=midi_to_name(nearest, flats=flats),
        midi=nearest,
        cents=(m - nearest) * 100.0,
        frequency_hz=midi_to_frequency(nearest, a4_hz),
    )


def wavelength_m(frequency_hz: float, speed_m_s: float = 343.0) -> float:
    """λ = v / f (speed of sound in air at 20 °C ≈ 343 m/s)."""
    return speed_m_s / frequency_hz
