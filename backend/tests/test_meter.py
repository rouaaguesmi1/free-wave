"""Meter, triplets and pickup bars: from beats to time signatures, and onto the score."""

from __future__ import annotations

import io
import xml.etree.ElementTree as ET
from pathlib import Path

import mido
import numpy as np
import pytest

from app.engines.pitch.notes import midi_to_frequency, midi_to_name
from app.engines.transcription import meter as meterlib
from app.engines.transcription.midi import midi_time_signature, notes_to_midi
from app.engines.transcription.musicxml import make_grid, notes_to_musicxml
from app.schemas.usr import ChordEvent, Meter, NoteEvent

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "audio"


def _note(midi: int, start: float, end: float, voice: str = "melody") -> NoteEvent:
    return NoteEvent(start_s=start, end_s=end, midi=midi, name=midi_to_name(midi),
                     frequency_hz=midi_to_frequency(midi), velocity=90, confidence=1.0, voice=voice)


def _chords(labels: list[str], beat: float) -> list[ChordEvent]:
    return [ChordEvent(start_s=i * beat, end_s=(i + 1) * beat, label=lab, root=lab.rstrip("m"),
                       quality="minor" if lab.endswith("m") else "major", confidence=1.0)
            for i, lab in enumerate(labels)]


def _score(xml: str) -> ET.Element:
    return ET.fromstring(xml.split("\n", 2)[2])  # skip the XML declaration and DOCTYPE


def _bar_lengths(root: ET.Element) -> list[tuple[str, dict[str, int]]]:
    """Per measure: its number and the summed durations on each staff (chord tones counted once)."""
    out = []
    for m in root.iter("measure"):
        per: dict[str, int] = {}
        for n in m.findall("note"):
            if n.find("chord") is None:
                staff = n.findtext("staff") or "1"
                per[staff] = per.get(staff, 0) + int(n.findtext("duration"))
        out.append((m.get("number"), per))
    return out


# ---- grouping and subdivision, from per-beat evidence ---------------------------------------


def test_chords_changing_every_three_beats_make_three_four_from_the_right_beat():
    beat = 0.5
    beats = [i * beat for i in range(24)]
    # The tracker starts one beat before bar 1: changes fall on beats 1, 4, 7…
    labels = ["G"] + [lab for ch in ["C", "F", "G", "C", "Am", "F", "G"] for lab in [ch] * 3] + ["C", "C"]
    m = meterlib.estimate_meter(beats, np.zeros(0), 43.0, [], _chords(labels, beat))
    assert (m.numerator, m.denominator, m.subdivision) == (3, 4, "simple")
    assert m.first_downbeat_s == pytest.approx(0.5)
    assert m.confidence > 0.5 and any("chords change on beat 1" in e for e in m.evidence)


def test_bass_on_every_fourth_beat_makes_four_four():
    beat = 0.5
    beats = [i * beat for i in range(16)]
    bass = [_note(36, i * beat, i * beat + 0.4, "accompaniment") for i in range(2, 16, 4)]
    pads = [_note(60, i * beat, i * beat + 0.4, "accompaniment") for i in range(16) if i % 4 != 2]
    m = meterlib.estimate_meter(beats, np.zeros(0), 43.0, bass + pads, [])
    assert (m.numerator, m.denominator) == (4, 4)
    assert m.first_downbeat_s == pytest.approx(1.0)


def test_onsets_on_thirds_of_the_beat_make_compound_time():
    beat = 0.75
    beats = [i * beat for i in range(16)]
    onsets = [b + k * beat / 3 for b in beats[:-1] for k in range(3)]
    labels = [lab for ch in ["Am", "E", "Am", "E", "F", "G", "Am", "Am"] for lab in [ch] * 2]
    m = meterlib.estimate_meter(beats, np.zeros(0), 43.0, [], _chords(labels, beat), onset_groups=[onsets])
    assert (m.numerator, m.denominator, m.beats_per_bar, m.subdivision) == (6, 8, 2, "compound")


def test_too_few_beats_say_nothing_about_meter():
    assert meterlib.estimate_meter([0.0, 0.5, 1.0, 1.5], np.zeros(0), 43.0, [], []) is None


def test_a_beat_splits_in_three_or_two_whatever_its_lag():
    for lag in (0.0, -0.05, 0.06):  # a tracker running late or early shifts every onset alike
        assert meterlib.split_of([lag, 1 / 3 + lag, 2 / 3 + lag]) == 3
        assert meterlib.split_of([lag, 2 / 3 + lag]) == 3  # long-short: a swung pair
        assert meterlib.split_of([lag, 0.5 + lag]) == 2
        assert meterlib.split_of([lag, 0.25 + lag, 0.5 + lag, 0.75 + lag]) == 2
    assert meterlib.split_of([0.0]) == 0  # one onset says nothing


