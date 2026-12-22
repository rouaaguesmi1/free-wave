import numpy as np
import pytest

from app.engines.translation import text as textlib
from app.engines.wave import synth

SR = 44100


def test_sine_matches_formula():
    t = np.arange(1000) / SR
    x = synth.periodic_wave(t, 440.0, amplitude=0.7, phase=0.3, shape="sine", sr=SR)
    assert np.allclose(x, 0.7 * np.sin(2 * np.pi * 440.0 * t + 0.3))


def test_square_coefficients():
    b = synth.fourier_coefficients("square", 7)
    assert b[1] == pytest.approx(4 / np.pi)
    assert b[2] == 0 and b[4] == 0
    assert b[3] == pytest.approx(4 / (3 * np.pi))


@pytest.mark.parametrize("shape", ["square", "sawtooth", "triangle"])
def test_band_limited_shapes_have_no_energy_above_nyquist(shape):
    x = synth.mix([{"frequency": 3000.0, "shape": shape}], 0.5, SR)
    spec = np.abs(np.fft.rfft(x))
    freqs = np.fft.rfftfreq(x.size, 1 / SR)
    harmonics = [k * 3000.0 for k in range(1, 8)]
    for f in freqs[spec > spec.max() * 0.01]:
        assert min(abs(f - h) for h in harmonics) < 5  # only exact harmonics below Nyquist


def test_triangle_peak_amplitude():
    x = synth.mix([{"frequency": 100.0, "shape": "triangle"}], 0.1, SR)
    assert np.abs(x).max() == pytest.approx(1.0, abs=0.02)


def test_destructive_interference():
    x = synth.mix([{"frequency": 440.0, "phase": 0.0}, {"frequency": 440.0, "phase": np.pi}], 0.2, SR)
    assert np.abs(x).max() < 1e-9


def test_beat_frequency():
    assert synth.beat_frequency(440.0, 444.0) == 4.0


def test_custom_harmonics_override_shape():
    t = np.arange(500) / SR
    x = synth.periodic_wave(t, 200.0, harmonics=[(1.0, 0.0), (0.5, 0.0)], sr=SR)
    ref = np.sin(2 * np.pi * 200 * t) + 0.5 * np.sin(2 * np.pi * 400 * t)
    assert np.allclose(x, ref)


@pytest.mark.parametrize("instrument", list(synth.INSTRUMENT_PRESETS))
def test_render_notes_peak_normalised(instrument):
    from app.schemas.usr import NoteEvent

    notes = [NoteEvent(start_s=0, end_s=0.3, midi=69, name="A4", frequency_hz=440.0, velocity=100, confidence=1)]
    x = synth.render_notes(notes, sr=SR, instrument=instrument)
    assert np.abs(x).max() == pytest.approx(10 ** (-1 / 20), abs=1e-3)


def test_wav_bytes_header():
    data = synth.to_wav_bytes(np.zeros(100), SR)
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE"


# ---------------------------------------------------------------- translation


def test_letters_scheme_maps_alphabet_to_scale():
    notes, mapping = textlib.text_to_notes("abc", scheme="letters", scale="major", tonic="C4")
    assert [n.name for n in notes] == ["C4", "D4", "E4"]
    assert mapping[0]["token"] == "a" and mapping[0]["degree"] == 1


def test_letters_vowels_longer_and_rests():
    notes, mapping = textlib.text_to_notes("ab. c", bpm=60)
    assert notes[0].end_s - notes[0].start_s > notes[1].end_s - notes[1].start_s  # vowel 'a' > consonant 'b'
    assert [m["note"] for m in mapping].count(None) == 2  # '.' and ' '


def test_translation_is_deterministic():
    a = textlib.text_to_notes("Hello, world!", scheme="syllables")
    b = textlib.text_to_notes("Hello, world!", scheme="syllables")
    assert [n.midi for n in a[0]] == [n.midi for n in b[0]]


def test_syllables_scheme_cadence_on_tonic():
    notes, _ = textlib.text_to_notes("Music is mathematics.", scheme="syllables", tonic="D4", scale="minor")
    assert notes[-1].name == "D4"
    assert notes[-1].velocity > notes[0].velocity or notes[-1].velocity == 112


def test_syllable_splitting():
    assert textlib.syllables("music") == ["mu", "sic"]
    assert textlib.syllables("rhythm") == ["rhythm"]  # one vowel group; trailing consonants join it
    assert textlib.syllables("melody") == ["me", "lo", "dy"]
    assert textlib.syllables("a") == ["a"]


def test_notes_stay_in_scale():
    notes, _ = textlib.text_to_notes("the quick brown fox jumps over the lazy dog", scale="pentatonic_minor",
                                     tonic="A3", octaves=3, scheme="ascii")
    allowed = {0, 3, 5, 7, 10}
    assert all((n.midi - 57) % 12 in allowed for n in notes)


def test_symbols_mapping():
    notes, table = textlib.symbols_to_notes("*-*?", {"*": "C5", "-": None}, bpm=120)
    assert [n.name for n in notes] == ["C5", "C5"]
    assert table[3]["unmapped"] is True


def test_unknown_scale_rejected():
    with pytest.raises(ValueError):
        textlib.text_to_notes("abc", scale="lydian-ultra")
