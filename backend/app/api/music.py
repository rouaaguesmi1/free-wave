"""/api/music: notes, transcription exports, and representation conversion."""

from __future__ import annotations

import math
from typing import Literal

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.core import storage
from app.core.errors import FreeWaveError
from app.engines.pitch import notes as notelib
from app.engines.transcription.midi import midi_time_signature, midi_to_notes, notes_to_midi
from app.engines.transcription.musicxml import notes_to_musicxml
from app.engines.wave import synth
from app.schemas.usr import KeyEstimate, Meter, MusicalFeatures, NoteEvent
from app.services import pipeline

router = APIRouter(prefix="/api/music", tags=["music"])

ExportFormat = Literal["midi", "musicxml", "wav"]


class AudioRef(BaseModel):
    audio_id: str


class TranscribeRequest(AudioRef):
    format: ExportFormat = "midi"
    instrument: str = "piano"


class RenderRequest(BaseModel):
    notes: list[NoteEvent]
    format: ExportFormat = "midi"
    bpm: float = Field(120.0, gt=10, le=400)
    title: str = Field("Free-Wave", max_length=120)
    key_tonic: str | None = None
    key_mode: Literal["major", "minor"] | None = None
    meter: Meter | None = Field(None, description="Time signature and first downbeat (from the analysis); "
                                "4/4 from the first note's bar when absent. `bpm` counts its beats.")
    instrument: str = "piano"
    program: int = Field(0, ge=0, le=127)


class NotesBody(BaseModel):
    notes: list[NoteEvent] = Field(max_length=20000)


class ConvertRequest(BaseModel):
    from_: Literal["frequency", "note", "midi"] = Field(alias="from")
    values: list[float | str] = Field(min_length=1, max_length=512)
    a4_hz: float = Field(440.0, gt=300, lt=600)


class Converted(BaseModel):
    input: float | str
    frequency_hz: float | None
    midi: int | None
    midi_exact: float | None
    note: str | None
    cents: float | None
    wavelength_m: float | None
    period_ms: float | None
    error: str | None = None


def _export(notes: list[NoteEvent], fmt: ExportFormat, *, bpm: float, title: str, key: KeyEstimate | None = None,
            key_tonic: str | None = None, key_mode: str | None = None, instrument: str = "piano",
            program: int = 0, meter: Meter | None = None) -> Response:
    safe = storage.download_name(title)
    if fmt == "midi":
        sig = (meter.numerator, meter.denominator) if meter else (4, 4)
        return Response(notes_to_midi(notes, bpm=bpm, program=program, track_name=title, time_signature=sig),
                        media_type="audio/midi", headers={"Content-Disposition": f'attachment; filename="{safe}.mid"'})
    if fmt == "musicxml":
        xml = notes_to_musicxml(notes, bpm=bpm, title=title, key_tonic=key_tonic or (key.tonic if key else None),
                                key_mode=key_mode or (key.mode if key else None), meter=meter)
        return Response(xml, media_type="application/vnd.recordare.musicxml+xml",
                        headers={"Content-Disposition": f'attachment; filename="{safe}.musicxml"'})
    try:
        wav = synth.to_wav_bytes(synth.render_notes(notes, instrument=instrument), 44100)
    except ValueError as exc:
        raise FreeWaveError(str(exc)) from exc
    return Response(wav, media_type="audio/wav", headers={"Content-Disposition": f'attachment; filename="{safe}.wav"'})


@router.post("/detect-notes", response_model=MusicalFeatures)
def detect_notes(req: AudioRef) -> MusicalFeatures:
    return pipeline.ensure(req.audio_id, ["musical"]).musical_features


@router.post("/transcribe")
def transcribe(req: TranscribeRequest) -> Response:
    usr = pipeline.ensure(req.audio_id, ["musical"])
    mf = usr.musical_features
    notes = mf.effective_notes()
    if not notes:
        raise FreeWaveError("No pitched notes were detected in this recording, so there is nothing to transcribe.")
    title = usr.metadata.source.rsplit(".", 1)[0]
    return _export(notes, req.format, bpm=mf.tempo.bpm if mf.tempo else 120.0, title=title, key=mf.key,
                   instrument=req.instrument, meter=mf.meter)


@router.post("/render")
def render(req: RenderRequest) -> Response:
    """Export arbitrary (e.g. edited or generated) notes without needing an analysis."""
    if not req.notes:
        raise FreeWaveError("No notes to render.")
    return _export(req.notes, req.format, bpm=req.bpm, title=req.title, key_tonic=req.key_tonic,
                   key_mode=req.key_mode, instrument=req.instrument, program=req.program, meter=req.meter)


@router.post("/import-midi")
async def import_midi(file: UploadFile = File(...)) -> dict:
    data = await file.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise FreeWaveError("MIDI files are limited to 5 MB.")
    try:
        notes, bpm = midi_to_notes(data)
        sig = midi_time_signature(data)
    except Exception as exc:
        raise FreeWaveError("Could not read this file as Standard MIDI.") from exc
    return {"bpm": bpm, "time_signature": list(sig) if sig else None, "notes": [n.model_dump() for n in notes]}


@router.post("/convert", response_model=list[Converted])
def convert(req: ConvertRequest) -> list[Converted]:
    """Frequency ↔ note ↔ MIDI conversion, with wavelength in air and period."""
    out: list[Converted] = []
    for value in req.values:
        try:
            if req.from_ == "frequency":
                freq = float(value)
            elif req.from_ == "midi":
                freq = notelib.midi_to_frequency(float(value), req.a4_hz)
            else:
                freq = notelib.midi_to_frequency(notelib.name_to_midi(str(value)), req.a4_hz)
            if not math.isfinite(freq) or freq <= 0:
                raise ValueError("frequency must be a positive number")
            info = notelib.frequency_to_note(freq, a4_hz=req.a4_hz)
            out.append(Converted(
                input=value, frequency_hz=round(freq, 4),
                midi=info.midi if info else None,
                midi_exact=round(notelib.frequency_to_midi(freq, req.a4_hz), 4),
                note=info.name if info else None, cents=round(info.cents, 2) if info else None,
                wavelength_m=round(notelib.wavelength_m(freq), 4), period_ms=round(1000 / freq, 4),
            ))
        except (ValueError, TypeError) as exc:
            out.append(Converted(input=value, frequency_hz=None, midi=None, midi_exact=None, note=None, cents=None,
                                 wavelength_m=None, period_ms=None, error=str(exc)))
    return out


@router.get("/{audio_id}/export/{fmt}")
def export_get(audio_id: str, fmt: ExportFormat) -> Response:
    """GET-able export (handy for <a download> links)."""
    storage.load_usr(audio_id)
    return transcribe(TranscribeRequest(audio_id=audio_id, format=fmt))


@router.put("/{audio_id}/notes", response_model=MusicalFeatures)
def save_notes(audio_id: str, body: NotesBody) -> MusicalFeatures:
    """Save corrected notes with the recording. The transcription itself is kept untouched."""
    usr = pipeline.ensure(audio_id, ["musical"])
    usr.musical_features.edited_notes = sorted(body.notes, key=lambda n: (n.start_s, n.midi))
    storage.save_usr(usr)
    return usr.musical_features


@router.delete("/{audio_id}/notes", response_model=MusicalFeatures)
def discard_notes(audio_id: str) -> MusicalFeatures:
    """Discard saved corrections, returning to the transcription."""
    usr = storage.load_usr(audio_id)
    usr.musical_features.edited_notes = None
    storage.save_usr(usr)
    return usr.musical_features
