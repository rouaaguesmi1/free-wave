"""Wave synthesis: analytic waveforms, additive harmonics, and note rendering.

Every periodic waveform is built as a **band-limited Fourier series** (harmonics above
Nyquist are omitted). This matches what the Web Audio OscillatorNode plays in the browser
Wave Lab and avoids aliasing:

    sine      x(t) = A sin(2πft + φ)
    square    x(t) = A · 4/π   · Σ_{k odd}  sin(k(2πft + φ)) / k
    sawtooth  x(t) = A · 2/π   · Σ_{k≥1}   (−1)^{k+1} sin(k(2πft + φ)) / k
    triangle  x(t) = A · 8/π²  · Σ_{k odd}  (−1)^{(k−1)/2} sin(k(2πft + φ)) / k²
"""

from __future__ import annotations

import io
from typing import Literal

import numpy as np

from app.schemas.usr import NoteEvent

WaveShape = Literal["sine", "square", "sawtooth", "triangle"]


def fourier_coefficients(shape: WaveShape, max_harmonic: int) -> np.ndarray:
    """Sine-series amplitudes b_k for k = 1..max_harmonic (index 0 is unused, = 0)."""
    b = np.zeros(max_harmonic + 1)
    k = np.arange(1, max_harmonic + 1)
    if shape == "sine":
        b[1] = 1.0
    elif shape == "square":
        odd = k % 2 == 1
        b[k[odd]] = 4 / (np.pi * k[odd])
    elif shape == "sawtooth":
        b[k] = 2 / np.pi * ((-1.0) ** (k + 1)) / k
    elif shape == "triangle":
        odd = k % 2 == 1
        b[k[odd]] = 8 / np.pi**2 * ((-1.0) ** ((k[odd] - 1) // 2)) / k[odd] ** 2
    else:
        raise ValueError(f"Unknown waveform '{shape}'")
    return b


def periodic_wave(t: np.ndarray, frequency: float, amplitude: float = 1.0, phase: float = 0.0,
                  shape: WaveShape = "sine", sr: int = 44100,
                  harmonics: list[tuple[float, float]] | None = None) -> np.ndarray:
    """One oscillator. ``harmonics`` (amplitude, phase) pairs for k = 1.. override ``shape``."""
    nyquist = sr / 2
    max_k = max(1, int(nyquist // max(frequency, 1e-9)))
    out = np.zeros_like(t, dtype=np.float64)
    if harmonics:
        for k, (amp_k, phase_k) in enumerate(harmonics, start=1):
            if k > max_k or amp_k == 0:
                continue
            out += amp_k * np.sin(2 * np.pi * k * frequency * t + k * phase + phase_k)
    else:
        b = fourier_coefficients(shape, max_k if shape != "sine" else 1)
        for k in np.nonzero(b)[0]:
            out += b[k] * np.sin(k * (2 * np.pi * frequency * t + phase))
    return amplitude * out


def mix(components: list[dict], duration_s: float, sr: int = 44100) -> np.ndarray:
    """Sum several oscillators: dicts with frequency, amplitude, phase, shape, harmonics."""
    t = np.arange(int(round(duration_s * sr))) / sr
    total = np.zeros_like(t)
    for c in components:
        total += periodic_wave(t, c["frequency"], c.get("amplitude", 1.0), c.get("phase", 0.0),
                               c.get("shape", "sine"), sr, c.get("harmonics"))
    return total


def beat_frequency(f1: float, f2: float) -> float:
    """Two close tones interfere with an audible beating at |f1 − f2|."""
    return abs(f1 - f2)


def adsr(n: int, sr: int, attack: float, decay: float, sustain: float, release: float) -> np.ndarray:
    a, d, r = (max(1, int(x * sr)) for x in (attack, decay, release))
    env = np.full(n, sustain, dtype=np.float64)
    a = min(a, n)
    env[:a] = np.linspace(0, 1, a, endpoint=False)
    d_end = min(a + d, n)
    env[a:d_end] = np.linspace(1, sustain, d_end - a, endpoint=False)
    r = min(r, n)
    env[n - r :] *= np.linspace(1, 0, r)
    return env


INSTRUMENT_PRESETS: dict[str, dict] = {
    # harmonic amplitudes (k=1..), ADSR (s, s, level, s)
    "sine": {"harmonics": [1.0], "adsr": (0.01, 0.05, 0.9, 0.05)},
    "organ": {"harmonics": [1.0, 0.5, 0.0, 0.25, 0.0, 0.12, 0.0, 0.06], "adsr": (0.02, 0.0, 1.0, 0.08)},
    "piano": {"harmonics": [1.0, 0.45, 0.25, 0.15, 0.1, 0.06, 0.04, 0.02], "adsr": (0.005, 0.6, 0.25, 0.2)},
    "strings": {"harmonics": [1.0, 0.7, 0.5, 0.35, 0.25, 0.18, 0.12, 0.08], "adsr": (0.12, 0.1, 0.85, 0.25)},
    "flute": {"harmonics": [1.0, 0.2, 0.08, 0.03], "adsr": (0.06, 0.05, 0.9, 0.12)},
    "pluck": {"karplus": True},
}


def _karplus_strong(freq: float, n: int, sr: int, rng: np.random.Generator) -> np.ndarray:
    period = max(2, int(round(sr / freq)))
    buf = rng.uniform(-1, 1, period)
    out = np.empty(n)
    idx = 0
    for i in range(n):
        out[i] = buf[idx]
        nxt = (idx + 1) % period
        buf[idx] = 0.996 * 0.5 * (buf[idx] + buf[nxt])
        idx = nxt
    return out


def render_notes(notes: list[NoteEvent], *, sr: int = 44100, instrument: str = "piano",
                 tail_s: float = 0.5) -> np.ndarray:
    """Render note events to a mono signal, normalised to −1 dBFS peak."""
    if instrument not in INSTRUMENT_PRESETS:
        raise ValueError(f"Unknown instrument '{instrument}'. Available: {', '.join(INSTRUMENT_PRESETS)}")
    preset = INSTRUMENT_PRESETS[instrument]
    end = max((n.end_s for n in notes), default=0.0) + tail_s
    out = np.zeros(int(end * sr) + 1)
    rng = np.random.default_rng(7)  # deterministic renders
    for n in notes:
        start = int(n.start_s * sr)
        release = 0.0 if preset.get("karplus") else preset["adsr"][3]
        length = max(1, int((n.end_s - n.start_s + release) * sr))
        length = min(length, out.size - start)
        if length <= 0:
            continue
        gain = (n.velocity / 127.0) ** 1.5
        if preset.get("karplus"):
            tone = _karplus_strong(n.frequency_hz, length, sr, rng)
        else:
            t = np.arange(length) / sr
            amps = preset["harmonics"]
            tone = periodic_wave(t, n.frequency_hz, sr=sr, harmonics=[(a, 0.0) for a in amps])
            tone /= max(sum(amps), 1e-9)
            tone *= adsr(length, sr, *preset["adsr"])
        out[start : start + length] += gain * tone
    peak = np.abs(out).max()
    if peak > 0:
        out *= 10 ** (-1 / 20) / peak
    return out.astype(np.float32)


def to_wav_bytes(signal: np.ndarray, sr: int) -> bytes:
    import soundfile as sf

    buf = io.BytesIO()
    sf.write(buf, np.clip(signal, -1.0, 1.0), sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()
