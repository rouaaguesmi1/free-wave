"""Voice analysis on synthetic voices with known formants, glides and syllable rates; speech-to-text
through a fake Whisper model (no download), its exports, and the engine's error paths."""

from __future__ import annotations

import time
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.signal import lfilter

from app.engines.pitch.pyin import raw_f0
from app.engines.voice.analysis import analyse
from tests.conftest import SR, wav_bytes

A_VOWEL = ((730, 90), (1090, 110), (2440, 160))  # /ɑ/, Peterson & Barney averages
I_VOWEL = ((300, 70), (2300, 120), (3000, 180))  # /i/


def voice(f0: np.ndarray, formants=A_VOWEL, envelope: np.ndarray | None = None) -> np.ndarray:
    """Source-filter vowel: a glottal pulse train following ``f0`` (Hz per sample), a spectral tilt,
    and one two-pole resonator per formant."""
    phase = np.cumsum(f0) / SR
    pulses = np.zeros(f0.size)
    pulses[np.flatnonzero(np.diff(np.floor(phase)) > 0) + 1] = 1.0
    y = lfilter([1.0], [1.0, -0.9], pulses)  # source tilt
    for freq, bw in formants:
        r = np.exp(-np.pi * bw / SR)
        y = lfilter([1 - r], [1, -2 * r * np.cos(2 * np.pi * freq / SR), r * r], y)
    if envelope is not None:
        y = y * envelope
    fade = int(0.01 * SR)
    y[:fade] *= np.linspace(0, 1, fade)
    y[-fade:] *= np.linspace(1, 0, fade)
    return (0.5 * y / np.max(np.abs(y))).astype(np.float32)


def steady(hz: float, seconds: float) -> np.ndarray:
    return np.full(int(seconds * SR), hz)


def glide(a: float, b: float, seconds: float) -> np.ndarray:
    return np.linspace(a, b, int(seconds * SR))


def silence(seconds: float) -> np.ndarray:
    return np.zeros(int(seconds * SR), dtype=np.float32)


def run(x: np.ndarray):
    return analyse(x, SR, raw_f0(x, SR))


@pytest.mark.parametrize("formants,tol", [(A_VOWEL, 0.08), (I_VOWEL, 0.15)])
def test_formants_of_a_synthetic_vowel(formants, tol):
    x = np.concatenate([silence(0.3), voice(steady(120, 1.5), formants), silence(0.3)])
    v = run(x)
    assert v.formants is not None and v.formants.frames > 30
    assert v.formants.f1_hz == pytest.approx(formants[0][0], rel=tol)
    assert v.formants.f2_hz == pytest.approx(formants[1][0], rel=tol)
    assert v.vowel_points and all(p.f2_hz > p.f1_hz for p in v.vowel_points)


def test_steady_voice_pitch_statistics():
    v = run(np.concatenate([silence(0.3), voice(steady(150, 2.0)), silence(0.3)]))
    assert v.pitch is not None
    assert v.pitch.median_hz == pytest.approx(150, rel=0.02)
    assert v.pitch.variability_semitones < 0.3 and v.pitch.voiced_fraction > 0.9


def test_rising_and_falling_phrase_endings_and_the_pause_between():
    question = voice(np.concatenate([steady(140, 0.9), glide(140, 200, 0.3)]))
    statement = voice(np.concatenate([steady(160, 0.9), glide(160, 110, 0.3)]))
    v = run(np.concatenate([silence(0.3), question, silence(0.6), statement, silence(0.3)]))
    assert [p.contour for p in v.phrases] == ["rising", "falling"]
    assert v.rate.pause_count == 1
    assert v.pauses[0].end_s - v.pauses[0].start_s == pytest.approx(0.6, abs=0.08)
    assert v.phrases[0].start_s == pytest.approx(0.3, abs=0.06)


def test_level_phrase_is_neither_rising_nor_falling():
    v = run(np.concatenate([silence(0.3), voice(steady(130, 1.5)), silence(0.3)]))
    assert [p.contour for p in v.phrases] == ["level"]


