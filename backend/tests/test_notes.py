import pytest

from app.engines.pitch.notes import (
    frequency_to_midi,
    frequency_to_note,
    midi_to_frequency,
    midi_to_name,
    name_to_midi,
    wavelength_m,
)

# README §4.3 reference table (12-TET, A4 = 440 Hz)
REFERENCE = [("C4", 261.63), ("D4", 293.66), ("E4", 329.63), ("F4", 349.23), ("G4", 392.00), ("A4", 440.00),
             ("B4", 493.88), ("C5", 523.25)]


@pytest.mark.parametrize("name,freq", REFERENCE)
def test_reference_table(name, freq):
    assert midi_to_frequency(name_to_midi(name)) == pytest.approx(freq, abs=0.01)
    assert frequency_to_note(freq).name == name


def test_midi_anchor_points():
    assert name_to_midi("A4") == 69
    assert name_to_midi("C4") == 60
    assert name_to_midi("C-1") == 0
    assert midi_to_name(127) == "G9"
    assert frequency_to_midi(880) == pytest.approx(81)


@pytest.mark.parametrize("name,midi", [("C#4", 61), ("Db4", 61), ("Bb3", 58), ("B#3", 60), ("Cb4", 59), ("e4", 64),
                                       ("F♯2", 42)])
def test_accidentals_and_enharmonics(name, midi):
    assert name_to_midi(name) == midi


def test_flat_spelling():
    assert midi_to_name(70, flats=True) == "Bb4"


def test_cents_deviation():
    note = frequency_to_note(445.0)
    assert note.name == "A4"
    assert note.cents == pytest.approx(19.56, abs=0.05)


def test_alternate_tuning():
    assert frequency_to_note(432.0, a4_hz=432.0).cents == pytest.approx(0, abs=1e-9)


@pytest.mark.parametrize("bad", ["H4", "A", "C#", "", "A4.5", "C12"])
def test_invalid_names(bad):
    with pytest.raises(ValueError):
        name_to_midi(bad)


def test_non_positive_frequency():
    assert frequency_to_note(0) is None
    assert frequency_to_note(-5) is None


def test_wavelength():
    # v = f·λ → λ = 343 / 343 Hz = 1 m
    assert wavelength_m(343.0) == pytest.approx(1.0)
