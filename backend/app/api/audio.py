"""/api/audio: upload, analysis, and Phase 1 visual data."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core import storage
from app.schemas.usr import USR
from app.services import audio_service, jobs, pipeline

router = APIRouter(prefix="/api/audio", tags=["audio"])

MEDIA_TYPES = {
    ".wav": "audio/wav", ".flac": "audio/flac", ".ogg": "audio/ogg", ".oga": "audio/ogg",
    ".mp3": "audio/mpeg", ".aiff": "audio/aiff", ".aif": "audio/aiff", ".webm": "audio/webm",
    ".m4a": "audio/mp4",
}


class AudioSummary(BaseModel):
    audio_id: str
    source: str
    origin: str
    duration_s: float
    created_at: str
    stages_completed: list[str]


class AnalyzeRequest(BaseModel):
    audio_id: str
    stages: list[str] | None = Field(default=None, description="Defaults to every stage except separation")
    force: bool = False


@router.post("/upload", response_model=USR, status_code=201)
async def upload(file: UploadFile = File(...),
                 origin: Literal["upload", "recording"] = Form("upload")) -> USR:
    return await audio_service.ingest_upload(file, origin)


@router.post("/analyze", response_model=USR)
def analyze(req: AnalyzeRequest) -> USR:
    try:
        return pipeline.run(req.audio_id, req.stages, force=req.force)
    except ValueError as exc:
        from app.core.errors import FreeWaveError

        raise FreeWaveError(str(exc)) from exc


@router.get("/stages")
def stages() -> dict:
    return {"stages": pipeline.available_stages()}


@router.get("", response_model=list[AudioSummary])
def list_audio() -> list[AudioSummary]:
    out = []
    for audio_id in storage.list_ids():
        try:
            usr = storage.load_usr(audio_id)
        except Exception:
            continue  # skip half-written or legacy folders rather than failing the listing
        out.append(AudioSummary(
            audio_id=audio_id, source=usr.metadata.source, origin=usr.metadata.origin,
            duration_s=usr.metadata.duration_s, created_at=usr.metadata.created_at.isoformat(),
            stages_completed=list(usr.stages_completed),
        ))
    return out


@router.get("/{audio_id}", response_model=USR)
def get_usr(audio_id: str) -> USR:
    return storage.load_usr(audio_id)


@router.delete("/{audio_id}", status_code=204)
def delete_audio(audio_id: str) -> None:
    from app.core.errors import FreeWaveError

    if any((j := jobs.get(audio_id, kind)) and j.state in ("queued", "running") for kind in ("analysis", "separation")):
        raise FreeWaveError("This recording is still being processed; delete it when the job has finished.")
    with pipeline.lock(audio_id):
        storage.delete(audio_id)
    jobs.forget(audio_id)


@router.get("/{audio_id}/file")
def original_file(audio_id: str) -> FileResponse:
    path = storage.original_path(audio_id)
    return FileResponse(path, media_type=MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream"))


@router.get("/{audio_id}/waveform")
def waveform(audio_id: str, points: int = Query(2000, ge=16, le=20000)) -> dict:
    return audio_service.waveform(audio_id, points)


@router.get("/{audio_id}/spectrum")
def spectrum(audio_id: str, start_s: float | None = Query(None, ge=0), end_s: float | None = Query(None, ge=0),
             points: int = Query(1024, ge=64, le=4096)) -> dict:
    return audio_service.spectrum(audio_id, start_s, end_s, points)


@router.get("/{audio_id}/spectrogram")
def spectrogram(audio_id: str, max_frames: int = Query(800, ge=32, le=4000),
                bins: int = Query(256, ge=32, le=1024),
                scale: Literal["log", "linear"] = Query("log")) -> dict:
    return audio_service.spectrogram(audio_id, max_frames, bins, scale)
