"""End-to-end API flow on a synthetic recording with known content."""

import io
import re
import zipfile

import pytest

from tests.conftest import melody, wav_bytes

SCALE = [60, 62, 64, 65, 67, 69, 71, 72]


@pytest.fixture(scope="module")
def audio_id(client):
    res = client.post("/api/audio/upload", files={"file": ("scale.wav", wav_bytes(melody(SCALE)), "audio/wav")})
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["metadata"]["channels"] == 1
    assert body["stages_completed"] == []
    return body["metadata"]["audio_id"]


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_listing_contains_upload(client, audio_id):
    ids = [a["audio_id"] for a in client.get("/api/audio").json()]
    assert audio_id in ids


def test_phase1_visual_data_before_analysis(client, audio_id):
    wf = client.get(f"/api/audio/{audio_id}/waveform", params={"points": 500}).json()
    assert wf["points"] == 500
    sp = client.get(f"/api/audio/{audio_id}/spectrum").json()
    assert sp["peaks"]
    sg = client.get(f"/api/audio/{audio_id}/spectrogram", params={"max_frames": 200, "bins": 128}).json()
    assert sg["n_freq"] == 128 and sg["n_time"] <= 200
    original = client.get(f"/api/audio/{audio_id}/file")
    assert original.status_code == 200 and original.content[:4] == b"RIFF"


def test_full_analysis(client, audio_id):
    res = client.post("/api/audio/analyze", json={"audio_id": audio_id})
    assert res.status_code == 200, res.text
    usr = res.json()
    assert set(usr["stages_completed"]) == {"signal", "frequency", "musical", "timbre", "emotion", "visual"}
    assert [n["midi"] for n in usr["musical_features"]["notes"]] == SCALE
    assert usr["musical_features"]["key"]["label"] in {"C major", "A minor"}
    em = usr["emotional_features"]
    assert -1 <= em["valence"] <= 1 and em["disclaimer"]
    assert usr["visual_parameters"]["palette"][0].startswith("#")
    assert usr["instruments"], "expected at least one family estimate"
    assert all(i["confidence"] <= 0.75 for i in usr["instruments"])


def test_exports(client, audio_id):
    mid = client.post("/api/music/transcribe", json={"audio_id": audio_id, "format": "midi"})
    assert mid.status_code == 200 and mid.content[:4] == b"MThd"
    xml = client.get(f"/api/music/{audio_id}/export/musicxml")
    assert xml.status_code == 200 and b"<score-partwise" in xml.content
    wav = client.post("/api/music/transcribe", json={"audio_id": audio_id, "format": "wav"})
    assert wav.content[:4] == b"RIFF"


