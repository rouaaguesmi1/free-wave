"""Audio decoding: file → (mono analysis signal, original properties)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.core.errors import UnsupportedMediaError


@dataclass(frozen=True)
class DecodedAudio:
    samples: np.ndarray  # mono float32 at `sample_rate`
    sample_rate: int
    original_sample_rate: int
    channels: int
    duration_s: float


def _read_any(path: Path) -> tuple[np.ndarray, int]:
    """Return (frames x channels float32, sample_rate)."""
    import soundfile as sf

    try:
        data, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return data, int(sr)
    except Exception as sf_error:  # libsndfile could not decode: try audioread/ffmpeg via librosa
        try:
            import librosa

            data, sr = librosa.load(str(path), sr=None, mono=False)
        except Exception:
            raise UnsupportedMediaError(
                f"Could not decode '{path.suffix}' audio. WAV, FLAC, OGG and MP3 are supported "
                "out of the box; other formats need FFmpeg installed."
            ) from sf_error
        data = np.atleast_2d(data).T.astype(np.float32)
        return data, int(sr)


def to_mono(frames: np.ndarray) -> np.ndarray:
    return frames.mean(axis=1) if frames.ndim == 2 else frames


def resample(signal: np.ndarray, sr_from: int, sr_to: int) -> np.ndarray:
    if sr_from == sr_to:
        return signal.astype(np.float32)
    import librosa

    return librosa.resample(signal.astype(np.float32), orig_sr=sr_from, target_sr=sr_to).astype(np.float32)


STREAM_BLOCK_S = 60.0
STREAM_PAD_S = 0.5  # resampling filters reach a few ms: half a second of overlap is ample


def mono_blocks(path: Path, sr_to: int | None, *, block_s: float | None = None,
                pad_s: float | None = None) -> Iterator[tuple[np.ndarray, int, int, int]]:
    """Mono blocks of a file, resampled to ``sr_to`` (None = the file's rate), with overlap.

    Yields ``(block, keep_from, keep_to, position)``: ``block[keep_from:keep_to]`` belongs at
    output sample ``position``; the rest is padding for the caller's filters. libsndfile
    formats are read block by block with seeks, so the full-rate multichannel signal is never
    in memory; other formats are decoded whole first.
    """
    import soundfile as sf

    block_s = block_s or STREAM_BLOCK_S
    pad_s = STREAM_PAD_S if pad_s is None else pad_s
    try:
        f = sf.SoundFile(str(path))
    except Exception:
        f = None
    if f is not None and f.seekable() and f.frames > 0:
        with f:
            n, sr = f.frames, int(f.samplerate)
            target = sr_to or sr
            ratio = target / sr
            step, pad = int(block_s * sr), int(pad_s * sr)
            for a in range(0, n, step):
                lo, hi = max(0, a - pad), min(n, a + step + pad)
                f.seek(lo)
                x = f.read(hi - lo, dtype="float32", always_2d=True)
                y = resample(np.nan_to_num(x.mean(axis=1)), sr, target)
                oa, ob = int(round(a * ratio)), int(round(min(a + step, n) * ratio))
                off = oa - int(round(lo * ratio))
                yield y, off, min(y.size, off + ob - oa), oa
        return
    if f is not None:
        f.close()
    frames, sr = _read_any(path)
    y_all = resample(np.nan_to_num(to_mono(frames)), sr, sr_to or sr)
    rate = sr_to or sr
    step, pad = int(block_s * rate), int(pad_s * rate)
    for a in range(0, y_all.size, step):
        lo, hi = max(0, a - pad), min(y_all.size, a + step + pad)
        yield y_all[lo:hi], a - lo, min(a + step, y_all.size) - lo, a


def _stream_mono(path: Path, sr_to: int | None) -> DecodedAudio | None:
    """Decode a long libsndfile-readable file block by block (see :func:`mono_blocks`)."""
    import soundfile as sf

    try:
        info = sf.info(str(path))
    except Exception:
        return None
    n, sr = int(info.frames), int(info.samplerate)
    if n <= 0 or n <= (STREAM_BLOCK_S + 2 * STREAM_PAD_S) * sr:
        return None
    target = sr_to or sr
    out = np.zeros(int(round(n * target / sr)), dtype=np.float32)
    for y, a, b, pos in mono_blocks(path, sr_to):
        piece = y[a:b][: max(0, out.size - pos)]
        out[pos:pos + piece.size] = piece
    return DecodedAudio(samples=out, sample_rate=target, original_sample_rate=sr, channels=int(info.channels),
                        duration_s=float(n / sr))


def decode_file(path: Path, analysis_sr: int) -> DecodedAudio:
    streamed = _stream_mono(path, analysis_sr)
    if streamed is not None:
        return streamed
    frames, sr = _read_any(path)
    if frames.size == 0:
        raise UnsupportedMediaError("The audio file contains no samples.")
    if not np.all(np.isfinite(frames)):
        frames = np.nan_to_num(frames)
    mono = to_mono(frames)
    return DecodedAudio(
        samples=resample(mono, sr, analysis_sr),
        sample_rate=analysis_sr,
        original_sample_rate=sr,
        channels=int(frames.shape[1]),
        duration_s=float(frames.shape[0] / sr),
    )


def decode_original_mono(path: Path) -> tuple[np.ndarray, int]:
    """Mono signal at the file's own sample rate (used for high-quality separation)."""
    streamed = _stream_mono(path, None)
    if streamed is not None:
        return streamed.samples, streamed.original_sample_rate
    frames, sr = _read_any(path)
    return to_mono(frames).astype(np.float32), sr
