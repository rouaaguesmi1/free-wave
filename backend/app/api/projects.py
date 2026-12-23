"""/api/projects: export a complete analysis bundle as a zip."""

from __future__ import annotations

import io
import zipfile

from fastapi import APIRouter
from fastapi.responses import Response

from app.core import storage
from app.engines.transcription.midi import notes_to_midi
from app.engines.transcription.musicxml import notes_to_musicxml

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("/{audio_id}/export")
def export_bundle(audio_id: str) -> Response:
    """Zip: usr.json, original audio, transcription (MIDI + MusicXML), speech transcript and any stems."""
    usr = storage.load_usr(audio_id)
    base = storage.download_name(usr.metadata.source.rsplit(".", 1)[0], "recording")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("usr.json", usr.model_dump_json(indent=2))
        original = storage.original_path(audio_id)
        zf.write(original, f"audio/{base}{original.suffix}")
        mf = usr.musical_features
        notes = mf.effective_notes()
        if notes:
            bpm = mf.tempo.bpm if mf.tempo else 120.0
            sig = (mf.meter.numerator, mf.meter.denominator) if mf.meter else (4, 4)
            zf.writestr(f"music/{base}.mid", notes_to_midi(notes, bpm=bpm, track_name=base, time_signature=sig))
            zf.writestr(f"music/{base}.musicxml", notes_to_musicxml(
                notes, bpm=bpm, title=base, key_tonic=mf.key.tonic if mf.key else None,
                key_mode=mf.key.mode if mf.key else None, meter=mf.meter))
        if usr.speech is not None:
            from app.engines.speech.whisper import to_srt, to_text

            zf.writestr(f"speech/{base}-transcript.txt", to_text(usr.speech))
            zf.writestr(f"speech/{base}-transcript.srt", to_srt(usr.speech))
        stems = storage.audio_dir(audio_id) / "stems"
        if stems.is_dir():
            for stem in sorted(stems.glob("*.wav")):
                zf.write(stem, f"stems/{stem.name}")
        zf.writestr("README.txt", (
            f"Free-Wave export of '{usr.metadata.source}'\n"
            f"USR version {usr.usr_version}. Stages: {', '.join(usr.stages_completed) or 'none'}\n"
            "usr.json is the Universal Sound Representation; see shared/schemas/usr.schema.json.\n"
        ))
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{base}-free-wave.zip"'})