def test_saved_corrections_survive_and_reset(client, audio_id):
    mf = client.post("/api/music/detect-notes", json={"audio_id": audio_id}).json()
    original = mf["notes"]
    assert mf["edited_notes"] is None
    edited = [{**n, "midi": n["midi"] + 12, "name": "X"} for n in original[1:]]  # drop one, raise an octave

    saved = client.put(f"/api/music/{audio_id}/notes", json={"notes": edited}).json()
    assert [n["midi"] for n in saved["edited_notes"]] == [n["midi"] for n in edited]
    assert saved["notes"] == original  # the transcription itself is untouched

    # Corrections persist with the recording and drive the exports.
    usr = client.get(f"/api/audio/{audio_id}").json()
    assert len(usr["musical_features"]["edited_notes"]) == len(original) - 1
    xml = client.get(f"/api/music/{audio_id}/export/musicxml").content.decode()
    octaves = {int(o) for o in re.findall(r"<octave>(\d+)</octave>", xml)}
    assert octaves == {n["midi"] // 12 - 1 for n in edited}  # the raised notes, not the transcription

    reset = client.delete(f"/api/music/{audio_id}/notes").json()
    assert reset["edited_notes"] is None and reset["notes"] == original


def test_saving_corrections_validates_notes(client, audio_id):
    bad = client.put(f"/api/music/{audio_id}/notes", json={"notes": [{"start_s": 0, "end_s": 1, "midi": 200}]})
    assert bad.status_code == 422
    assert client.put("/api/music/" + "0" * 32 + "/notes", json={"notes": []}).status_code == 404


def test_separation_and_stems(client, audio_id):
    usr = client.post("/api/instruments/separate", json={"audio_id": audio_id}).json()
    names = [s["name"] for s in usr["separation"]["stems"]]
    assert names == ["harmonic", "percussive", "bass", "melodic"]
    stem = client.get(f"/api/instruments/{audio_id}/stems/harmonic")
    assert stem.status_code == 200 and stem.content[:4] == b"RIFF"
    # A pure tonal melody is mostly harmonic.
    levels = {s["name"]: s["rms_db"] for s in usr["separation"]["stems"]}
    assert levels["harmonic"] > levels["percussive"]


def test_project_bundle(client, audio_id):
    res = client.get(f"/api/projects/{audio_id}/export")
    zf = zipfile.ZipFile(io.BytesIO(res.content))
    names = zf.namelist()
    assert "usr.json" in names and any(n.endswith(".mid") for n in names)
    assert any(n.startswith("stems/") for n in names)


def test_convert(client):
    res = client.post("/api/music/convert", json={"from": "note", "values": ["A4", "C4", "nope"]}).json()
    assert res[0]["frequency_hz"] == pytest.approx(440.0)
    assert res[1]["midi"] == 60
    assert res[2]["error"]


def test_wave_generate_json_and_wav(client):
    body = {"oscillators": [{"frequency": 440, "amplitude": 0.5}, {"frequency": 444, "amplitude": 0.5}],
            "duration_s": 0.5, "format": "json", "points": 100}
    res = client.post("/api/wave/generate", json=body).json()
    assert res["beats"][0]["beat_hz"] == pytest.approx(4.0)
    assert res["physics"][0]["note"] == "A4"
    wav = client.post("/api/wave/generate", json={**body, "format": "wav"})
    assert wav.content[:4] == b"RIFF"


def test_wave_rejects_above_nyquist(client):
    res = client.post("/api/wave/generate", json={"oscillators": [{"frequency": 15000}], "sample_rate": 22050})
    assert res.status_code == 422


def test_text_to_music_to_audio_loop(client):
    tr = client.post("/api/translate/text", json={"text": "cage", "scheme": "letters", "bpm": 90}).json()
    assert [n["name"] for n in tr["notes"]] == ["E4", "C4", "B4", "G4"]
    usr = client.post("/api/translate/to-audio",
                      json={"notes": tr["notes"], "instrument": "organ", "origin": "text", "analyze": True})
    assert usr.status_code == 201, usr.text
    detected = [n["name"] for n in usr.json()["musical_features"]["notes"]]
    assert detected == ["E4", "C4", "B4", "G4"]  # text → notes → audio → notes is lossless here
    client.delete(f"/api/audio/{usr.json()['metadata']['audio_id']}")


def test_render_edited_notes(client):
    notes = [{"start_s": 0, "end_s": 0.5, "midi": 64, "name": "E4", "frequency_hz": 329.63, "velocity": 80,
              "confidence": 1}]
    res = client.post("/api/music/render", json={"notes": notes, "format": "musicxml", "key_tonic": "G",
                                                  "key_mode": "major"})
    assert b"<fifths>1</fifths>" in res.content


def test_errors(client):
    bad_ext = client.post("/api/audio/upload", files={"file": ("x.exe", b"MZ", "application/octet-stream")})
    assert bad_ext.status_code == 415 and bad_ext.json()["error"]["code"] == "unsupported_media"
    garbage = client.post("/api/audio/upload", files={"file": ("x.wav", b"not audio at all", "audio/wav")})
    assert garbage.status_code == 415
    assert client.get("/api/audio/" + "0" * 32).status_code == 404
    assert client.get("/api/audio/..%2F..%2Fetc").status_code == 404
    assert client.get("/api/instruments/" + "0" * 32 + "/stems/../../x").status_code == 404
    unknown_stage = client.post("/api/audio/analyze", json={"audio_id": "0" * 32, "stages": ["nope"]})
    assert unknown_stage.status_code == 404


def test_delete(client):
    res = client.post("/api/audio/upload", files={"file": ("tmp.wav", wav_bytes(melody([60])), "audio/wav")})
    aid = res.json()["metadata"]["audio_id"]
    assert client.delete(f"/api/audio/{aid}").status_code == 204
    assert client.get(f"/api/audio/{aid}").status_code == 404
