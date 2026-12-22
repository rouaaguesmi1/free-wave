"""Monophonic transcription: f0 track → note events.

Algorithm
---------
1. f0 → fractional MIDI for voiced frames (voiced probability ≥ ``min_prob``).
2. Within each voiced run, smooth with a median filter, then round to the nearest semitone
   and apply a mode filter. This removes vibrato and pitch jitter at note boundaries.
3. Runs of equal semitone become candidate notes. A note is split again wherever an onset
   falls inside it, so repeated notes of the same pitch are kept apart.
4. Notes shorter than ``min_duration_s`` are dropped. Velocity comes from segment RMS, and
   confidence from voicing probability and pitch stability.
5. In a mix, pYIN only commits to a pitch once the note dominates, tens of milliseconds after
   the attack. A note's start moves back to the onset just before it (at most ``attack_s``,
   never into the previous note), so the score lands on the beat.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import median_filter

from app.engines.pitch.notes import midi_to_frequency, midi_to_name
from app.engines.pitch.pyin import HOP, RawF0
from app.engines.transcription.timeline import between
from app.schemas.usr import NoteEvent


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """[start, end) index pairs of consecutive True values."""
    if not mask.any():
        return []
    padded = np.concatenate([[False], mask, [False]]).astype(np.int8)
    diff = np.diff(padded)
    return list(zip(np.flatnonzero(diff == 1), np.flatnonzero(diff == -1)))


def _mode_filter(values: np.ndarray, width: int) -> np.ndarray:
    if values.size < width:
        return values
    out = values.copy()
    half = width // 2
    for i in range(values.size):
        window = values[max(0, i - half) : i + half + 1]
        vals, counts = np.unique(window, return_counts=True)
        out[i] = vals[np.argmax(counts)]
    return out


def segment_notes(raw: RawF0, samples: np.ndarray, sr: int, *, a4_hz: float = 440.0,
                  min_prob: float = 0.25, min_duration_s: float = 0.06,
                  onset_frames: np.ndarray | None = None, attack_s: float = 0.2) -> list[NoteEvent]:
    f0, prob, rate = raw.f0, raw.voiced_prob, raw.frame_rate
    voiced = np.isfinite(f0) & (prob >= min_prob)
    midi_f = np.full(f0.shape, np.nan)
    midi_f[voiced] = 69.0 + 12.0 * np.log2(f0[voiced] / a4_hz)

    semis = np.full(f0.shape, -1, dtype=int)
    for s, e in _runs(voiced):
        run = midi_f[s:e]
        if run.size >= 3:
            run = median_filter(run, size=min(5, run.size | 1), mode="nearest")
        semis[s:e] = _mode_filter(np.round(run).astype(int), 5)

    frame_rms = _frame_rms(samples, f0.size)
    min_frames = max(2, int(round(min_duration_s * rate)))
    # Onset detectors often fire twice around one attack (the analysis window first touches the new
    # note, then centres on it). Collapse onsets closer than 100 ms, and split a note only at onsets
    # well inside it: a split near the edge would cut off an attack or a release, not a re-articulation.
    edge = max(min_frames, int(round(0.1 * rate)))
    onsets: list[int] = []
    for o in sorted(int(x) for x in (onset_frames if onset_frames is not None else [])):
        if not onsets or o - onsets[-1] >= edge:
            onsets.append(o)

    notes: list[NoteEvent] = []
    i = 0
    n = semis.size
    while i < n:
        if semis[i] < 0:
            i += 1
            continue
        j = i + 1
        while j < n and semis[j] == semis[i]:
            j += 1
        cuts = [i] + [o for o in between(onsets, i + edge, j - edge) if _reattack(frame_rms, o)] + [j]
        for a, b in zip(cuts[:-1], cuts[1:]):
            if b - a >= min_frames:
                notes.append(_make_note(a, b, int(semis[i]), midi_f, prob, frame_rms, rate, a4_hz))
        i = j
    return _to_attacks(notes, [o / rate for o in onsets], attack_s)


def _to_attacks(notes: list[NoteEvent], onsets_s: list[float], reach_s: float) -> list[NoteEvent]:
    out: list[NoteEvent] = []
    for n in notes:
        floor = out[-1].end_s if out else 0.0
        before = between(onsets_s, max(floor, n.start_s - reach_s), n.start_s, include_hi=False)
        out.append(n.model_copy(update={"start_s": round(before[-1], 4)}) if before else n)
    return out


def _reattack(rms: np.ndarray, onset: int) -> bool:
    """True when energy climbs > 2 dB out of a dip at the onset: a new attack, not vibrato or a decay."""
    lo = max(0, onset - 2)
    window = rms[lo : onset + 2]
    if window.size == 0:
        return False
    dip_i = lo + int(np.argmin(window))
    after = rms[dip_i + 1 : dip_i + 5]  # the rise must come *after* the dip (a decay never rises)
    return after.size > 0 and float(after.max()) > 1.26 * float(rms[dip_i]) + 1e-6


def _frame_rms(samples: np.ndarray, n_frames: int) -> np.ndarray:
    # Frames centred like librosa (center=True): frame k covers samples around k * HOP.
    out = np.zeros(n_frames)
    for k in range(n_frames):
        a = max(0, k * HOP - HOP)
        chunk = samples[a : k * HOP + HOP]
        out[k] = np.sqrt(np.mean(chunk.astype(np.float64) ** 2)) if chunk.size else 0.0
    return out


def _make_note(s: int, e: int, semi: int, midi_f: np.ndarray, prob: np.ndarray, rms: np.ndarray,
               rate: float, a4_hz: float) -> NoteEvent:
    cents = (midi_f[s:e] - semi) * 100.0
    cents = cents[np.isfinite(cents)]
    stability = float(np.clip(1.0 - (np.std(cents) / 50.0 if cents.size else 1.0), 0.0, 1.0))
    confidence = float(np.clip(np.mean(prob[s:e]) * (0.5 + 0.5 * stability), 0.0, 1.0))
    level_db = 20 * np.log10(max(float(rms[s:e].max()), 1e-6))
    velocity = int(np.clip(np.interp(level_db, [-60.0, 0.0], [16, 127]), 1, 127))
    clamped = int(np.clip(semi, 0, 127))
    return NoteEvent(
        start_s=round(s / rate, 4),
        end_s=round(e / rate, 4),
        midi=clamped,
        name=midi_to_name(clamped),
        frequency_hz=round(midi_to_frequency(clamped, a4_hz), 3),
        velocity=velocity,
        confidence=round(confidence, 3),
        cents_offset=round(float(np.median(cents)) if cents.size else 0.0, 1),
    )


def tuning_deviation_cents(raw: RawF0, a4_hz: float = 440.0) -> float | None:
    voiced = np.isfinite(raw.f0) & (raw.voiced_prob >= 0.5)
    if voiced.sum() < 10:
        return None
    m = 69.0 + 12.0 * np.log2(raw.f0[voiced] / a4_hz)
    return round(float(np.median((m - np.round(m)) * 100.0)), 1)
