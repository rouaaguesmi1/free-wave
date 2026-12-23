import xml.etree.ElementTree as ET

import librosa
import numpy as np
import pytest

from app.engines.pitch.pyin import estimate_f0, harmonic_series, raw_f0
from app.engines.transcription import polyphony, segment, theory
from app.engines.transcription.midi import midi_to_notes, notes_to_midi
from app.engines.transcription.musicxml import key_fifths, notes_to_musicxml
from app.schemas.usr import NoteEvent
from tests.conftest import SR, melody, tone

C_MAJOR_SCALE = [60, 62, 64, 65, 67, 69, 71, 72]


def _note(midi, start, end, vel=90):
    from app.engines.pitch.notes import midi_to_frequency, midi_to_name

    return NoteEvent(start_s=start, end_s=end, midi=midi, name=midi_to_name(midi),
                     frequency_hz=midi_to_frequency(midi), velocity=vel, confidence=1.0)


def test_pyin_tracks_a4():
    track, _ = estimate_f0(tone(440.0, 1.5, harmonics=3), SR)
    assert track.median_hz == pytest.approx(440.0, rel=0.01)
    assert track.voiced_fraction > 0.8


def test_harmonic_series_of_sawtooth_like_tone():
    hs = harmonic_series(tone(220.0, 2.0, harmonics=5), SR, 220.0, count=5)
    assert [h.number for h in hs] == [1, 2, 3, 4, 5]
    for h in hs:  # amplitude 1/k → −20·log10(k) dB
        assert h.relative_db == pytest.approx(-20 * np.log10(h.number), abs=1.0)
        assert h.frequency_hz == pytest.approx(220.0 * h.number, rel=0.005)


def test_scale_transcription():
    x = melody(C_MAJOR_SCALE)
    raw = raw_f0(x, SR)
    notes = segment.segment_notes(raw, x, SR)
    assert [n.midi for n in notes] == C_MAJOR_SCALE
    for i, n in enumerate(notes):  # each note is 0.4 s long, every 0.45 s
        assert n.start_s == pytest.approx(i * 0.45, abs=0.06)
        assert n.end_s - n.start_s == pytest.approx(0.4, abs=0.08)


def test_repeated_notes_split_by_onsets():
    import librosa

    x = melody([67, 67, 67], note_s=0.3, gap_s=0.02)
    onsets = librosa.onset.onset_detect(y=x, sr=SR, hop_length=512)
    notes = segment.segment_notes(raw_f0(x, SR), x, SR, onset_frames=onsets)
    assert [n.midi for n in notes] == [67, 67, 67]


def test_silence_has_no_notes():
    x = np.zeros(SR, dtype=np.float32)
    assert segment.segment_notes(raw_f0(x, SR), x, SR) == []


def test_key_estimation_c_major():
    # I–IV–V–I in C, arpeggiated with harmonics
    x = melody([60, 64, 67, 72, 65, 69, 72, 77, 67, 71, 74, 79, 60, 64, 67, 72], note_s=0.3, gap_s=0.0)
    key = theory.estimate_key(theory.chroma(x, SR))
    assert key is not None
    assert key.label in {"C major", "A minor"}  # relative keys share a pitch set
    assert key.label == "C major"


def test_key_none_for_noise():
    x = np.zeros(SR * 2, dtype=np.float32)
    assert theory.estimate_key(theory.chroma(x, SR)) is None


def test_chord_recognition_triads():
    c = tone(261.63, 2.0) + tone(329.63, 2.0) + tone(392.0, 2.0)
    am = tone(220.0, 2.0) + tone(261.63, 2.0) + tone(329.63, 2.0)
    x = np.concatenate([c, am]) / 3
    chords = theory.estimate_chords(theory.chroma(x, SR), SR, [], 4.0)
    labels = [ch.label for ch in chords if ch.end_s - ch.start_s >= 0.9]
    assert labels == ["C", "Am"]


