"""/api/jobs: start long analyses and separations in the background, then poll them."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core import storage
from app.core.errors import FreeWaveError, NotFoundError
from app.services import jobs, pipeline

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

# Measured on a laptop CPU for a mixed recording (docs/roadmap.md): analysis ≈ 0.10 s and
# spectral separation ≈ 0.08 s per second of audio. Shown to the user as a rough estimate.
ANALYSIS_S_PER_S = 0.10
SEPARATION_S_PER_S = 0.08


class JobRequest(BaseModel):
    audio_id: str
    kind: jobs.JobKind = "analysis"
    stages: list[str] | None = Field(default=None, description="analysis: defaults to every stage except separation")
    force: bool = False
    method: Literal["spectral", "demucs"] = "spectral"


@router.post("", response_model=jobs.Job, status_code=202)
def start(req: JobRequest) -> jobs.Job:
    usr = storage.load_usr(req.audio_id)  # 404 for an unknown recording, before anything is queued
    duration = usr.metadata.duration_s
    if req.kind == "analysis":
        try:
            pipeline._resolve(req.stages or [s for s in pipeline.STAGES if s != "separation"])
        except ValueError as exc:
            raise FreeWaveError(str(exc)) from exc

        def work(progress) -> None:
            pipeline.run(req.audio_id, req.stages, force=req.force, progress=progress)

        return jobs.start(req.audio_id, "analysis", work, estimated_s=round(duration * ANALYSIS_S_PER_S, 1))

    def separate(progress) -> None:
        progress("separation", 0, 1)
        pipeline.run_separation(storage.load_usr(req.audio_id), method=req.method)

    estimate = None if req.method == "demucs" else round(duration * SEPARATION_S_PER_S, 1)
    return jobs.start(req.audio_id, "separation", separate, estimated_s=estimate)


@router.get("/{audio_id}", response_model=list[jobs.Job])
def for_recording(audio_id: str) -> list[jobs.Job]:
    """Every job known for a recording (empty when none): how a page finds a job to pick up again."""
    storage.audio_dir(audio_id)  # 404 for an unknown recording
    return [j for kind in ("analysis", "separation") if (j := jobs.get(audio_id, kind)) is not None]


@router.get("/{audio_id}/{kind}", response_model=jobs.Job)
def status(audio_id: str, kind: jobs.JobKind) -> jobs.Job:
    job = jobs.get(audio_id, kind)
    if job is None:
        raise NotFoundError(f"No {kind} job for '{audio_id}'")
    return job
