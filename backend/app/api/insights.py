"""/api/emotion and /api/visual: mood estimates and visual parameters."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.schemas.usr import EmotionalFeatures, VisualParameters
from app.services import pipeline

router = APIRouter(tags=["insights"])


class AudioRef(BaseModel):
    audio_id: str


@router.post("/api/emotion/analyze", response_model=EmotionalFeatures)
def emotion(req: AudioRef) -> EmotionalFeatures:
    usr = pipeline.ensure(req.audio_id, ["emotion"])
    assert usr.emotional_features is not None
    return usr.emotional_features


@router.post("/api/visual/parameters", response_model=VisualParameters)
def visual(req: AudioRef) -> VisualParameters:
    usr = pipeline.ensure(req.audio_id, ["visual"])
    assert usr.visual_parameters is not None
    return usr.visual_parameters
