"""Tempo, key and chord estimation from audio.

* Tempo/beats: librosa's dynamic-programming beat tracker on onset strength.
* Key: Krumhansl–Kessler profile correlation with the average chroma vector (24 keys).
* Chords: template matching of beat-synchronous chroma against triad/seventh templates.

All three are *estimates*: each result carries a confidence derived from how clearly the
winner beats its alternatives.
"""

from __future__ import annotations

import numpy as np

from app.engines.pitch.notes import FLAT_NAMES, SHARP_NAMES
from app.engines.signal import blocks
from app.schemas.usr import ChordEvent, KeyEstimate, TempoEstimate

HOP = 512

KK_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

# Keys conventionally written with flats (by tonic pitch class).
FLAT_MAJOR_TONICS = {5, 10, 3, 8, 1, 6}  # F Bb Eb Ab Db Gb
FLAT_MINOR_TONICS = {2, 7, 0, 5, 10, 3}  # D G C F Bb Eb minor

CHORD_TEMPLATES: dict[str, tuple[list[int], float]] = {
    # quality: (intervals from root, prior weight: favour simple triads on ties)
    "": ([0, 4, 7], 1.0),
    "m": ([0, 3, 7], 1.0),
    "7": ([0, 4, 7, 10], 0.94),
    "maj7": ([0, 4, 7, 11], 0.92),
    "m7": ([0, 3, 7, 10], 0.94),
    "dim": ([0, 3, 6], 0.9),
    "aug": ([0, 4, 8], 0.85),
    "sus4": ([0, 5, 7], 0.88),
}


def tonic_name(pc: int, mode: str) -> str:
    flats = pc in (FLAT_MAJOR_TONICS if mode == "major" else FLAT_MINOR_TONICS)
    return (FLAT_NAMES if flats else SHARP_NAMES)[pc]


def chroma(samples: np.ndarray, sr: int) -> np.ndarray:
    import librosa

    return blocks.map_frames(lambda y: librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=HOP), samples, sr, HOP)


def rms(samples: np.ndarray, sr: int, frame_length: int = 2048) -> np.ndarray:
    """Frame RMS (centred frames at HOP), block by block."""
    import librosa

    return blocks.map_frames(lambda y: librosa.feature.rms(y=y, frame_length=frame_length, hop_length=HOP)[0],
                             samples, sr, HOP)


def onset_envelope(samples: np.ndarray, sr: int) -> np.ndarray:
    import librosa

    return blocks.map_frames(lambda y: librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP), samples, sr, HOP)


def remove_melody(samples: np.ndarray, sr: int, f0: np.ndarray, f0_rate: float,
                  n_fft: int = 4096, width_cents: float = 40.0) -> np.ndarray:
    """Block-by-block :func:`_remove_melody` (f0 frames share the analysis hop)."""
    f0 = np.asarray(f0, dtype=float)

    def one(y: np.ndarray, first: int) -> np.ndarray:
        k = int(round(first / sr * f0_rate))
        return _remove_melody(y, sr, f0[k:k + int(np.ceil(y.size / sr * f0_rate)) + 2], f0_rate, n_fft, width_cents)

    return blocks.map_samples(one, samples, sr, HOP)


