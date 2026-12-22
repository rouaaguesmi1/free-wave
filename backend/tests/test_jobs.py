"""Background jobs: start, poll to completion, read the result; failures are reported."""

import time

from tests.conftest import melody, wav_bytes


def _wait(client, audio_id, kind, timeout=120):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{audio_id}/{kind}").json()
        if job["state"] in ("done", "error"):
            return job
        time.sleep(0.2)
    raise AssertionError("job did not finish")


def test_analysis_job_reports_progress_and_completes(client):
    up = client.post("/api/audio/upload", files={"file": ("job.wav", wav_bytes(melody([60, 64, 67, 72])), "audio/wav")})
    audio_id = up.json()["metadata"]["audio_id"]
    started = client.post("/api/jobs", json={"audio_id": audio_id, "kind": "analysis"})
    assert started.status_code == 202
    assert started.json()["state"] in ("queued", "running") and started.json()["estimated_s"] > 0
    # Starting it again while it runs returns the same job instead of a second run.
    again = client.post("/api/jobs", json={"audio_id": audio_id, "kind": "analysis"}).json()
    assert again["started_at"] == started.json()["started_at"] or again["state"] == "done"

    job = _wait(client, audio_id, "analysis")
    assert job["state"] == "done" and job["stages_done"] == job["stages_total"] == 6
    usr = client.get(f"/api/audio/{audio_id}").json()
    assert set(usr["stages_completed"]) == {"signal", "frequency", "musical", "timbre", "emotion", "visual"}

    sep = client.post("/api/jobs", json={"audio_id": audio_id, "kind": "separation"})
    assert sep.status_code == 202
    assert _wait(client, audio_id, "separation")["state"] == "done"
    assert len(client.get(f"/api/audio/{audio_id}").json()["separation"]["stems"]) == 4
    assert client.delete(f"/api/audio/{audio_id}").status_code == 204


def test_job_errors(client):
    assert client.post("/api/jobs", json={"audio_id": "0" * 32}).status_code == 404
    assert client.get("/api/jobs/" + "0" * 32 + "/analysis").status_code == 404
    up = client.post("/api/audio/upload", files={"file": ("bad.wav", wav_bytes(melody([60])), "audio/wav")})
    audio_id = up.json()["metadata"]["audio_id"]
    bad = client.post("/api/jobs", json={"audio_id": audio_id, "stages": ["nope"]})
    assert bad.status_code == 400 or bad.status_code == 422
    client.delete(f"/api/audio/{audio_id}")


def test_full_disk_is_refused_with_a_plain_message(client, monkeypatch):
    """Separation checks free space first; the job reports why instead of failing mid-write."""
    from collections import namedtuple

    from app.core import storage

    up = client.post("/api/audio/upload", files={"file": ("full.wav", wav_bytes(melody([60, 64])), "audio/wav")})
    audio_id = up.json()["metadata"]["audio_id"]
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda _p: usage(1, 1, 1024))
    assert client.post("/api/jobs", json={"audio_id": audio_id, "kind": "separation"}).status_code == 202
    job = _wait(client, audio_id, "separation")
    assert job["state"] == "error"
    assert "Not enough disk space to write the separated stems" in job["error"]
    assert client.get(f"/api/audio/{audio_id}").json()["separation"] is None


def test_jobs_for_a_recording_are_listed(client):
    up = client.post("/api/audio/upload", files={"file": ("list.wav", wav_bytes(melody([60, 62])), "audio/wav")})
    audio_id = up.json()["metadata"]["audio_id"]
    assert client.get(f"/api/jobs/{audio_id}").json() == []  # no job yet: an empty list, not a 404
    client.post("/api/jobs", json={"audio_id": audio_id, "kind": "analysis"})
    _wait(client, audio_id, "analysis")
    assert [j["kind"] for j in client.get(f"/api/jobs/{audio_id}").json()] == ["analysis"]
    assert client.get(f"/api/jobs/{'0' * 32}").status_code == 404
