"""Test configuration: isolated storage and synthetic signals with known ground truth."""

from __future__ import annotations

import os
import tempfile

# Must be set before `app` is imported: settings are read once at import time.
os.environ["FREEWAVE_STORAGE_DIR"] = tempfile.mkdtemp(prefix="freewave-test-")

import io  # noqa: E402

import numpy as np  # noqa: E402
import pytest  # noqa: E402

SR = 22050


def tone(freq: float, duration: float, sr: int = SR, amp: float = 0.5, harmonics: int = 1) -> np.ndarray:
    t = np.arange(int(duration * sr)) / sr
    out = np.zeros_like(t)
    for k in range(1, harmonics + 1):
        out += (amp / k) * np.sin(2 * np.pi * freq * k * t)
    fade = min(int(0.01 * sr), out.size // 2)  # avoid clicks that would look like onsets
    if fade:
        ramp = np.linspace(0, 1, fade)
        out[:fade] *= ramp
        out[-fade:] *= ramp[::-1]
    return out.astype(np.float32)


def melody(midis: list[int], note_s: float = 0.4, gap_s: float = 0.05, sr: int = SR, harmonics: int = 3) -> np.ndarray:
    parts = []
    for m in midis:
        parts.append(tone(440 * 2 ** ((m - 69) / 12), note_s, sr, harmonics=harmonics))
        parts.append(np.zeros(int(gap_s * sr), dtype=np.float32))
    return np.concatenate(parts)


def wav_bytes(signal: np.ndarray, sr: int = SR) -> bytes:
    import soundfile as sf

    buf = io.BytesIO()
    sf.write(buf, signal, sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c