def _remove_melody(samples: np.ndarray, sr: int, f0: np.ndarray, f0_rate: float,
                   n_fft: int = 4096, width_cents: float = 40.0) -> np.ndarray:
    """The recording with its tracked melody (f0 and its harmonics) notched out of the spectrum.

    Harmony is the accompaniment: a loud melody otherwise dominates every beat's chroma and
    hides the chord underneath. A solo line leaves (almost) nothing behind, which is the
    honest answer for "what chord is this?".
    """
    import librosa

    # pYIN drops out for a few frames at attacks and releases while the note still rings:
    # carry the nearest voiced pitch ~60 ms into those edges.
    f0 = np.asarray(f0, dtype=float).copy()
    reach = max(1, int(round(0.06 * f0_rate)))
    known = np.isfinite(f0) & (f0 > 0)
    if known.any() and not known.all():
        idx = np.arange(f0.size)
        last = np.maximum.accumulate(np.where(known, idx, -10**9))
        nxt = np.minimum.accumulate(np.where(known, idx, 10**9)[::-1])[::-1]
        fill_prev = ~known & (idx - last <= reach)
        fill_next = ~known & ~fill_prev & (nxt - idx <= reach)
        f0[fill_prev] = f0[last[fill_prev]]
        f0[fill_next] = f0[nxt[fill_next]]
    spec = librosa.stft(samples, n_fft=n_fft, hop_length=HOP)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    frame_t = np.arange(spec.shape[1]) * HOP / sr
    track = f0[np.clip(np.round(frame_t * f0_rate).astype(int), 0, max(f0.size - 1, 0))] if f0.size else \
        np.full(spec.shape[1], np.nan)
    voiced = np.flatnonzero(np.isfinite(track) & (track > 0))
    # Only notch a pitch that actually sounds. A chord can make pYIN report its virtual
    # fundamental (C3+E3+G3 → C2) with no energy there; notching that would erase the chord.
    mag = np.abs(spec)
    bin_hz = sr / n_fft
    centre = np.clip(np.round(track[voiced] / bin_hz).astype(int), 2, freqs.size - 3)
    at_f0 = np.max(np.stack([mag[centre + d, voiced] for d in range(-2, 3)]), axis=0)
    voiced = voiced[at_f0 >= 0.1 * mag[:, voiced].max(axis=0)]  # within 20 dB of the strongest bin
    min_half = 2.0 * sr / n_fft  # never narrower than ±2 bins (window main lobe)
    ratio = 2 ** (width_cents / 1200) - 1
    for start in range(0, voiced.size, 1024):  # chunked: bins × frames stays small
        cols = voiced[start:start + 1024]
        f = track[cols][None, :]
        h = freqs[:, None] / f
        k = np.round(h)
        dist = np.abs(h - k) * f  # Hz from the nearest harmonic
        notch = (k >= 1) & (dist <= np.maximum(min_half, k * f * ratio))
        spec[:, cols] = np.where(notch, 0, spec[:, cols])
    return librosa.istft(spec, hop_length=HOP, n_fft=n_fft, length=samples.size)


TEMPO_AC_S = 8.0  # librosa's default autocorrelation window for the global tempo


def mean_tempogram(env: np.ndarray, sr: int) -> np.ndarray:
    """Time-averaged tempogram of an onset envelope, block by block.

    librosa builds the whole tempogram (and its FFT) before averaging it: for an hour of audio
    that is several GB. Each column depends only on the window around it, so blocks padded by
    more than half a window give exactly the same columns.
    """
    import librosa

    rate = sr / HOP
    win = int(librosa.time_to_frames(TEMPO_AC_S, sr=sr, hop_length=HOP).item())
    pad_s = (win // 2 + 1) / rate
    total, count = np.zeros(win), 0
    for f0, f1, s0, s1 in blocks.plan(env.size, rate, 1, pad_s=pad_s):
        tg = librosa.feature.tempogram(onset_envelope=env[s0:s1], sr=sr, hop_length=HOP, win_length=win)
        cols = tg[:, f0 - s0:f1 - s0]
        total += cols.sum(axis=1, dtype=np.float64)
        count += cols.shape[1]
    return (total / max(count, 1))[:, None]


SLOW_BPM = 66.0  # below this, check whether the tracker locked onto the bar instead of the beat


def _faster_beat(onset_env: np.ndarray, sr: int, bpm: float, note_onsets_s: list[float] | None = None) -> float | None:
    """A tempo 2 or 3 times faster when the tracked one is really the bar (or half bar).

    A strong bass note on every downbeat can make the bar the loudest periodicity, so a 6/8 at
    80 BPM reads as 40 and a 4/4 at 100 as 50. When the beat is that slow but the onsets come
    at least twice per beat, the multiple the tempogram supports more is taken. Soft attacks
    (a flute, a bowed string) barely show in the onset envelope, so the transcribed note starts
    count as onsets too.
    """
    import librosa

    if not 0 < bpm < SLOW_BPM:
        return None
    onsets = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, hop_length=HOP, units="time")
    if note_onsets_s:
        onsets = np.sort(np.concatenate([onsets, note_onsets_s]))
        onsets = onsets[np.concatenate([[True], np.diff(onsets) > 0.05])]
    if onsets.size < 8 or np.median(np.diff(onsets)) > 0.5 * 60.0 / bpm:
        return None
    strength = mean_tempogram(onset_env, sr)[:, 0]
    freqs = librosa.tempo_frequencies(strength.size, sr=sr, hop_length=HOP)

    def near(target: float) -> float:
        band = (freqs > target * 0.96) & (freqs < target * 1.04)
        return float(strength[band].max()) if band.any() else 0.0

    k = max((2, 3), key=lambda k: near(k * bpm))
    return k * bpm


