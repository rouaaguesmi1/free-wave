"""The trained instrument-family model: features, the shipped model file, and its API."""

from __future__ import annotations

import numpy as np
import pytest

from app.engines.instruments import learned
from app.schemas.usr import NoteEvent
from tests.conftest import SR, melody, tone, wav_bytes


def _at16k(y: np.ndarray, sr: int = SR) -> np.ndarray:
    import librosa

    return librosa.resample(y, orig_sr=sr, target_sr=learned.FEATURE_SR)


def _note(start: float, end: float, midi: int) -> NoteEvent:
    hz = 440 * 2 ** ((midi - 69) / 12)
    return NoteEvent(start_s=start, end_s=end, midi=midi, name="X", frequency_hz=hz, velocity=80, confidence=0.9)


def test_features_have_the_documented_length_and_ignore_level():
    y = _at16k(tone(220, 1.0, harmonics=6))
    x = learned.note_features(y, 220)
    assert x is not None and x.shape == (len(learned.feature_names()),)
    quiet = learned.note_features(y * 0.02, 220)
    assert np.allclose(x, quiet, atol=1e-3), "a quieter recording of the same note must look the same"


def test_features_refuse_silence_short_crops_and_unknown_pitch():
    y = _at16k(tone(220, 1.0))
    assert learned.note_features(np.zeros(16000, dtype=np.float32), 220) is None
    assert learned.note_features(y[: int(0.1 * learned.FEATURE_SR)], 220) is None
    assert learned.note_features(y, 0) is None


def test_harmonic_features_follow_the_spectrum():
    pure = learned.note_features(_at16k(tone(220, 1.0, harmonics=1)), 220)
    rich = learned.note_features(_at16k(tone(220, 1.0, harmonics=8)), 220)
    names = learned.feature_names()
    h2 = names.index("harmonic_2")
    assert rich[h2] > pure[h2] + 0.5, "a tone with harmonics must show them; a sine must not"


def test_shipped_model_matches_the_features():
    model = learned.load_model()
    assert model is not None, "app/engines/instruments/nsynth_family_model.npz is missing or stale"
    assert model.w1.shape[0] == len(learned.feature_names())
    assert set(model.families) <= set(learned.LABELS)
    assert {"bass", "guitar", "keyboard", "string"} <= set(model.families)
    for key in ("name", "dataset", "notes", "instruments", "unseen_accuracy"):
        assert key in model.info
    p = model.probabilities(np.zeros((3, model.w1.shape[0]), dtype=np.float32))
    assert np.allclose(p.sum(axis=1), 1)


def test_recognise_declines_drums_and_recordings_without_notes():
    samples = melody([60, 64, 67])
    drums = learned.recognise(samples, SR, [_note(0.0, 0.4, 60)], percussive=0.9)
    assert drums is not None and drums.families == [] and "drums" in drums.note
    empty = learned.recognise(samples, SR, [], percussive=0.1)
    assert empty is not None and empty.families == [] and empty.notes_used == 0


def test_recognise_averages_over_notes():
    midis = [60, 62, 64, 65, 67]
    samples = melody(midis, note_s=0.5)
    notes = [_note(i * 0.55, i * 0.55 + 0.5, m) for i, m in enumerate(midis)]
    out = learned.recognise(samples, SR, notes, percussive=0.05)
    assert out is not None and out.notes_used == len(midis)
    probs = [f.probability for f in out.families]
    assert probs == sorted(probs, reverse=True) and sum(probs) <= 1.0001
    assert 0 < out.agreement <= 1
    assert all(f.family in learned.LABELS.values() for f in out.families)


def test_low_notes_read_as_bass():
    midis = [33, 36, 38, 40]  # A1 to E2, a bass line
    samples = melody(midis, note_s=0.6, harmonics=6)
    notes = [_note(i * 0.65, i * 0.65 + 0.6, m) for i, m in enumerate(midis)]
    out = learned.recognise(samples, SR, notes, percussive=0.05)
    assert out.families[0].family == "Bass"


@pytest.fixture(scope="module")
def scale_id(client):
    res = client.post("/api/audio/upload", files={"file": ("learned.wav", wav_bytes(melody([60, 64, 67, 72])), "audio/wav")})
    assert res.status_code == 201, res.text
    return res.json()["metadata"]["audio_id"]


def test_api_runs_the_model_with_the_timbre_stage(client, scale_id):
    assert client.get("/api/instruments/engines").json()["learned"] is True
    usr = client.post("/api/instruments/analyze", json={"audio_id": scale_id}).json()
    learned_out = usr["instruments_learned"]
    assert learned_out["model"] == "nsynth-mlp-1" and learned_out["notes_used"] == 4
    assert learned_out["families"] and "NSynth" in learned_out["note"]
    assert usr["instruments"], "the rule-based estimates stay beside the learned one"


def test_recognise_endpoint_fills_in_older_recordings(client, scale_id):
    from app.core import storage

    usr = storage.load_usr(scale_id)
    usr.instruments_learned = None  # as a recording analysed before the model existed
    notes_before = [n.model_dump() for n in usr.musical_features.notes]
    storage.save_usr(usr)
    res = client.post("/api/instruments/recognise", json={"audio_id": scale_id})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["instruments_learned"]["families"]
    assert body["musical_features"]["notes"] == notes_before, "the transcription must not be redone"
