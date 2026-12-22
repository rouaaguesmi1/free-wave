"""Accompaniment notes: multi-pitch estimation under the melody.

The melody is transcribed by pYIN (one pitch at a time, very accurate). Everything else
(pads, chords, bass) is read here, from the recording with that melody notched out
(:func:`theory.remove_melody`):

1. **Semitone spectrum.** A constant-Q transform with 3 bins per semitone from E1, max-pooled
   to one value per semitone, so slight detuning does not split energy between notes.
2. **Harmonic templates.** Each candidate pitch (E1–C7) is a fixed comb: its first 10
   harmonics with amplitudes falling as 1/h. A spectrum is explained as a non-negative mix
   of these combs (NMF with fixed templates, KL divergence, multiplicative updates). Unlike
   picking peaks, the mix explains a note's upper harmonics with the note itself, so C3's
   second harmonic does not become a C4.
3. **Note tracking.** Activations above a relative threshold, with hysteresis, become notes;
   short blips are dropped, re-attacks of a held pitch split it, and each start moves to the
   nearest detected attack (low notes need long windows, which smear their onsets).
4. **Clean-up.** Frames where the accompaniment is quiet next to the whole recording are
   skipped (a solo line leaves only residue), notes that duplicate the melody are removed, and
   a weak note an octave or twelfth above a strong simultaneous note is treated as an overtone,
   and a short note inside the analysis window around a melody note change is that change smeared.

This is a signal-processing transcription, not a trained model: it is reliable for clear
harmonic accompaniment (pads, piano chords, bass lines) and degrades in dense, reverberant mixes.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import median_filter

from app.engines.pitch.notes import midi_to_frequency, midi_to_name
from app.engines.signal import blocks
from app.engines.transcription.theory import HOP, rms
from app.engines.transcription.timeline import NoteIndex, between, nearest
from app.schemas.usr import NoteEvent

LOWEST = 28  # E1, a bass guitar's lowest string
HIGHEST = 96  # C7: candidate pitches
OCTAVES = 8  # spectrum E1…D#9 (capped below Nyquist) holds the candidates' harmonics
BINS_PER_SEMITONE = 3
HARMONICS = 10
ITERATIONS = 60
ON = 0.22  # activation, relative to the loudest accompaniment frame, that starts a note
OFF = 0.12  # … and that keeps it sounding
MIN_NOTE_S = 0.15
RELEASE_S = 0.25  # a melody note rings on this long after pYIN moves on
TRANSITION_S = 0.2  # remove_melody's 4096-sample window (0.19 s at 22 kHz) holds both notes of a change
ACCOMPANIMENT_GATE = 0.125  # accompaniment RMS below this × full RMS is residue, not a part


def _semitone_spectrum(samples: np.ndarray, sr: int) -> np.ndarray:
    import librosa

    top = midi_to_frequency(LOWEST + 12 * OCTAVES)
    octaves = OCTAVES if top < sr / 2 * 0.95 else int(np.floor(np.log2(sr / 2 * 0.95 / midi_to_frequency(LOWEST))))
    # Start a third of a semitone low, so bin 3k+1 sits on semitone k and 3k, 3k+2 on either side.
    fmin = midi_to_frequency(LOWEST - 1 / BINS_PER_SEMITONE)
    cqt = np.abs(librosa.cqt(samples, sr=sr, hop_length=HOP, fmin=fmin,
                             n_bins=12 * octaves * BINS_PER_SEMITONE, bins_per_octave=12 * BINS_PER_SEMITONE))
    return cqt.reshape(12 * octaves, BINS_PER_SEMITONE, -1).max(axis=1)


def _templates(n_rows: int) -> np.ndarray:
    pitches = np.arange(LOWEST, HIGHEST + 1)
    w = np.zeros((n_rows, pitches.size))
    for j, p in enumerate(pitches):
        for h in range(1, HARMONICS + 1):
            row = p - LOWEST + int(round(12 * np.log2(h)))
            if row < n_rows:
                w[row, j] += 1.0 / h
    return w / w.sum(axis=0, keepdims=True)


def _activations(v: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Non-negative H minimising KL(V ‖ WH) with W fixed."""
    eps = 1e-12
    h = np.full((w.shape[1], v.shape[1]), float(v.mean()) + eps)
    norm = w.sum(axis=0)[:, None] + eps
    for _ in range(ITERATIONS):
        h *= (w.T @ (v / (w @ h + eps))) / norm
    return h


