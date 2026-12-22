"""Fundamental-frequency estimation (pYIN) and harmonic analysis.

pYIN is a probabilistic, *monophonic* pitch tracker: it reports at most one f0 per frame.
For chords or multi-instrument mixes it follows the most salient voice, or reports
unvoiced. The UI states this limitation (README §12: a peak is not a note).
CREPE can be plugged in later as an alternative ``method``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.schemas.usr import F0Track, Harmonic

HOP = 512
FRAME = 2048
FMIN = 65.41  # C2
FMAX = 2093.0  # C7
MAX_TRANSPORT_POINTS = 4000


@dataclass
class RawF0:
    f0: np.ndarray  # Hz, NaN where unvoiced
    voiced_prob: np.ndarray
    frame_rate: float


def raw_f0(samples: np.ndarray, sr: int) -> RawF0:
    import librosa

    from app.engines.signal import blocks

    if samples.size < FRAME:
        samples = np.pad(samples, (0, FRAME - samples.size))

    def track(y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        f0, _voiced, prob = librosa.pyin(y, fmin=FMIN, fmax=FMAX, sr=sr, frame_length=FRAME, hop_length=HOP,
                                         fill_na=np.nan)
        return f0, prob

    # Long recordings: overlapping blocks (the Viterbi path settles well inside the padding).
    f0, prob = blocks.map_frames(track, samples, sr, HOP)
    return RawF0(f0=f0.astype(np.float64), voiced_prob=np.nan_to_num(prob), frame_rate=sr / HOP)


def to_track(raw: RawF0) -> F0Track:
    f0, prob, rate = raw.f0, raw.voiced_prob, raw.frame_rate
    voiced = np.isfinite(f0)
    median = float(np.median(f0[voiced])) if voiced.any() else None
    if f0.size > MAX_TRANSPORT_POINTS:
        factor = int(np.ceil(f0.size / MAX_TRANSPORT_POINTS))
        pad = (-f0.size) % factor
        f0b = np.pad(f0, (0, pad), constant_values=np.nan).reshape(-1, factor)
        pb = np.pad(prob, (0, pad)).reshape(-1, factor)
        with np.errstate(all="ignore"):
            import warnings

            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                f0 = np.nanmedian(f0b, axis=1)
        prob = pb.mean(axis=1)
        rate = rate / factor
    return F0Track(
        method="pyin",
        frame_rate_hz=float(rate),
        values_hz=[round(float(v), 3) if np.isfinite(v) else None for v in f0],
        confidence=np.round(prob, 4).tolist(),
        voiced_fraction=float(voiced.mean()) if voiced.size else 0.0,
        median_hz=round(median, 3) if median else None,
    )


def estimate_f0(samples: np.ndarray, sr: int) -> tuple[F0Track, RawF0]:
    raw = raw_f0(samples, sr)
    return to_track(raw), raw


def harmonic_series(samples: np.ndarray, sr: int, f0_hz: float | None, count: int = 12) -> list[Harmonic]:
    """Measure harmonics k·f0 in the averaged spectrum (search window ±3 %)."""
    if not f0_hz or samples.size < 256:
        return []
    nperseg = int(min(8192, 2 ** np.floor(np.log2(samples.size))))
    from app.engines.signal import blocks

    freqs, power = blocks.welch(samples, sr, nperseg=nperseg, nfft=max(16384, nperseg))
    db = 10 * np.log10(np.maximum(power * 2, 1e-12))
    out: list[Harmonic] = []
    ref_db = None
    for k in range(1, count + 1):
        target = k * f0_hz
        if target * 1.03 >= sr / 2:
            break
        lo, hi = np.searchsorted(freqs, [target * 0.97, target * 1.03])
        if hi <= lo:
            continue
        i = lo + int(np.argmax(db[lo:hi]))
        if ref_db is None:
            ref_db = db[i]
        out.append(Harmonic(number=k, frequency_hz=round(float(freqs[i]), 2),
                            expected_frequency_hz=round(target, 2),
                            relative_db=round(float(db[i] - ref_db), 2)))
    return out
