"""/api/wave: server-side synthesis (WAV export of Wave Lab patches) and wave math."""

from __future__ import annotations

from typing import Literal

import numpy as np
from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator

from app.engines.pitch.notes import frequency_to_note, wavelength_m
from app.engines.wave import synth

router = APIRouter(prefix="/api/wave", tags=["wave"])


class Oscillator(BaseModel):
    shape: Literal["sine", "square", "sawtooth", "triangle"] = "sine"
    frequency: float = Field(440.0, gt=0, le=20000, description="Hz")
    amplitude: float = Field(0.5, ge=0, le=1)
    phase: float = Field(0.0, description="radians")
    harmonics: list[tuple[float, float]] | None = Field(
        default=None, max_length=64, description="(amplitude, phase) for harmonics 1..N; overrides shape"
    )


class GenerateRequest(BaseModel):
    oscillators: list[Oscillator] = Field(min_length=1, max_length=16)
    duration_s: float = Field(2.0, gt=0, le=30)
    sample_rate: int = Field(44100, ge=8000, le=96000)
    format: Literal["wav", "json"] = "wav"
    normalize: bool = True
    points: int = Field(2000, ge=16, le=20000, description="Samples returned for format=json")

    @model_validator(mode="after")
    def _below_nyquist(self) -> "GenerateRequest":
        for osc in self.oscillators:
            if osc.frequency >= self.sample_rate / 2:
                raise ValueError(f"Frequency {osc.frequency} Hz is above Nyquist for {self.sample_rate} Hz")
        return self


@router.post("/generate")
def generate(req: GenerateRequest):
    signal = synth.mix([o.model_dump() for o in req.oscillators], req.duration_s, req.sample_rate)
    peak = float(np.abs(signal).max()) if signal.size else 0.0
    if req.normalize and peak > 1.0:
        signal = signal / peak  # avoid clipping when waves add constructively
    if req.format == "wav":
        return Response(synth.to_wav_bytes(signal, req.sample_rate), media_type="audio/wav",
                        headers={"Content-Disposition": 'attachment; filename="free-wave-lab.wav"'})
    freqs = [o.frequency for o in req.oscillators]
    beats = [{"a": a, "b": b, "beat_hz": synth.beat_frequency(freqs[a], freqs[b])}
             for a in range(len(freqs)) for b in range(a + 1, len(freqs))
             if 0 < synth.beat_frequency(freqs[a], freqs[b]) < 20]
    step = max(1, signal.size // req.points)
    return {
        "sample_rate": req.sample_rate,
        "step": step,
        "samples": np.round(signal[::step], 5).tolist(),
        "peak": peak,
        "beats": beats,
        "physics": [_physics(f) for f in freqs],
    }


def _physics(f: float) -> dict:
    note = frequency_to_note(f)
    return {
        "frequency_hz": f,
        "period_ms": 1000.0 / f,
        "wavelength_m": wavelength_m(f),
        "angular_frequency_rad_s": 2 * np.pi * f,
        "note": note.name if note else None,
        "cents": round(note.cents, 2) if note else None,
    }


@router.get("/coefficients/{shape}")
def coefficients(shape: Literal["sine", "square", "sawtooth", "triangle"], harmonics: int = 32) -> dict:
    """Fourier sine-series coefficients b_k used for each basic shape (k = 1..harmonics)."""
    harmonics = max(1, min(harmonics, 256))
    b = synth.fourier_coefficients(shape, harmonics)
    return {"shape": shape, "b": np.round(b[1:], 8).tolist()}
