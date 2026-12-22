"""Core signal processing: waveform envelope, spectrum, spectrogram and frame features.

Conventions
-----------
* Levels are in dBFS: a full-scale sine (amplitude 1.0) reads 0 dB.
* A *spectrum* is one magnitude-vs-frequency curve averaged over a time span (Welch).
  A *spectrogram* is magnitude over frequency **and** time (STFT). They are not the same.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass

import numpy as np
from scipy import signal as sps

from app.engines.pitch.notes import frequency_to_note
from app.engines.signal import blocks
from app.schemas.usr import AudioFeatures, FeatureSeries, SpectralPeak

N_FFT = 2048
HOP = 512
DB_FLOOR = -100.0


def _db(power: np.ndarray) -> np.ndarray:
    return 10.0 * np.log10(np.maximum(power, 10 ** (DB_FLOOR / 10)))


# --------------------------------------------------------------------------- waveform


def waveform_envelope(samples: np.ndarray, sr: int, points: int) -> dict:
    """Min/max/RMS per bucket, so the shape survives heavy downsampling."""
    points = int(max(16, min(points, 20000)))
    n = samples.shape[0]
    if n == 0:
        return {"points": 0, "duration_s": 0.0, "min": [], "max": [], "rms": []}
    points = min(points, n)
    edges = np.linspace(0, n, points + 1).astype(int)
    mins, maxs, rms = np.empty(points), np.empty(points), np.empty(points)
    for i in range(points):
        chunk = samples[edges[i] : max(edges[i + 1], edges[i] + 1)]
        mins[i], maxs[i] = chunk.min(), chunk.max()
        rms[i] = np.sqrt(np.mean(chunk.astype(np.float64) ** 2))
    return {
        "points": points,
        "duration_s": n / sr,
        "sample_rate_hz": sr,
        "min": np.round(mins, 5).tolist(),
        "max": np.round(maxs, 5).tolist(),
        "rms": np.round(rms, 5).tolist(),
    }


# --------------------------------------------------------------------------- spectrum


def _parabolic_peak(db: np.ndarray, i: int) -> tuple[float, float]:
    """Sub-bin peak position via parabolic interpolation of the dB curve."""
    if i <= 0 or i >= len(db) - 1:
        return float(i), float(db[i])
    a, b, c = db[i - 1], db[i], db[i + 1]
    denom = a - 2 * b + c
    if denom == 0:
        return float(i), float(b)
    p = 0.5 * (a - c) / denom
    return i + p, b - 0.25 * (a - c) * p


def find_peaks(freqs: np.ndarray, db: np.ndarray, *, count: int, a4_hz: float = 440.0,
               min_hz: float = 20.0, prominence_db: float = 10.0) -> list[SpectralPeak]:
    idx, props = sps.find_peaks(db, prominence=prominence_db)
    idx = idx[freqs[idx] >= min_hz]
    idx = idx[np.argsort(db[idx])[::-1]][:count]
    df = freqs[1] - freqs[0]
    peaks = []
    for i in sorted(idx):
        pos, level = _parabolic_peak(db, int(i))
        f = float(freqs[0] + pos * df)
        note = frequency_to_note(f, a4_hz=a4_hz) if f > 0 else None
        peaks.append(
            SpectralPeak(
                frequency_hz=round(f, 3),
                magnitude_db=round(float(level), 2),
                note=note.name if note else None,
                cents_offset=round(note.cents, 1) if note else None,
            )
        )
    return peaks


def spectrum(samples: np.ndarray, sr: int, *, start_s: float | None = None, end_s: float | None = None,
             points: int = 1024, peaks: int = 12, a4_hz: float = 440.0) -> dict:
    """Welch-averaged magnitude spectrum over [start_s, end_s] (whole file by default)."""
    a = 0 if start_s is None else max(0, int(start_s * sr))
    b = samples.shape[0] if end_s is None else min(samples.shape[0], int(end_s * sr))
    segment = samples[a:b]
    if segment.shape[0] < 64:
        segment = np.pad(segment, (0, 64 - segment.shape[0]))
    nperseg = int(min(8192, 2 ** np.floor(np.log2(segment.shape[0]))))
    nfft = max(8192, nperseg)
    freqs, power = blocks.welch(segment, sr, nperseg=nperseg, nfft=nfft)
    db = _db(power * 2.0)  # ×2: a sine of amplitude A has power A²/2 → 0 dBFS at A = 1

    found = find_peaks(freqs, db, count=peaks, a4_hz=a4_hz)

    # Transport: log-spaced bins with max-pooling, so narrow peaks are preserved.
    lo, hi = 20.0, sr / 2
    edges = np.geomspace(lo, hi, points + 1)
    centers = np.sqrt(edges[:-1] * edges[1:])
    bin_idx = np.searchsorted(freqs, edges)
    out = np.full(points, DB_FLOOR)
    for i in range(points):
        s, e = bin_idx[i], max(bin_idx[i + 1], bin_idx[i] + 1)
        if s < len(db):
            out[i] = db[s:e].max()
    return {
        "start_s": a / sr,
        "end_s": b / sr,
        "frequencies_hz": np.round(centers, 3).tolist(),
        "magnitudes_db": np.round(out, 2).tolist(),
        "peaks": [p.model_dump() for p in found],
        "resolution_hz": sr / nfft,
    }


# --------------------------------------------------------------------------- spectrogram


def stft_db(samples: np.ndarray, sr: int = 22050, max_frames: int | None = None) -> np.ndarray:
    """|STFT| in dBFS, shape (freq_bins, frames), computed block by block.

    With ``max_frames``, long recordings are max-pooled in time as they are computed, so an
    hour never holds its full-resolution spectrogram in memory (a peak stays a peak).
    """
    total = 1 + samples.size // HOP
    group = 1 if max_frames is None or total <= max_frames else int(np.ceil(total / max_frames))
    step_frames = group * max(1, int(round(blocks.BLOCK_S * sr / HOP / group)))
    if group == 1 and blocks._single(samples.size, sr, blocks.BLOCK_S, blocks.PAD_S):
        return _stft_db(samples)
    parts = []
    for f0, f1, s0, s1 in blocks.plan(samples.size, sr, HOP, block_s=step_frames * HOP / sr):
        db = _stft_db(samples[s0:s1])[:, f0 - s0 // HOP:f1 - s0 // HOP]
        if group > 1:
            n = -(-db.shape[1] // group) * group
            db = np.pad(db, ((0, 0), (0, n - db.shape[1])), mode="edge")
            db = db.reshape(db.shape[0], -1, group).max(axis=2)
        parts.append(db)
    return np.concatenate(parts, axis=1)


def _stft_db(samples: np.ndarray) -> np.ndarray:
    window = sps.get_window("hann", N_FFT)
    padded = np.pad(samples, (N_FFT // 2, N_FFT // 2))
    n_frames = 1 + max(0, (padded.shape[0] - N_FFT) // HOP)
    frames = np.lib.stride_tricks.sliding_window_view(padded, N_FFT)[::HOP][:n_frames]
    mag = np.abs(np.fft.rfft(frames * window, axis=1)).T
    # Normalise so a full-scale sine peaks at 0 dB: sum(window)/2 is the sine gain.
    mag /= window.sum() / 2
    return (20 * np.log10(np.maximum(mag, 1e-5))).astype(np.float32)


@dataclass(frozen=True)
class SpectrogramImage:
    data: bytes  # uint8 row-major, rows = frequency (low → high), cols = time
    n_freq: int
    n_time: int
    frequencies_hz: list[float]
    db_min: float
    db_max: float
    duration_s: float


def spectrogram_image(db: np.ndarray, sr: int, duration_s: float, *, max_frames: int = 800,
                      n_bins: int = 256, scale: str = "log", db_range: float = 90.0) -> SpectrogramImage:
    n_fft_bins = db.shape[0]
    freqs = np.linspace(0, sr / 2, n_fft_bins)

    if scale == "linear":
        target = np.linspace(0, sr / 2, n_bins)
    else:  # log frequency axis is closer to how we hear pitch
        target = np.geomspace(30.0, sr / 2, n_bins)
    # Max-pool FFT bins into the target bins (falls back to interpolation where bins are sparse).
    edges = np.concatenate([[target[0]], (target[:-1] + target[1:]) / 2, [target[-1]]])
    idx = np.clip(np.searchsorted(freqs, edges), 0, n_fft_bins - 1)
    out = np.empty((n_bins, db.shape[1]), dtype=np.float32)
    for i in range(n_bins):
        s, e = idx[i], idx[i + 1]
        out[i] = db[s:e].max(axis=0) if e > s else db[s]

    if out.shape[1] > max_frames:  # time max-pooling
        t_edges = np.linspace(0, out.shape[1], max_frames + 1).astype(int)
        out = np.stack([out[:, t_edges[j] : max(t_edges[j + 1], t_edges[j] + 1)].max(axis=1)
                        for j in range(max_frames)], axis=1)

    db_max = float(min(0.0, out.max())) if out.size else 0.0
    db_min = db_max - db_range
    q = np.clip((out - db_min) / (db_max - db_min), 0, 1)
    img = np.round(q * 255).astype(np.uint8)
    return SpectrogramImage(
        data=img.tobytes(order="C"),
        n_freq=n_bins,
        n_time=img.shape[1],
        frequencies_hz=np.round(target, 2).tolist(),
        db_min=db_min,
        db_max=db_max,
        duration_s=duration_s,
    )


def spectrogram_payload(img: SpectrogramImage, scale: str) -> dict:
    return {
        "encoding": "uint8-base64",
        "layout": "rows=frequency(low→high), cols=time",
        "scale": scale,
        "n_freq": img.n_freq,
        "n_time": img.n_time,
        "frequencies_hz": img.frequencies_hz,
        "db_min": img.db_min,
        "db_max": img.db_max,
        "duration_s": img.duration_s,
        "data": base64.b64encode(img.data).decode("ascii"),
    }


# --------------------------------------------------------------------------- frame features


def _series(values: np.ndarray, frame_rate: float, units: str, max_points: int = 1000) -> FeatureSeries:
    values = np.nan_to_num(np.asarray(values, dtype=np.float64))
    stats = values if values.size else np.zeros(1)
    if values.size > max_points:
        factor = int(np.ceil(values.size / max_points))
        pad = (-values.size) % factor
        padded = np.pad(values, (0, pad), mode="edge")
        values = padded.reshape(-1, factor).mean(axis=1)
        frame_rate = frame_rate / factor
    return FeatureSeries(
        units=units,
        frame_rate_hz=float(frame_rate),
        values=np.round(values, 6).tolist(),
        mean=float(stats.mean()),
        std=float(stats.std()),
        min=float(stats.min()),
        max=float(stats.max()),
    )


def _features_block(samples: np.ndarray, sr: int) -> tuple[np.ndarray, ...]:
    import librosa

    S = np.abs(librosa.stft(samples, n_fft=N_FFT, hop_length=HOP))
    return (
        librosa.feature.rms(S=S, frame_length=N_FFT)[0],
        librosa.feature.spectral_centroid(S=S, sr=sr)[0],
        librosa.feature.spectral_bandwidth(S=S, sr=sr)[0],
        librosa.feature.spectral_contrast(S=S, sr=sr).mean(axis=0),
        librosa.feature.spectral_flatness(S=S)[0],
        librosa.feature.zero_crossing_rate(samples, frame_length=N_FFT, hop_length=HOP)[0],
        librosa.onset.onset_strength(y=samples, sr=sr, hop_length=HOP),
    )


def frame_features(samples: np.ndarray, sr: int) -> AudioFeatures:
    frame_rate = sr / HOP
    rms, centroid, bandwidth, contrast, flatness, zcr, onset = blocks.map_frames(
        lambda y: _features_block(y, sr), samples, sr, HOP)

    rms_db = 20 * np.log10(np.maximum(rms, 1e-6))
    active = rms_db[rms_db > rms_db.max() - 60] if rms.size else np.array([-120.0])
    integrated = float(20 * np.log10(max(np.sqrt(blocks.mean_square(samples, sr)), 1e-6)))
    dynamic_range = float(np.percentile(active, 95) - np.percentile(active, 10)) if active.size else 0.0

    return AudioFeatures(
        rms_energy=_series(rms, frame_rate, "amplitude (linear RMS)"),
        spectral_centroid=_series(centroid, frame_rate, "Hz"),
        spectral_bandwidth=_series(bandwidth, frame_rate, "Hz"),
        spectral_contrast=_series(contrast, frame_rate, "dB"),
        spectral_flatness=_series(flatness, frame_rate, "ratio 0..1"),
        zero_crossing_rate=_series(zcr, frame_rate, "crossings per sample"),
        onset_strength=_series(onset, frame_rate, "relative"),
        integrated_rms_dbfs=round(integrated, 2),
        dynamic_range_db=round(dynamic_range, 2),
    )