def test_a_few_triplet_beats_in_four_four_are_not_compound_time():
    beat = 0.5
    beats = np.arange(17) * beat
    straight = [b + f for b in beats[:-1] for f in (0.0, 0.5 * beat)]
    triplets = [b + k * beat / 3 for b in beats[2:6:2] for k in range(3)]  # beats 2 and 4 hold triplets
    sub = meterlib.subdivision([sorted(set(straight) - {beats[2] + 0.25, beats[4] + 0.25} | set(triplets))], beats)
    assert not sub.compound and sub.ternary_beats == 2


# ---- the example recordings, whose meter is known ------------------------------------------


@pytest.mark.parametrize("name,signature,bpm,bar_s,downbeat", [
    ("waltz.wav", (3, 4), 120, 1.5, 0.5),
    ("six-eight.wav", (6, 8), 80, 1.5, 0.0),
    ("triplets.wav", (4, 4), 100, 2.4, 0.0),
    ("chord-progression.wav", (4, 4), 120, 2.0, 0.0),
])
def test_example_recordings_get_their_meter_and_downbeat(client, name, signature, bpm, bar_s, downbeat):
    path = EXAMPLES / name
    if not path.exists():
        pytest.skip("examples not generated (scripts/generate_examples.py)")
    aid = client.post("/api/audio/upload", files={"file": (name, path.read_bytes(), "audio/wav")}).json()[
        "metadata"]["audio_id"]
    mf = client.post("/api/audio/analyze", json={"audio_id": aid, "stages": ["musical"]}).json()["musical_features"]
    client.delete(f"/api/audio/{aid}")
    m = mf["meter"]
    assert (m["numerator"], m["denominator"]) == signature
    assert mf["tempo"]["bpm"] == pytest.approx(bpm, rel=0.03)  # 6/8 used to read as 40 BPM: the bar
    # The detected downbeat is a real one: a whole number of bars from the known first downbeat.
    bars = (m["first_downbeat_s"] - downbeat) / bar_s
    assert bars == pytest.approx(round(bars), abs=0.06)


# ---- the score -----------------------------------------------------------------------------


def test_triplet_beat_is_written_as_a_tuplet():
    beat = 0.5  # 120 BPM, 4/4: quarter, two 8ths, a triplet, quarter
    starts = [0.0, 0.5, 0.75, 1.0, 1.0 + beat / 3, 1.0 + 2 * beat / 3, 1.5]
    ends = starts[1:] + [2.0]
    notes = [_note(72 + i, a, b - 0.02) for i, (a, b) in enumerate(zip(starts, ends))]
    root = _score(notes_to_musicxml(notes, bpm=120))
    upper = root.find("part/measure").findall("note")
    triplets = [n for n in upper if n.find("time-modification") is not None]
    assert [n.findtext("type") for n in triplets] == ["eighth"] * 3
    assert triplets[0].find("time-modification/actual-notes").text == "3"
    assert triplets[0].find("notations/tuplet").get("type") == "start"
    assert triplets[-1].find("notations/tuplet").get("type") == "stop"
    # The straight 8ths stay straight, and the bar adds up.
    assert [n.findtext("type") for n in upper if n.find("time-modification") is None] == ["quarter", "eighth", "eighth", "quarter"]
    assert _bar_lengths(root)[0][1] == {"1": 48}


def test_straight_eighths_never_become_triplets():
    notes = [_note(60 + i % 7, i * 0.25 + 0.03 * (i % 3 == 1), i * 0.25 + 0.22) for i in range(16)]
    xml = notes_to_musicxml(notes, bpm=120)
    assert "time-modification" not in xml


def test_music_before_the_first_downbeat_becomes_a_pickup_bar():
    beat = 0.5
    meter = Meter(numerator=3, denominator=4, beats_per_bar=3, subdivision="simple", first_downbeat_s=0.5,
                  confidence=0.8)
    notes = [_note(67, 0.0, 0.48)] + [_note(72, 0.5 + 3 * beat * i, 0.5 + 3 * beat * (i + 1) - 0.02) for i in range(3)]
    root = _score(notes_to_musicxml(notes, bpm=120, meter=meter))
    first = root.find("part/measure")
    assert first.get("number") == "0" and first.get("implicit") == "yes"
    assert first.find("attributes/time/beats").text == "3"
    bars = _bar_lengths(root)
    assert bars[0] == ("0", {"1": 12})  # one beat of pickup
    assert all(per == {"1": 36} for _, per in bars[1:])
    assert [n.findtext("type") for n in root.findall("part/measure")[1].findall("note")] == ["half"]


