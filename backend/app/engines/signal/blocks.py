"""Bounded-memory processing of long recordings.

Frame-local analyses (STFT features, pYIN, HPSS, CQT, NMF) need memory in proportion to the
recording's length: an hour of audio is ~155 000 STFT frames, gigabytes as complex spectra.
These helpers run such an analysis over overlapping blocks and stitch the results, so peak
memory depends on the block size, not on the length of the recording.

Each block is padded on both sides with ``pad_s`` of real signal, and only its centre is
kept; the padding absorbs window edges, median filters and HMM warm-up. Block edges are
multiples of the hop, so frame ``k`` of the stitched result is frame ``k`` of the whole signal.

A recording shorter than one block (plus padding) is processed in one piece, exactly as an
unblocked call would.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import numpy as np

BLOCK_S = 60.0
PAD_S = 4.0


def _single(n: int, sr: int, block_s: float, pad_s: float) -> bool:
    return n <= (block_s + 2 * pad_s) * sr


def plan(n: int, sr: int, hop: int, block_s: float | None = None,
         pad_s: float | None = None) -> Iterator[tuple[int, int, int, int]]:
    """(first frame, end frame, first sample, end sample) per block; frames are centred (librosa)."""
    block_s, pad_s = block_s or BLOCK_S, PAD_S if pad_s is None else pad_s
    total = 1 + n // hop
    step = max(1, int(round(block_s * sr / hop)))
    pad = int(np.ceil(pad_s * sr / hop))
    for f0 in range(0, total, step):
        f1 = min(f0 + step, total)
        yield f0, f1, max(0, (f0 - pad) * hop), min(n, (f1 + pad) * hop)


def map_frames(fn: Callable[[np.ndarray], np.ndarray | tuple[np.ndarray, ...]], samples: np.ndarray, sr: int,
               hop: int, *, block_s: float | None = None, pad_s: float | None = None):
    """Apply a frame analysis (frames on the last axis; one array or a tuple) block by block."""
    block_s, pad_s = block_s or BLOCK_S, PAD_S if pad_s is None else pad_s
    if _single(samples.size, sr, block_s, pad_s):
        return fn(samples)
    parts: list[tuple[np.ndarray, ...]] = []
    single = False
    for f0, f1, s0, _s1 in plan(samples.size, sr, hop, block_s, pad_s):
        out = fn(samples[s0:_s1])
        single = not isinstance(out, tuple)
        outs = (out,) if single else out
        off = s0 // hop
        parts.append(tuple(o[..., f0 - off:f1 - off] for o in outs))
    joined = tuple(np.concatenate([p[i] for p in parts], axis=-1) for i in range(len(parts[0])))
    return joined[0] if single else joined


def map_samples(fn: Callable[[np.ndarray, int], np.ndarray], samples: np.ndarray, sr: int, hop: int, *,
                block_s: float | None = None, pad_s: float | None = None) -> np.ndarray:
    """Apply a signal → signal process block by block. ``fn(block, first_sample)``."""
    block_s, pad_s = block_s or BLOCK_S, PAD_S if pad_s is None else pad_s
    if _single(samples.size, sr, block_s, pad_s):
        return fn(samples, 0)
    out = np.empty(samples.size, dtype=np.float32)
    for f0, f1, s0, s1 in plan(samples.size, sr, hop, block_s, pad_s):
        y = fn(samples[s0:s1], s0)
        a, b = f0 * hop, min(samples.size, f1 * hop)
        out[a:b] = y[a - s0:b - s0]
    return out


def welch(samples: np.ndarray, sr: int, *, nperseg: int, nfft: int) -> tuple[np.ndarray, np.ndarray]:
    """Welch power spectrum ("spectrum" scaling) averaged block by block.

    scipy builds every overlapping segment at once (an hour at nfft 16384 is several GB);
    a Welch estimate is a mean over segments, so a segment-count-weighted mean of per-block
    estimates is the same estimate.
    """
    from scipy import signal as sps

    step = max(nperseg, int(BLOCK_S * sr) // nperseg * nperseg)
    if samples.size <= step + nperseg:
        return sps.welch(samples, fs=sr, window="hann", nperseg=nperseg, nfft=nfft, scaling="spectrum")
    total, weight, freqs = None, 0, None
    hop = nperseg // 2
    for a in range(0, samples.size, step):
        y = samples[a:a + step + nperseg - hop]  # overlap so no segment is lost at a block edge
        if y.size < nperseg:
            break
        freqs, p = sps.welch(y, fs=sr, window="hann", nperseg=nperseg, nfft=nfft, scaling="spectrum")
        k = 1 + (y.size - nperseg) // hop
        total = p * k if total is None else total + p * k
        weight += k
    return freqs, total / weight


def blocks(samples: np.ndarray, sr: int, *, block_s: float | None = None) -> Iterator[np.ndarray]:
    """Plain consecutive blocks, for reductions (sums, maxima) that need no overlap."""
    step = max(1, int((block_s or BLOCK_S) * sr))
    for a in range(0, max(samples.size, 1), step):
        yield samples[a:a + step]


def mean_square(samples: np.ndarray, sr: int = 22050) -> float:
    """Mean of x² accumulated in float64 block by block (no whole-signal float64 copy)."""
    if samples.size == 0:
        return 0.0
    total = 0.0
    for b in blocks(samples, sr):
        b = b.astype(np.float64)
        total += float(np.dot(b, b))
    return total / samples.size