def estimate_tempo(samples: np.ndarray, sr: int, onset_env: np.ndarray | None = None,
                   note_onsets_s: list[float] | None = None) -> tuple[TempoEstimate | None, list[float]]:
    import librosa

    if samples.size < sr * 2:  # under 2 s there is no meaningful pulse
        return None, []
    if onset_env is None:
        onset_env = onset_envelope(samples, sr)
    bpm_hint = None
    if onset_env.size > (blocks.BLOCK_S + 2 * TEMPO_AC_S) * sr / HOP and onset_env.any():
        bpm_hint = librosa.feature.tempo(tg=mean_tempogram(onset_env, sr), sr=sr, hop_length=HOP, aggregate=None)
    tempo, beats = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, hop_length=HOP, bpm=bpm_hint)
    bpm = float(np.atleast_1d(tempo)[0])
    faster = _faster_beat(onset_env, sr, bpm, note_onsets_s)
    if faster:
        tempo, beats = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, hop_length=HOP, bpm=faster)
        bpm = float(np.atleast_1d(tempo)[0])
    beat_times = librosa.frames_to_time(beats, sr=sr, hop_length=HOP)
    if bpm <= 0 or beat_times.size < 4:
        return None, beat_times.round(4).tolist()
    # The autocorrelation tempo is quantised to whole frames (120 BPM reads as 123.05 at this hop);
    # the beat times follow the actual onsets, so a line through them gives the true period.
    period = 60.0 / bpm
    index = np.concatenate([[0], np.cumsum(np.maximum(1, np.round(np.diff(beat_times) / period)))])
    refined = 60.0 / float(np.polyfit(index, beat_times, 1)[0])
    if abs(refined - bpm) / bpm < 0.06:
        bpm = refined
    ibi = np.diff(beat_times)
    regularity = float(np.clip(1.0 - np.std(ibi) / max(np.mean(ibi), 1e-6) * 4, 0.0, 1.0))
    pulse = float(np.clip(onset_env.std() / (onset_env.mean() + 1e-6) / 2.0, 0.0, 1.0))
    confidence = round(0.6 * regularity + 0.4 * pulse, 3)
    return TempoEstimate(bpm=round(bpm, 2), confidence=confidence), beat_times.round(4).tolist()


def estimate_key(chroma_matrix: np.ndarray, frame_energy: np.ndarray | None = None) -> KeyEstimate | None:
    if chroma_matrix.size == 0:
        return None
    weights = frame_energy if frame_energy is not None and frame_energy.size == chroma_matrix.shape[1] else None
    profile = np.average(chroma_matrix, axis=1, weights=weights) if weights is not None and weights.sum() > 0 \
        else chroma_matrix.mean(axis=1)
    if profile.std() < 1e-3:  # flat chroma (noise / silence / pure percussion)
        return None
    if int((profile >= 0.3 * profile.max()).sum()) < 3:  # one or two pitch classes cannot define a key
        return None
    scores: list[tuple[float, int, str]] = []
    for pc in range(12):
        for mode, template in (("major", KK_MAJOR), ("minor", KK_MINOR)):
            r = float(np.corrcoef(profile, np.roll(template, pc))[0, 1])
            scores.append((r, pc, mode))
    scores.sort(reverse=True)
    best_r, pc, mode = scores[0]
    margin = best_r - scores[1][0]
    confidence = float(np.clip(0.6 * max(best_r, 0) + 3.0 * margin, 0.0, 1.0))
    tonic = tonic_name(pc, mode)
    return KeyEstimate(
        tonic=tonic, mode=mode, label=f"{tonic} {mode}", confidence=round(confidence, 3),
        correlation=round(best_r, 4),
        alternatives=[{"label": f"{tonic_name(p, m)} {m}", "correlation": round(r, 4)} for r, p, m in scores[1:4]],
    )


def _templates() -> list[tuple[str, int, str, np.ndarray, float]]:
    out = []
    for root in range(12):
        for quality, (intervals, prior) in CHORD_TEMPLATES.items():
            vec = np.zeros(12)
            vec[[(root + i) % 12 for i in intervals]] = 1.0
            out.append((SHARP_NAMES[root] + quality, root, quality or "maj", vec / np.linalg.norm(vec), prior))
    return out


