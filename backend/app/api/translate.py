"""/api/translate: text / symbols / waves → music, and notes → analysable audio.

Every translation ends in the same representation (note events), and ``/to-audio`` turns
note events or a Wave Lab patch into a real recording in the USR store. From there, every
other lab can analyse it. This closes the loop between representations.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.wave import Oscillator
from app.core import storage
from app.core.errors import FreeWaveError
from app.engines.translation import text as textlib
from app.engines.wave import synth
from app.schemas.usr import USR, NoteEvent
from app.services import audio_service, pipeline

router = APIRouter(prefix="/api/translate", tags=["translate"])


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    scheme: textlib.Scheme = "letters"
    scale: str = "major"
    tonic: str = "C4"
    bpm: float = Field(100.0, gt=20, le=300)
    octaves: int = Field(2, ge=1, le=3)


class SymbolRequest(BaseModel):
    sequence: str = Field(min_length=1, max_length=2000)
    mapping: dict[str, str | None] = Field(min_length=1, max_length=256)
    separator: str | None = Field(None, max_length=4)
    bpm: float = Field(100.0, gt=20, le=300)
    beats: float = Field(0.5, gt=0, le=8)


class Translation(BaseModel):
    notes: list[NoteEvent]
    mapping: list[dict]
    bpm: float
    duration_s: float


class NotesToAudioRequest(BaseModel):
    notes: list[NoteEvent] = Field(min_length=1, max_length=5000)
    instrument: str = "piano"
    name: str = Field("Translated melody", max_length=120)
    origin: Literal["text", "generated"] = "generated"
    analyze: bool = True


class WaveToAudioRequest(BaseModel):
    oscillators: list[Oscillator] = Field(min_length=1, max_length=16)
    duration_s: float = Field(3.0, gt=0.2, le=30)
    name: str = Field("Wave Lab patch", max_length=120)
    analyze: bool = True


def _wrap(notes: list[NoteEvent], mapping: list[dict], bpm: float) -> Translation:
    return Translation(notes=notes, mapping=mapping, bpm=bpm, duration_s=max((n.end_s for n in notes), default=0.0))


@router.get("/schemes")
def schemes() -> dict:
    return {"schemes": ["letters", "syllables", "ascii"], "scales": list(textlib.SCALES),
            "instruments": list(synth.INSTRUMENT_PRESETS)}


@router.post("/text", response_model=Translation)
def text_to_music(req: TextRequest) -> Translation:
    try:
        notes, mapping = textlib.text_to_notes(req.text, scheme=req.scheme, scale=req.scale, tonic=req.tonic,
                                               bpm=req.bpm, octaves=req.octaves)
    except ValueError as exc:
        raise FreeWaveError(str(exc)) from exc
    if not notes:
        raise FreeWaveError("The text produced no notes (it contains no letters, digits or syllables).")
    return _wrap(notes, mapping, req.bpm)


@router.post("/symbols", response_model=Translation)
def symbols_to_music(req: SymbolRequest) -> Translation:
    try:
        notes, mapping = textlib.symbols_to_notes(req.sequence, req.mapping, bpm=req.bpm, beats=req.beats,
                                                  separator=req.separator)
    except ValueError as exc:
        raise FreeWaveError(str(exc)) from exc
    return _wrap(notes, mapping, req.bpm)


def _ingest_signal(signal, sr: int, name: str, origin: str, analyze: bool) -> USR:
    audio_id = storage.new_id()
    folder = storage.audio_dir(audio_id, must_exist=False)
    folder.mkdir(parents=True)
    path = folder / "original.wav"
    path.write_bytes(synth.to_wav_bytes(signal, sr))
    try:
        usr = audio_service.ingest_file(audio_id, path, f"{name}.wav", origin)
    except Exception:
        storage.delete(audio_id)
        raise
    return pipeline.run(audio_id) if analyze else usr


@router.post("/to-audio", response_model=USR, status_code=201)
def notes_to_audio(req: NotesToAudioRequest) -> USR:
    try:
        signal = synth.render_notes(req.notes, instrument=req.instrument)
    except ValueError as exc:
        raise FreeWaveError(str(exc)) from exc
    return _ingest_signal(signal, 44100, req.name, req.origin, req.analyze)


@router.post("/wave-to-audio", response_model=USR, status_code=201)
def wave_to_audio(req: WaveToAudioRequest) -> USR:
    sr = 44100
    signal = synth.mix([o.model_dump() for o in req.oscillators], req.duration_s, sr)
    peak = float(abs(signal).max()) if signal.size else 0.0
    if peak > 1.0:
        signal = signal / peak
    fade = min(signal.size // 2, int(0.01 * sr))  # 10 ms fades avoid clicks at the edges
    if fade:
        import numpy as np

        ramp = np.linspace(0, 1, fade)
        signal[:fade] *= ramp
        signal[-fade:] *= ramp[::-1]
    return _ingest_signal(signal, sr, req.name, "generated", req.analyze)