def test_speaking_rate_counts_syllable_nuclei():
    t = np.arange(int(3.0 * SR)) / SR
    envelope = 0.15 + 0.85 * np.sin(np.pi * 4 * t) ** 2  # four syllables a second
    v = run(np.concatenate([silence(0.3), voice(steady(130, 3.0), envelope=envelope), silence(0.3)]))
    assert v.rate.syllables == pytest.approx(12, abs=1)
    assert v.rate.articulation_rate == pytest.approx(4.0, rel=0.12)


def test_silence_has_no_voice():
    v = run(silence(2.0))
    assert v.pitch is None and v.formants is None and v.phrases == [] and v.rate.syllables == 0


def test_no_labels_about_the_speaker():
    fields = " ".join(analyse.__annotations__) + " ".join(
        type(run(silence(0.5))).model_fields)  # VoiceFeatures
    for word in ("gender", "sex", "age", "male", "female", "speaker"):
        assert word not in fields


# --------------------------------------------------------------------------- API


def _upload(client, signal, name="voice.wav") -> str:
    r = client.post("/api/audio/upload", files={"file": (name, wav_bytes(signal), "audio/wav")})
    assert r.status_code == 201, r.text
    return r.json()["metadata"]["audio_id"]


def _wait(client, audio_id, kind, timeout=120):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{audio_id}/{kind}").json()
        if job["state"] in ("done", "error"):
            return job
        time.sleep(0.1)
    raise AssertionError("job did not finish")


def test_voice_stage_runs_on_demand_only(client):
    x = np.concatenate([silence(0.3), voice(steady(140, 1.2)), silence(0.3)])
    audio_id = _upload(client, x)
    client.post("/api/jobs", json={"audio_id": audio_id, "kind": "analysis"})
    assert _wait(client, audio_id, "analysis")["state"] == "done"
    usr = client.get(f"/api/audio/{audio_id}").json()
    assert usr["voice"] is None and "voice" not in usr["stages_completed"]  # not part of "Analyse everything"
    client.post("/api/jobs", json={"audio_id": audio_id, "kind": "analysis", "stages": ["voice"]})
    assert _wait(client, audio_id, "analysis")["state"] == "done"
    usr = client.get(f"/api/audio/{audio_id}").json()
    assert usr["voice"]["pitch"]["median_hz"] == pytest.approx(140, rel=0.03)
    from app.schemas.usr import USR_VERSION

    assert usr["usr_version"] == USR_VERSION


class FakeWhisper:
    """Stands in for faster_whisper.WhisperModel: two segments with word timings."""

    calls: list[dict] = []

    def transcribe(self, audio, **kw):
        FakeWhisper.calls.append({"rate_ok": audio.dtype == np.float32, "n": audio.size, **kw})

        def word(w, a, b, p):
            return SimpleNamespace(word=f" {w}", start=a, end=b, probability=p)

        segs = [
            SimpleNamespace(start=0.0, end=1.0, text=" Hello there.", avg_logprob=-0.1,
                            words=[word("Hello", 0.0, 0.4, 0.98), word("there.", 0.5, 1.0, 0.6)]),
            SimpleNamespace(start=1.2, end=2.4, text=" How are you?", avg_logprob=-0.4,
                            words=[word("How", 1.2, 1.5, 0.9), word("are", 1.5, 1.8, 0.9), word("you?", 1.8, 2.4, 0.95)]),
        ]
        return iter(segs), SimpleNamespace(language=kw.get("language") or "en", language_probability=0.97)


@pytest.fixture
def fake_whisper(monkeypatch):
    from app.engines.speech import whisper

    FakeWhisper.calls = []
    monkeypatch.setattr(whisper, "available", lambda: True)
    monkeypatch.setattr(whisper, "languages", lambda: ("en", "fr", "ar"))
    monkeypatch.setitem(whisper._models, "base", FakeWhisper())
    monkeypatch.setitem(whisper._models, "small", FakeWhisper())
    return whisper