def test_tempo_of_click_track():
    bpm = 120
    x = np.zeros(SR * 8, dtype=np.float32)
    for k in range(int(8 * bpm / 60)):
        i = int(k * 60 / bpm * SR)
        x[i : i + 400] += tone(1000.0, 400 / SR, amp=0.9)[:400]
    tempo, beats = theory.estimate_tempo(x, SR)
    assert tempo is not None
    # Refined through the beat times: the raw autocorrelation lag would say 123.05.
    assert tempo.bpm == pytest.approx(120, abs=1.0)
    assert len(beats) >= 12


def test_chords_under_a_louder_melody():
    """Quiet triads with a melody twice as loud on top: harmony is read from the accompaniment."""
    triads = [[48, 52, 55], [45, 48, 52], [41, 45, 48], [43, 47, 50]]  # C Am F G, 2 s each
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)  # noqa: E731
    pads = np.concatenate([sum(tone(hz(m), 2.0, amp=0.25, harmonics=4) for m in ch) for ch in triads])
    tune = melody([72, 74, 76, 72, 69, 72, 76, 74, 72, 69, 65, 69, 71, 74, 79, 77], note_s=0.45, gap_s=0.05)
    n = min(pads.size, tune.size)
    x = (pads[:n] + 2 * tune[:n]).astype(np.float32)
    raw = raw_f0(x, SR)
    acc = theory.remove_melody(x, SR, raw.f0, raw.frame_rate)
    rms = lambda y: librosa.feature.rms(y=y, frame_length=2048, hop_length=theory.HOP)[0]  # noqa: E731
    chords = theory.estimate_chords(theory.chroma(x, SR), SR, [], n / SR, rms=rms(x),
                                    accompaniment=(theory.chroma(acc, SR), rms(acc)))
    labels = [ch.label for ch in chords if ch.end_s - ch.start_s >= 0.9]
    assert labels == ["C", "Am", "F", "G"]


def test_solo_line_leaves_no_chord():
    x = melody(C_MAJOR_SCALE)
    raw = raw_f0(x, SR)
    acc = theory.remove_melody(x, SR, raw.f0, raw.frame_rate)
    rms = lambda y: librosa.feature.rms(y=y, frame_length=2048, hop_length=theory.HOP)[0]  # noqa: E731
    chords = theory.estimate_chords(theory.chroma(x, SR), SR, [], x.size / SR, rms=rms(x),
                                    accompaniment=(theory.chroma(acc, SR), rms(acc)))
    assert {ch.label for ch in chords} == {"N"}


def _melody_and_accompaniment(x):
    raw = raw_f0(x, SR)
    onsets = librosa.onset.onset_detect(y=x, sr=SR, hop_length=theory.HOP)
    tune = segment.segment_notes(raw, x, SR, onset_frames=onsets)
    acc = theory.remove_melody(x, SR, raw.f0, raw.frame_rate)
    return tune, polyphony.accompaniment_notes(acc, x, SR, tune, onset_frames=onsets)


def test_accompaniment_notes_under_a_louder_melody():
    """Strings triads under a louder flute melody: both voices come back as notes."""
    from app.engines.wave import synth

    def ev(m, start, dur, vel):
        return NoteEvent(start_s=start, end_s=start + dur, midi=m, name="", frequency_hz=440 * 2 ** ((m - 69) / 12),
                         velocity=vel, confidence=1)

    triads = [[48, 52, 55], [45, 48, 52], [41, 45, 48], [43, 47, 50]]  # C Am F G, 2 s each
    tune = [72, 74, 76, 72, 69, 72, 76, 74, 72, 69, 65, 69, 71, 74, 79, 77]
    pads = synth.render_notes([ev(m, 2 * i, 1.96, 60) for i, ch in enumerate(triads) for m in ch], sr=SR,
                              instrument="strings")
    lead = synth.render_notes([ev(m, 0.5 * i, 0.45, 100) for i, m in enumerate(tune)], sr=SR, instrument="flute")
    n = min(pads.size, lead.size)
    mel, acc = _melody_and_accompaniment((0.5 * pads[:n] + lead[:n]).astype(np.float32))

    assert [nt.midi for nt in mel] == tune
    assert all(nt.voice == "accompaniment" for nt in acc) and all(nt.voice == "melody" for nt in mel)
    for i, chord in enumerate(triads):  # what sounds through the middle of each 2-second chord
        heard = {nt.midi for nt in acc if nt.start_s <= 2 * i + 1.0 < nt.end_s}
        assert heard == set(chord), (i, sorted(heard))


