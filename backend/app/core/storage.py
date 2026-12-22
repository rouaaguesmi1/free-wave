"""Filesystem storage for audio, artifacts and USR documents.

Layout::

    storage/<audio_id>/
        original<.ext>        the uploaded file, untouched (used for playback)
        samples.npy           mono float32 signal at the analysis sample rate
        usr.json              the Universal Sound Representation
        cache/*.npy|json      memoised derived arrays (spectrogram, spectrum ...)
        stems/*.wav           separated sources

IDs are server-generated hex strings and are validated on every access, so a crafted
``audio_id`` can never escape the storage root.
"""

from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path

import numpy as np

from app.core.config import settings
from app.core.errors import InsufficientStorageError, NotFoundError
from app.schemas.usr import USR, USR_VERSION

_ID_RE = re.compile(r"^[a-f0-9]{32}$")


SPACE_MARGIN_BYTES = 256 * 2**20  # never fill the disk to the last byte


def _mb(n: int) -> str:
    return f"{n / 2**30:.1f} GB" if n >= 2**30 else f"{max(1, round(n / 2**20))} MB"


def require_space(nbytes: int, what: str, where: Path | None = None) -> None:
    """Refuse up front, with a plain message, when the disk (of the store, or of ``where``) cannot
    hold ``nbytes`` more."""
    if where is not None:
        while not where.exists() and where != where.parent:
            where = where.parent  # a folder that does not exist yet lives on its nearest parent's disk
    free = shutil.disk_usage(where or root()).free - SPACE_MARGIN_BYTES
    if nbytes > free:
        raise InsufficientStorageError(
            f"Not enough disk space to {what}: it needs about {_mb(nbytes)} and {_mb(max(0, free))} is free. "
            "Free some space or delete recordings you no longer need, then try again."
        )


def download_name(text: str, fallback: str = "free-wave") -> str:
    """A filename safe for a Content-Disposition header (ASCII letters, digits, - and _)."""
    return "".join(c if c.isascii() and (c.isalnum() or c in "-_") else "_" for c in text)[:60].strip("_") or fallback


def new_id() -> str:
    return uuid.uuid4().hex


def root() -> Path:
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    return settings.storage_dir


def audio_dir(audio_id: str, *, must_exist: bool = True) -> Path:
    if not _ID_RE.fullmatch(audio_id):
        raise NotFoundError(f"Unknown audio id '{audio_id}'")
    path = root() / audio_id
    if must_exist and not path.is_dir():
        raise NotFoundError(f"Unknown audio id '{audio_id}'")
    return path


def cache_dir(audio_id: str) -> Path:
    path = audio_dir(audio_id) / "cache"
    path.mkdir(exist_ok=True)
    return path


def stems_dir(audio_id: str) -> Path:
    path = audio_dir(audio_id) / "stems"
    path.mkdir(exist_ok=True)
    return path


def original_path(audio_id: str) -> Path:
    for candidate in audio_dir(audio_id).glob("original.*"):
        return candidate
    raise NotFoundError(f"Original audio missing for '{audio_id}'")


def save_samples(audio_id: str, samples: np.ndarray) -> None:
    np.save(audio_dir(audio_id) / "samples.npy", samples.astype(np.float32, copy=False))


def load_samples(audio_id: str) -> np.ndarray:
    path = audio_dir(audio_id) / "samples.npy"
    if not path.exists():
        raise NotFoundError(f"Samples missing for '{audio_id}'")
    return np.load(path)


def save_usr(usr: USR) -> None:
    usr.usr_version = USR_VERSION  # written by the current schema, so it is a current document
    path = audio_dir(usr.metadata.audio_id) / "usr.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(usr.model_dump_json(indent=2), encoding="utf-8")
    tmp.replace(path)  # atomic on the same filesystem: readers never see a half-written file


def load_usr(audio_id: str) -> USR:
    path = audio_dir(audio_id) / "usr.json"
    if not path.exists():
        raise NotFoundError(f"USR missing for '{audio_id}'")
    return USR.model_validate_json(path.read_text(encoding="utf-8"))


def list_ids() -> list[str]:
    return sorted(
        (p.name for p in root().iterdir() if p.is_dir() and _ID_RE.fullmatch(p.name)),
        key=lambda name: (root() / name).stat().st_mtime,
        reverse=True,
    )


def delete(audio_id: str) -> None:
    shutil.rmtree(audio_dir(audio_id))


def cache_json(audio_id: str, key: str) -> dict | None:
    path = cache_dir(audio_id) / f"{key}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def store_json(audio_id: str, key: str, payload: dict) -> None:
    (cache_dir(audio_id) / f"{key}.json").write_text(json.dumps(payload), encoding="utf-8")