def test_speech_job_stores_a_transcript_with_word_timings(client, fake_whisper):
    audio_id = _upload(client, np.concatenate([voice(steady(140, 1.0)), silence(0.3)]), "Bonjour à tous.wav")
    r = client.post("/api/jobs", json={"audio_id": audio_id, "kind": "speech", "model": "small"})
    assert r.status_code == 202 and r.json()["estimated_s"] > 0
    job = _wait(client, audio_id, "speech")
    assert job["state"] == "done", job
    assert FakeWhisper.calls[0]["rate_ok"] and FakeWhisper.calls[0]["n"] == pytest.approx(1.3 * 16000, rel=0.01)
    assert FakeWhisper.calls[0]["vad_filter"] and FakeWhisper.calls[0]["word_timestamps"]
    sp = client.get(f"/api/audio/{audio_id}").json()["speech"]
    assert sp["text"] == "Hello there. How are you?" and sp["model"] == "small"
    assert sp["language"] == "en" and sp["language_confidence"] == pytest.approx(0.97)
    assert [w["text"] for w in sp["segments"][1]["words"]] == ["How", "are", "you?"]
    assert sp["segments"][0]["confidence"] == pytest.approx(np.exp(-0.1), abs=1e-3)

    srt = client.get(f"/api/speech/{audio_id}/export/srt")
    assert srt.status_code == 200
    assert "1\n00:00:00,000 --> 00:00:01,000\nHello there.\n" in srt.text
    assert "2\n00:00:01,200 --> 00:00:02,400\nHow are you?" in srt.text
    # A non-ASCII file name still gives a valid header.
    assert srt.headers["content-disposition"] == 'attachment; filename="Bonjour___tous-transcript.srt"'
    vtt = client.get(f"/api/speech/{audio_id}/export/vtt").text
    assert vtt.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nHello there.")
    assert client.get(f"/api/speech/{audio_id}/export/txt").text == "Hello there.\nHow are you?\n"
    import io
    import zipfile

    bundle = zipfile.ZipFile(io.BytesIO(client.get(f"/api/projects/{audio_id}/export").content))
    assert "speech/Bonjour___tous-transcript.srt" in bundle.namelist()


def test_chosen_language_is_passed_and_validated(client, fake_whisper):
    audio_id = _upload(client, voice(steady(140, 0.8)))
    client.post("/api/jobs", json={"audio_id": audio_id, "kind": "speech", "language": "fr"})
    _wait(client, audio_id, "speech")
    assert FakeWhisper.calls[-1]["language"] == "fr"
    sp = client.get(f"/api/audio/{audio_id}").json()["speech"]
    assert sp["language"] == "fr" and sp["language_confidence"] is None
    assert client.post("/api/jobs", json={"audio_id": audio_id, "kind": "speech", "language": "xx"}).status_code == 400
    assert client.post("/api/jobs", json={"audio_id": audio_id, "kind": "speech", "model": "huge"}).status_code == 422


def test_speech_without_the_engine_says_how_to_install_it(client, monkeypatch):
    from app.engines.speech import whisper

    monkeypatch.setattr(whisper, "available", lambda: False)
    audio_id = _upload(client, voice(steady(140, 0.5)))
    r = client.post("/api/jobs", json={"audio_id": audio_id, "kind": "speech"})
    assert r.status_code == 501 and "requirements-speech.txt" in r.json()["error"]["message"]
    eng = client.get("/api/speech/engines").json()
    assert eng["available"] is False and [m["name"] for m in eng["models"]] == ["tiny", "base", "small"]
    assert client.get(f"/api/speech/{audio_id}/export/srt").status_code == 409


def test_model_download_checks_free_space(monkeypatch):
    from collections import namedtuple

    from app.core import storage
    from app.core.errors import InsufficientStorageError
    from app.engines.speech import whisper

    monkeypatch.setattr(whisper, "available", lambda: True)
    monkeypatch.setattr(whisper, "downloaded", lambda _name: False)
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda _p: namedtuple("u", "total used free")(1, 1, 2**20))
    monkeypatch.delitem(whisper._models, "tiny", raising=False)
    with pytest.raises(InsufficientStorageError, match="download the Whisper tiny model"):
        whisper._load("tiny")
