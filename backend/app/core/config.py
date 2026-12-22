"""Runtime configuration, read once from environment variables.

Every setting has a safe local default, so the app runs with no configuration at all.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.environ.get(name)
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    storage_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("FREEWAVE_STORAGE_DIR", BACKEND_ROOT / "storage"))
    )
    # Upload guards, for disk space rather than memory (long files are processed in blocks):
    # a stored hour takes about 1.6 GB plus the upload itself (analysis copy and four stems).
    max_upload_bytes: int = int(os.environ.get("FREEWAVE_MAX_UPLOAD_MB", "1024")) * 1024 * 1024
    max_duration_s: float = float(os.environ.get("FREEWAVE_MAX_DURATION_S", "7200"))
    # All analysis runs on a mono signal resampled to this rate (Nyquist = 11.025 kHz),
    # which covers the musically relevant range and keeps pYIN / STFT fast.
    analysis_sample_rate: int = int(os.environ.get("FREEWAVE_ANALYSIS_SR", "22050"))
    cors_origins: list[str] = field(
        default_factory=lambda: _env_list(
            "FREEWAVE_CORS_ORIGINS", ["http://localhost:3000", "http://127.0.0.1:3000"]
        )
    )


settings = Settings()

ALLOWED_EXTENSIONS = {".wav", ".flac", ".ogg", ".oga", ".mp3", ".aiff", ".aif", ".webm", ".m4a"}
