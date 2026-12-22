"""Generate the benchmark/example audio set (README §13) into examples/audio and examples/midi.

Every file is synthesised, so its ground truth is known exactly:

    a440.wav               pure 440 Hz sine (A4)
    c-major-scale.wav      C4→C5 piano scale @ 100 BPM
    chord-progression.wav  C – Am – F – G pads with a melody @ 120 BPM
    beat-interference.wav  440 Hz + 444 Hz → 4 Hz beating
    drum-groove.wav        kick / snare / hi-hat @ 100 BPM
    mixed-demo.wav         melody + chords + bass + drums (separation demo)

Run from the repo root:  backend/.venv/Scripts/python scripts/generate_examples.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.engines.pitch.notes import midi_to_frequency, midi_to_name  # noqa: E402
from app.engines.transcription.midi import notes_to_midi  # noqa: E402
from app.engines.wave import synth  # noqa: E402
from app.schemas.usr import NoteEvent  # noqa: E402

SR = 44100
AUDIO = ROOT / "examples" / "audio"
MIDI = ROOT / "examples" / "midi"


def note(midi: int, start: float, dur: float, vel: int = 90) -> NoteEvent:
    return NoteEvent(start_s=start, end_s=start + dur, midi=midi, name=midi_to_name(midi),
                     frequency_hz=midi_to_frequency(midi), velocity=vel, confidence=1.0)


def save(name: str, signal: np.ndarray) -> None:
    peak = np.abs(signal).max()
    if peak > 0:
        signal = signal * (10 ** (-1 / 20) / peak)
    (AUDIO / name).write_bytes(synth.to_wav_bytes(signal, SR))
    print(f"  {name:24s} {signal.size / SR:5.1f} s")


def drums(bars: int, bpm: float, rng: np.random.Generator) -> np.ndarray:
    beat = 60 / bpm
    out = np.zeros(int(bars * 4 * beat * SR) + SR)

    def hit(at: float, sig: np.ndarray) -> None:
        i = int(at * SR)
        out[i : i + sig.size] += sig[: max(0, out.size - i)]

    t = np.arange(int(0.25 * SR)) / SR
    kick = np.sin(2 * np.pi * (50 + 100 * np.exp(-t * 30)) * t) * np.exp(-t * 18)
    ts = np.arange(int(0.18 * SR)) / SR
    snare = (rng.uniform(-1, 1, ts.size) * 0.7 + 0.3 * np.sin(2 * np.pi * 190 * ts)) * np.exp(-ts * 25)
    th = np.arange(int(0.05 * SR)) / SR
    hat = np.diff(rng.uniform(-1, 1, th.size + 1)) * np.exp(-th * 90) * 0.35
    for b in range(bars * 4):
        at = b * beat
        if b % 4 in (0, 2):
            hit(at, kick)
        if b % 4 in (1, 3):
            hit(at, snare * 0.6)
        hit(at, hat)
        hit(at + beat / 2, hat * 0.7)
    return out


def main() -> None:
    AUDIO.mkdir(parents=True, exist_ok=True)
    MIDI.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    print("Generating examples:")

    save("a440.wav", synth.mix([{"frequency": 440.0, "amplitude": 0.8}], 3.0, SR))

    beat = 60 / 100
    scale = [note(m, i * beat, beat * 0.9) for i, m in enumerate([60, 62, 64, 65, 67, 69, 71, 72])]
    save("c-major-scale.wav", synth.render_notes(scale, sr=SR, instrument="piano"))
    (MIDI / "c-major-scale.mid").write_bytes(notes_to_midi(scale, bpm=100, track_name="C major scale"))

    beat = 0.5  # 120 BPM, 2 bars per chord
    chords = [[48, 52, 55], [45, 48, 52], [41, 45, 48], [43, 47, 50]]  # C Am F G
    pads = [note(m, i * 4 * beat, 4 * beat * 0.98, 60) for i, ch in enumerate(chords) for m in ch]
    melody_midis = [72, 74, 76, 72, 69, 72, 76, 74, 72, 69, 65, 69, 71, 74, 79, 77]
    melody = [note(m, i * beat, beat * 0.9, 100) for i, m in enumerate(melody_midis)]
    pad_sig = synth.render_notes(pads, sr=SR, instrument="strings")
    mel_sig = synth.render_notes(melody, sr=SR, instrument="flute")
    n = max(pad_sig.size, mel_sig.size)
    progression = np.pad(pad_sig, (0, n - pad_sig.size)) * 0.5 + np.pad(mel_sig, (0, n - mel_sig.size))
    save("chord-progression.wav", progression)
    (MIDI / "chord-progression-melody.mid").write_bytes(notes_to_midi(melody, bpm=120, track_name="Melody"))

    save("beat-interference.wav", synth.mix([{"frequency": 440.0, "amplitude": 0.5},
                                             {"frequency": 444.0, "amplitude": 0.5}], 4.0, SR))

    save("drum-groove.wav", drums(4, 100, rng))

    bass = [note(m, i * 4 * beat + k * beat, beat * 0.9, 90) for i, m in enumerate([36, 33, 29, 31]) for k in range(4)]
    bass_sig = synth.render_notes(bass, sr=SR, instrument="pluck")
    drum_sig = drums(4, 120, rng)
    n = max(pad_sig.size, mel_sig.size, bass_sig.size, drum_sig.size)
    mix = sum(np.pad(s, (0, n - s.size)) * g for s, g in ((pad_sig, 0.35), (mel_sig, 0.8), (bass_sig, 0.6),
                                                          (drum_sig, 0.5)))
    save("mixed-demo.wav", mix)
    print(f"Done -> {AUDIO.relative_to(ROOT)} and {MIDI.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