def test_six_eight_bars_and_dotted_quarter_tempo():
    e = 0.25  # 8ths at 240 per minute: the dotted quarter at 80
    meter = Meter(numerator=6, denominator=8, beats_per_bar=2, subdivision="compound", first_downbeat_s=0.0,
                  confidence=0.8)
    notes = [_note(69 + k % 3, k * e, k * e + 0.23) for k in range(12)]
    root = _score(notes_to_musicxml(notes, bpm=80, meter=meter))
    assert root.find(".//time/beats").text == "6" and root.find(".//time/beat-type").text == "8"
    assert root.find(".//metronome/beat-unit-dot") is not None
    assert float(root.find(".//sound").get("tempo")) == pytest.approx(120)  # quarters per minute
    assert all(per == {"1": 36} for _, per in _bar_lengths(root))
    assert {n.findtext("type") for n in root.iter("note")} == {"eighth"}
    assert "time-modification" not in ET.tostring(root, encoding="unicode")


def test_two_staves_end_on_the_same_barline_with_triplets_and_a_pickup():
    meter = Meter(numerator=4, denominator=4, beats_per_bar=4, subdivision="simple", first_downbeat_s=0.5,
                  confidence=0.8)
    lead = [_note(72, 0.0, 0.45), *(_note(74 + k, 0.5 + k / 6, 0.5 + (k + 1) / 6 - 0.01) for k in range(3)),
            _note(76, 1.0, 2.6)]
    pads = [_note(m, 0.5, 2.5, "accompaniment") for m in (48, 52, 55)]
    root = _score(notes_to_musicxml(lead + pads, bpm=120, meter=meter))
    for number, per in _bar_lengths(root):
        assert len(set(per.values())) == 1, (number, per)  # both staves fill each bar equally
    assert _bar_lengths(root)[0] == ("0", {"1": 12, "2": 12})


def test_grid_takes_out_onset_lag_and_finds_bar_one():
    meter = Meter(numerator=4, denominator=4, beats_per_bar=4, subdivision="simple", first_downbeat_s=2.03,
                  confidence=0.8)
    notes = [_note(60, i * 0.5 + 0.03, i * 0.5 + 0.45) for i in range(12)]  # every beat, 30 ms late
    grid = make_grid(notes, 120, meter)
    assert grid.pickup == 0 and grid.origin_s == pytest.approx(0.03, abs=0.01)


# ---- MIDI ----------------------------------------------------------------------------------


def test_midi_carries_the_time_signature_and_a_quarter_note_tempo():
    data = notes_to_midi([_note(60, 0.0, 0.5)], bpm=80, time_signature=(6, 8))
    assert midi_time_signature(data) == (6, 8)
    tempo = next(m for m in mido.MidiFile(file=io.BytesIO(data)).tracks[0] if m.type == "set_tempo")
    assert mido.tempo2bpm(tempo.tempo) == pytest.approx(120)  # 80 dotted quarters = 120 quarters


def test_render_endpoint_uses_the_meter(client):
    meter = {"numerator": 3, "denominator": 4, "beats_per_bar": 3, "subdivision": "simple", "first_downbeat_s": 0.0,
             "confidence": 0.8, "evidence": []}
    notes = [_note(60 + i, i * 0.5, i * 0.5 + 0.45).model_dump() for i in range(6)]
    r = client.post("/api/music/render", json={"notes": notes, "format": "musicxml", "bpm": 120, "meter": meter})
    assert r.status_code == 200
    assert "<beats>3</beats>" in r.text
    r = client.post("/api/music/render", json={"notes": notes, "format": "midi", "bpm": 120, "meter": meter})
    assert midi_time_signature(r.content) == (3, 4)


def test_music_more_than_a_pickup_before_the_downbeat_moves_bar_one_back():
    # 6/8 at 80: the tracker's first downbeat is bar 2 (1.5 s), the tune starts at 0.3 s (a late onset).
    meter = Meter(numerator=6, denominator=8, beats_per_bar=2, subdivision="compound", first_downbeat_s=1.53,
                  confidence=0.8)
    notes = [_note(72, 0.3, 0.5), _note(71, 0.5, 0.75), _note(69, 0.75, 1.45), _note(71, 1.5, 2.2)]
    grid = make_grid(notes, 80, meter)
    assert grid.pickup == 0 and grid.origin_s == pytest.approx(0.0, abs=0.05)