def accompaniment_notes(accompaniment: np.ndarray, full: np.ndarray, sr: int, melody: list[NoteEvent], *,
                        a4_hz: float = 440.0, onset_frames: np.ndarray | None = None) -> list[NoteEvent]:
    if accompaniment.size < sr // 4:
        return []
    templates: dict[int, np.ndarray] = {}

    def activations(y: np.ndarray) -> np.ndarray:
        v = _semitone_spectrum(y, sr)
        w = templates.setdefault(v.shape[0], _templates(v.shape[0]))
        return _activations(v, w)

    act = blocks.map_frames(activations, accompaniment, sr, HOP)  # pitches × frames; frames are independent
    n = act.shape[1]
    acc_rms, full_rms = rms(accompaniment, sr)[:n], rms(full, sr)[:n]
    k = min(n, acc_rms.size, full_rms.size)
    gate = np.zeros(n, dtype=bool)
    gate[:k] = acc_rms[:k] >= ACCOMPANIMENT_GATE * np.maximum(full_rms[:k], 1e-9)
    act[:, ~gate] = 0.0
    if not act.any():
        return []

    act = median_filter(act, size=(1, 5), mode="nearest")
    # Scale: a high percentile of each frame's strongest activation, so one loud hit doesn't
    # mute the rest of the piece.
    peaks = act.max(axis=0)
    ref = float(np.percentile(peaks[peaks > 0], 95))
    rel = act / max(ref, 1e-12)
    # A note must also stand out in its own frame: a quiet pitch beside a loud chord is leakage.
    frame_rel = act / np.maximum(peaks[None, :], 1e-12)
    # … and be a peak along the pitch axis: the slope beside a note is not a second note.
    padded = np.pad(act, ((1, 1), (0, 0)))
    local_max = (act >= padded[:-2]) & (act >= padded[2:])

    rate = sr / HOP
    min_frames = max(2, int(round(MIN_NOTE_S * rate)))
    onsets = sorted(int(o) for o in (onset_frames if onset_frames is not None else []))
    notes: list[NoteEvent] = []
    for j in range(act.shape[0]):
        a = rel[j]
        on = (a >= ON) & (frame_rel[j] >= 0.25) & local_max[j]
        if not on.any():
            continue
        sounding = np.zeros(n, dtype=bool)
        active = False
        for t in range(n):  # hysteresis
            active = on[t] or (active and a[t] >= OFF)
            sounding[t] = active
        for s, e in _runs(sounding):
            cuts = [s] + [o for o in between(onsets, s + min_frames, e - min_frames) if _reattack(a, o)] + [e]
            for x, y in zip(cuts[:-1], cuts[1:]):
                if y - x >= min_frames:
                    notes.append(_note(LOWEST + j, x, y, a, frame_rel[j], rate, a4_hz))

    notes = _to_onsets(notes, [o / rate for o in onsets])
    notes = _drop_overtones(notes)
    changes = sorted({round(m.start_s, 3) for m in melody} | {round(m.end_s, 3) for m in melody})
    melody_index = NoteIndex(melody)
    notes = [nt for nt in notes if not _duplicates_melody(nt, melody_index) and not _at_transition(nt, changes)]
    return sorted(notes, key=lambda nt: (nt.start_s, nt.midi))


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    padded = np.concatenate([[False], mask, [False]]).astype(np.int8)
    d = np.diff(padded)
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def _reattack(a: np.ndarray, onset: int) -> bool:
    before = a[max(0, onset - 3):onset + 1].min()
    after = a[onset + 1:onset + 5]
    return after.size > 0 and float(after.max()) > 1.5 * float(before) + 1e-9


def _note(midi: int, s: int, e: int, a: np.ndarray, frame_rel: np.ndarray, rate: float, a4_hz: float) -> NoteEvent:
    strength = float(np.clip(np.percentile(a[s:e], 75), 0.0, 1.0))
    confidence = float(np.clip(0.4 + 0.6 * np.mean(frame_rel[s:e]), 0.0, 1.0))
    return NoteEvent(
        start_s=round(s / rate, 4), end_s=round(e / rate, 4), midi=midi, name=midi_to_name(midi),
        frequency_hz=round(midi_to_frequency(midi, a4_hz), 3),
        velocity=int(np.clip(30 + 80 * strength, 1, 127)), confidence=round(confidence, 3),
        voice="accompaniment",
    )


def _to_onsets(notes: list[NoteEvent], onsets_s: list[float], reach_s: float = 0.2) -> list[NoteEvent]:
    """Low notes need long analysis windows, which smear their start by up to a window either
    way: move each start to the nearest detected attack."""
    out = []
    for nt in notes:
        o = nearest(onsets_s, nt.start_s)
        start = o if o is not None and abs(o - nt.start_s) <= reach_s and o < nt.end_s - MIN_NOTE_S else nt.start_s
        out.append(nt.model_copy(update={"start_s": round(start, 4)}))
    return out


def _overlap(a: NoteEvent, b: NoteEvent) -> float:
    return max(0.0, min(a.end_s, b.end_s) - max(a.start_s, b.start_s))


def _drop_overtones(notes: list[NoteEvent]) -> list[NoteEvent]:
    """A weak note 12, 19 or 24 semitones above a stronger, overlapping one is its overtone."""
    keep = []
    index = NoteIndex(notes)
    for nt in notes:
        dur = nt.end_s - nt.start_s
        overtone = any(
            nt.midi - o.midi in (12, 19, 24) and o.velocity >= 1.4 * nt.velocity and _overlap(nt, o) >= 0.6 * dur
            for o in index.overlapping(nt.start_s, nt.end_s)
        )
        if not overtone:
            keep.append(nt)
    return keep


def _at_transition(nt: NoteEvent, changes: list[float]) -> bool:
    """A short note inside the window around a melody note change is the change smeared, not a part."""
    return len(between(changes, nt.end_s - TRANSITION_S, nt.start_s + TRANSITION_S)) > 0


def _duplicates_melody(nt: NoteEvent, melody: NoteIndex) -> bool:
    """The melody (or its octave) leaking through the notch, including its release tail."""
    dur = nt.end_s - nt.start_s
    covered = sum(
        max(0.0, min(nt.end_s, m.end_s + RELEASE_S) - max(nt.start_s, m.start_s - 0.05))
        for m in melody.overlapping(nt.start_s - RELEASE_S, nt.end_s + 0.05)
        if m.midi % 12 == nt.midi % 12 and abs(m.midi - nt.midi) <= 12
    )
    return covered >= 0.5 * dur