def estimate_chords(chroma_matrix: np.ndarray, sr: int, beats_s: list[float], duration_s: float,
                    rms: np.ndarray | None = None, flats: bool = False,
                    accompaniment: tuple[np.ndarray, np.ndarray] | None = None) -> list[ChordEvent]:
    """Label each beat (or each 0.5 s window when there are no beats) with the best template.

    `accompaniment` is (chroma, rms) of the recording with the melody removed. When given,
    chords are read mainly from it; a beat where it is near silent holds a single line, not a chord.
    """
    n_frames = chroma_matrix.shape[1]
    if n_frames == 0:
        return []
    frame_rate = sr / HOP
    bounds_s = [0.0] + [b for b in beats_s if 0 < b < duration_s] + [duration_s]
    if len(bounds_s) < 4:
        bounds_s = list(np.arange(0.0, duration_s, 0.5)) + [duration_s]
    if len(bounds_s) > 2 and bounds_s[-1] - bounds_s[-2] < 0.25:  # a sliver at the end joins its neighbour
        del bounds_s[-2]
    templates = _templates()
    loud_floor = None
    if rms is not None and rms.size:
        loud_floor = max(float(np.percentile(rms, 95)) * 0.05, 1e-4)

    labelled: list[ChordEvent] = []
    for a_s, b_s in zip(bounds_s[:-1], bounds_s[1:]):
        a, b = int(a_s * frame_rate), max(int(b_s * frame_rate), int(a_s * frame_rate) + 1)
        seg = chroma_matrix[:, a:min(b, n_frames)]
        if seg.size == 0:
            continue
        vec = seg.mean(axis=1)
        silent = rms is not None and loud_floor is not None and rms[a:min(b, rms.size)].mean() < loud_floor
        norm = np.linalg.norm(vec)
        if silent or norm < 1e-6:
            labelled.append(ChordEvent(start_s=a_s, end_s=b_s, label="N", root=None, quality=None, confidence=0.5))
            continue
        vec = vec / norm
        if accompaniment is not None:
            acc_chroma, acc_rms = accompaniment
            acc_seg = acc_chroma[:, a:min(b, acc_chroma.shape[1])]
            acc_level = float(acc_rms[a:min(b, acc_rms.size)].mean()) if acc_rms.size > a else 0.0
            full_level = float(rms[a:min(b, rms.size)].mean()) if rms is not None and rms.size > a else 1.0
            # Below ≈ −18 dB of the full signal, what's left is leakage around a single line.
            if acc_seg.size == 0 or acc_level < 0.125 * full_level:
                labelled.append(ChordEvent(start_s=a_s, end_s=b_s, label="N", root=None, quality=None,
                                           confidence=0.6))
                continue
            acc_vec = acc_seg.mean(axis=1)
            acc_vec = acc_vec / max(np.linalg.norm(acc_vec), 1e-9)
            # The melody still counts a little: it often sounds the root.
            vec = acc_vec + 0.35 * vec
            vec = vec / np.linalg.norm(vec)
        # A chord concentrates energy in 3–4 pitch classes (peak ≈ 3–4× the mean); noise and
        # drums spread it evenly (peak ≈ 1–1.5× the mean). Flat chroma → no chord.
        if vec.max() < 1.8 * vec.mean() or int((vec >= 0.5 * vec.max()).sum()) < 2:  # flat, or a lone note
            labelled.append(ChordEvent(start_s=a_s, end_s=b_s, label="N", root=None, quality=None, confidence=0.6))
            continue
        scored = sorted(((float(vec @ t) * prior, label, root, q) for label, root, q, t, prior in templates),
                        reverse=True)
        best, label, root, quality = scored[0]
        margin = best - scored[1][0]
        if best < 0.55:
            labelled.append(ChordEvent(start_s=a_s, end_s=b_s, label="N", root=None, quality=None,
                                       confidence=round(1 - best, 3)))
            continue
        root_name = (FLAT_NAMES if flats else SHARP_NAMES)[root]
        suffix = "" if quality == "maj" else quality
        labelled.append(ChordEvent(start_s=round(a_s, 4), end_s=round(b_s, 4), label=root_name + suffix,
                                   root=root_name, quality=quality,
                                   confidence=round(float(np.clip(best * 0.7 + margin * 3, 0, 1)), 3)))

    merged: list[ChordEvent] = []
    for ev in labelled:  # merge consecutive identical labels
        if merged and merged[-1].label == ev.label:
            prev = merged[-1]
            merged[-1] = prev.model_copy(update={"end_s": ev.end_s,
                                                 "confidence": round((prev.confidence + ev.confidence) / 2, 3)})
        else:
            merged.append(ev)
    return merged