def test_solo_line_has_no_accompaniment_notes():
    mel, acc = _melody_and_accompaniment(melody(C_MAJOR_SCALE))
    assert [nt.midi for nt in mel] == C_MAJOR_SCALE
    assert acc == []


def test_musicxml_writes_accompaniment_as_chords_on_a_second_staff():
    lead = [_note(m, i * 0.5, i * 0.5 + 0.5) for i, m in enumerate([72, 74, 76, 77])]
    pad = [_note(m, 0.0, 2.0).model_copy(update={"voice": "accompaniment"}) for m in (48, 52, 55)]
    root = ET.fromstring(notes_to_musicxml(lead + pad, bpm=120).split("\n", 2)[2])
    m1 = root.find("part/measure")
    assert m1.find("attributes/staves").text == "2"
    assert [c.find("sign").text for c in m1.findall("attributes/clef")] == ["G", "F"]
    upper = [n for n in m1.findall("note") if n.find("staff").text == "1"]
    lower = [n for n in m1.findall("note") if n.find("staff").text == "2"]
    assert [n.find("type").text for n in upper] == ["quarter"] * 4
    # One whole-bar chord: three pitches, the second and third marked <chord/>.
    assert [n.find("pitch/step").text for n in lower] == ["C", "E", "G"]
    assert [n.find("chord") is not None for n in lower] == [False, True, True]
    assert {n.find("type").text for n in lower} == {"whole"}
    assert m1.find("backup/duration").text == "48"  # 12 divisions per quarter


def test_musicxml_ties_a_held_note_under_a_changing_chord():
    acc = [_note(48, 0.0, 2.0), _note(55, 0.0, 1.0), _note(57, 1.0, 2.0)]  # C held, G → A above it
    acc = [n.model_copy(update={"voice": "accompaniment"}) for n in acc]
    root = ET.fromstring(notes_to_musicxml(acc, bpm=120).split("\n", 2)[2])
    lower = [n for n in root.find("part/measure").findall("note") if n.find("staff").text == "2"]
    held = [n for n in lower if n.find("pitch/step").text == "C"]
    assert [t.get("type") for t in held[0].findall("tie")] == ["start"]
    assert [t.get("type") for t in held[1].findall("tie")] == ["stop"]


def test_musicxml_ends_ringing_chords_on_the_next_chord_change():
    from app.engines.transcription.musicxml import Grid, TimeSignature, chord_slices

    grid = Grid(TimeSignature(4, 4), div_per_s=24.0, origin_s=0.0)  # 120 BPM, 12 divisions per beat
    # C major rings 0.2 s (a 16th and a half) into the G chord at bar 2; G rings past the last bar.
    acc = [_note(m, 0.0, 2.2) for m in (48, 52, 55)] + [_note(m, 2.0, 4.2) for m in (43, 47, 50)]
    slices = chord_slices(acc, grid)
    assert [(s.start, s.length, s.pitches) for s in slices if s.pitches] == [(0, 48, [48, 52, 55]), (48, 48, [43, 47, 50])]
    # A short note keeps its length: an 8th struck on a change is not a release tail.
    short = chord_slices([_note(60, 0.0, 0.25), _note(64, 0.0, 2.0)], grid)
    assert short[0].length == 6 and short[0].pitches == [60, 64]


