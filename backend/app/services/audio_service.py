"""Ingest and derived-array services (Phase 1)."""

from __future__ import annotations

import errno
import logging
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from fastapi import UploadFile

from app.core import storage
from app.core.config import ALLOWED_EXTENSIONS, settings
from app.core.errors import InsufficientStorageError, PayloadTooLargeError, UnsupportedMediaError
from app.engines.signal import analysis
from app.engines.signal.decode import decode_file
from app.schemas.usr import USR, ArtifactRef, Metadata

logger = logging.getLogger("freewave.audio")

CHUNK = 1024 * 1024


async def ingest_upload(upload: UploadFile, origin: str = "upload") -> USR:
    filename = Path(upload.filename or "audio").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UnsupportedMediaError(
            f"Unsupported file type '{ext or '?'}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    audio_id = storage.new_id()
    folder = storage.audio_dir(audio_id, must_exist=False)
    folder.mkdir(parents=True)
    target = folder / f"original{ext}"
    written = 0
    try:
        with target.open("wb") as out:
            while chunk := await upload.read(CHUNK):
                written += len(chunk)
                if written > settings.max_upload_bytes:
                    raise PayloadTooLargeError(
                        f"File exceeds the {settings.max_upload_bytes // (1024 * 1024)} MB upload limit."
                    )
                try:
                    out.write(chunk)
                except OSError as exc:
                    if exc.errno == errno.ENOSPC:
                        raise InsufficientStorageError(
                            "The disk filled up while the file was uploading. Free some space or delete "
                            "recordings you no longer need, then try again."
                        ) from exc
                    raise
        if written == 0:
            raise UnsupportedMediaError("The uploaded file is empty.")
        return ingest_file(audio_id, target, filename, origin)
    except Exception:
        storage.delete(audio_id)  # never leave half-ingested folders behind
        raise


def ingest_file(audio_id: str, path: Path, source_name: str, origin: str) -> USR:
    decoded = decode_file(path, settings.analysis_sample_rate)
    if decoded.duration_s > settings.max_duration_s:
        raise PayloadTooLargeError(
            f"Audio is {decoded.duration_s:.0f} s long; the limit is {settings.max_duration_s:.0f} s."
        )
    storage.require_space(decoded.samples.nbytes, "store this recording's analysis copy")
    storage.save_samples(audio_id, decoded.samples)
    usr = USR(
        metadata=Metadata(
            audio_id=audio_id,
            source=source_name,
            duration_s=round(decoded.duration_s, 4),
            sample_rate_hz=decoded.original_sample_rate,
            channels=decoded.channels,
            analysis_sample_rate_hz=decoded.sample_rate,
            created_at=datetime.now(timezone.utc),
            origin=origin,  # type: ignore[arg-type]
        ),
        artifacts=[
            ArtifactRef(name="original", url=f"/api/audio/{audio_id}/file",
                        media_type="audio/*", description="Original uploaded file"),
            ArtifactRef(name="waveform", url=f"/api/audio/{audio_id}/waveform",
                        media_type="application/json", description="Min/max/RMS envelope"),
            ArtifactRef(name="spectrum", url=f"/api/audio/{audio_id}/spectrum",
                        media_type="application/json", description="Welch magnitude spectrum"),
            ArtifactRef(name="spectrogram", url=f"/api/audio/{audio_id}/spectrogram",
                        media_type="application/json", description="STFT magnitude (uint8, base64)"),
        ],
    )
    storage.save_usr(usr)
    logger.info("ingested audio_id=%s duration_s=%.2f sr=%d", audio_id, decoded.duration_s,
                decoded.original_sample_rate)
    return usr


def waveform(audio_id: str, points: int) -> dict:
    usr = storage.load_usr(audio_id)
    samples = storage.load_samples(audio_id)
    return analysis.waveform_envelope(samples, usr.metadata.analysis_sample_rate_hz, points)


def spectrum(audio_id: str, start_s: float | None, end_s: float | None, points: int) -> dict:
    usr = storage.load_usr(audio_id)
    samples = storage.load_samples(audio_id)
    return analysis.spectrum(samples, usr.metadata.analysis_sample_rate_hz, start_s=start_s, end_s=end_s,
                             points=points, a4_hz=usr.musical_features.tuning.a4_hz)


def _stft_db_cached(audio_id: str) -> np.ndarray:
    path = storage.cache_dir(audio_id) / "stft_db.npy"
    if path.exists():
        return np.load(path).astype(np.float32)
    usr = storage.load_usr(audio_id)
    # Pooled to ≤ 4096 columns while computing: the view asks for ≤ 1200, and an hour at full
    # resolution would be ~600 MB.
    db = analysis.stft_db(storage.load_samples(audio_id), usr.metadata.analysis_sample_rate_hz, max_frames=4096)
    np.save(path, db.astype(np.float16))
    return db


def spectrogram(audio_id: str, max_frames: int, bins: int, scale: str) -> dict:
    usr = storage.load_usr(audio_id)
    img = analysis.spectrogram_image(
        _stft_db_cached(audio_id), usr.metadata.analysis_sample_rate_hz, usr.metadata.duration_s,
        max_frames=max_frames, n_bins=bins, scale=scale,
    )
    return analysis.spectrogram_payload(img, scale)
