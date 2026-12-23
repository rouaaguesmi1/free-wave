"""/api/instruments: timbre, instrument-family estimates and source separation."""

from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core import storage
from app.core.errors import NotFoundError
from app.engines.instruments import learned
from app.engines.separation.separate import demucs_available
from app.schemas.usr import USR
from app.services import pipeline

router = APIRouter(prefix="/api/instruments", tags=["instruments"])

_STEM_RE = re.compile(r"^[a-z]{2,20}$")


class SeparateRequest(BaseModel):
    audio_id: str
    method: Literal["spectral", "demucs"] = "spectral"


@router.get("/engines")
def engines() -> dict:
    return {"spectral": True, "demucs": demucs_available(), "learned": learned.load_model() is not None}


@router.post("/analyze", response_model=USR)
def analyze(req: SeparateRequest) -> USR:
    """Timbre profile + instrument-family estimates (runs prerequisites as needed)."""
    return pipeline.ensure(req.audio_id, ["timbre"])


class RecogniseRequest(BaseModel):
    audio_id: str


@router.post("/recognise", response_model=USR)
def recognise(req: RecogniseRequest) -> USR:
    """The trained model's instrument-family estimate, on the notes already found."""
    if learned.load_model() is None:
        raise NotFoundError("The instrument model file is missing. Run scripts/train_instrument_model.py.")
    return pipeline.run_learned_instruments(req.audio_id)


@router.post("/separate", response_model=USR)
def separate(req: SeparateRequest) -> USR:
    usr = storage.load_usr(req.audio_id)
    pipeline.run_separation(usr, method=req.method)
    return storage.load_usr(req.audio_id)


@router.get("/{audio_id}/stems/{stem}")
def stem_file(audio_id: str, stem: str) -> FileResponse:
    if not _STEM_RE.fullmatch(stem):
        raise NotFoundError(f"Unknown stem '{stem}'")
    path = storage.stems_dir(audio_id) / f"{stem}.wav"
    if not path.exists():
        raise NotFoundError(f"Stem '{stem}' not found. Run separation first.")
    return FileResponse(path, media_type="audio/wav")