def test_polyphonic_midi_is_split_into_melody_and_accompaniment():
    from app.engines.transcription.musicxml import split_voices

    notes = [_note(72, 0, 1), _note(74, 1, 2), _note(48, 0, 2), _note(55, 0, 2)]  # all "melody" from MIDI
    melody, acc = split_voices(notes)
    assert [n.midi for n in melody] == [72, 74] and sorted(n.midi for n in acc) == [48, 55]


def test_midi_round_trip():
    notes = [_note(60, 0.0, 0.5), _note(64, 0.5, 1.0, 100), _note(67, 1.0, 2.0, 60)]
    back, bpm = midi_to_notes(notes_to_midi(notes, bpm=120))
    assert bpm == pytest.approx(120)
    assert [(n.midi, n.velocity) for n in back] == [(60, 90), (64, 100), (67, 60)]
    for a, b in zip(notes, back):
        assert b.start_s == pytest.approx(a.start_s, abs=0.002)
        assert b.end_s == pytest.approx(a.end_s, abs=0.002)


def test_midi_tempo_scaling():
    notes = [_note(60, 0.0, 1.0)]
    back, bpm = midi_to_notes(notes_to_midi(notes, bpm=90))
    assert bpm == pytest.approx(90, abs=0.01)
    assert back[0].end_s == pytest.approx(1.0, abs=0.002)


def _measures(xml: str):
    root = ET.fromstring(xml.split("\n", 2)[2])  # skip XML declaration + DOCTYPE
    return root.findall("./part/measure")


def test_musicxml_measures_are_full():
    notes = [_note(60 + i, i * 0.5, i * 0.5 + 0.5) for i in range(10)]  # 10 quarter notes @120
    measures = _measures(notes_to_musicxml(notes, bpm=120))
    assert len(measures) == 3  # 10 beats → 3 bars of 4/4
    for m in measures:
        assert sum(int(d.text) for d in m.iter("duration")) == 48


def test_musicxml_absorbs_onset_lag_and_articulation_gaps():
    """Quarter notes detected 45 ms late with 50 ms gaps still notate as plain quarters."""
    from app.engines.transcription.musicxml import make_grid, quantise

    notes = [_note(60 + i % 5, i * 0.5 + (0.045 if i else 0.0), i * 0.5 + 0.465) for i in range(8)]
    timeline = quantise(notes, make_grid(notes, 120.0))
    assert [e.midi is None for e in timeline] == [False] * 8
    assert [e.length for e in timeline] == [12] * 8
    assert [e.start for e in timeline] == [12 * i for i in range(8)]


def test_musicxml_ties_across_barline():
    notes = [_note(60, 1.5, 2.5)]  # starts on beat 4, lasts two beats @120 bpm → crosses the barline
    xml = notes_to_musicxml(notes, bpm=120)
    assert xml.count('<tie type="start"/>') == 1
    assert xml.count('<tie type="stop"/>') == 1


def test_musicxml_key_and_spelling():
    xml = notes_to_musicxml([_note(70, 0, 0.5)], bpm=120, key_tonic="F", key_mode="major")
    assert "<fifths>-1</fifths>" in xml
    assert "<step>B</step><alter>-1</alter>" in xml


@pytest.mark.parametrize("tonic,mode,fifths", [("C", "major", 0), ("G", "major", 1), ("F", "major", -1),
                                               ("A", "minor", 0), ("E", "minor", 1), ("D", "minor", -1),
                                               ("Bb", "major", -2), ("F#", "major", 6), ("Eb", "minor", -6)])
def test_key_fifths(tonic, mode, fifths):
    assert key_fifths(tonic, mode) == fifths


def test_single_tone_has_no_key_or_chord():
    x = tone(440.0, 3.0)
    c = theory.chroma(x, SR)
    assert theory.estimate_key(c) is None
    assert all(ch.label == "N" for ch in theory.estimate_chords(c, SR, [], 3.0))
