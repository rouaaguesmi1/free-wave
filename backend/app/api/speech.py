"""/api/speech: the speech-to-text engine's state and transcript downloads.

Transcription itself runs as a background job (``POST /api/jobs`` with ``kind: "speech"``).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from fastapi.responses import Response

from app.core import storage
from app.core.errors import AnalysisRequiredError
from app.engines.speech import whisper

router = APIRouter(prefix="/api/speech", tags=["speech"])

FORMATS = {
    "txt": ("text/plain; charset=utf-8", whisper.to_text),
    "srt": ("application/x-subrip; charset=utf-8", whisper.to_srt),
    "vtt": ("text/vtt; charset=utf-8", whisper.to_vtt),
}


@router.get("/engines")
def engines() -> dict:
    """Whether faster-whisper is installed, and which model sizes are already downloaded."""
    return whisper.engines()


@router.get("/{audio_id}/export/{fmt}")
def export(audio_id: str, fmt: Literal["txt", "srt", "vtt"]) -> Response:
    usr = storage.load_usr(audio_id)
    if usr.speech is None:
        raise AnalysisRequiredError("This recording has no transcript yet. Transcribe it in the Voice Lab first.")
    media, render = FORMATS[fmt]
    stem = storage.download_name(usr.metadata.source.rsplit(".", 1)[0], "recording")
    return Response(render(usr.speech), media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="{stem}-transcript.{fmt}"'})
