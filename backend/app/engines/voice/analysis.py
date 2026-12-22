"""Measurements of a speaking voice: pitch statistics, pauses and phrases, intonation, formants, rate.

Everything here describes the *sound*. Nothing is inferred about the person speaking (no sex,
gender, age or identity): pitch and formants overlap far too much between people for that,
and such labels would be guesses about someone rather than measurements (plan.md D35).

* **Intensity** is the frame RMS in dB at a 10 ms hop. Frames more than 25 dB under the loud
  reference (95th percentile), within the lower quarter between the noise floor and that
  reference, or under -70 dBFS, are silent.
* **Pauses** are silences of at least 0.25 s between speech; **phrases** are the speech between them.
* **Intonation**: the pitch slope over a phrase's final voiced stretch (its last voiced run, at least
  0.15 s and at most 0.5 s: the last syllable or two), in semitones per second. At least 4 st/s and
  1 semitone of change is "rising" or "falling", otherwise "level".
* **Speaking rate** counts syllable nuclei: intensity peaks at least 2 dB above their surroundings
  that are voiced (after de Jong & Wempe, 2009).
* **Formants** come from LPC (order 10, Burg) on 25 ms Hamming windows resampled to 11.025 kHz,
  on up to 2000 evenly spaced voiced frames: F1-F3 are the lowest resonances under 5 kHz with a
  bandwidth under 400 Hz.
"""

from __future__ import annotations

from fractions import Fraction

import numpy as np

from app.engines.pitch.pyin import RawF0
from app.engines.signal import blocks
from app.schemas.usr import Formants, Pause, Phrase, SpeakingPitch, SpeakingRate, VoiceFeatures, VowelPoint

INTENSITY_HOP_S = 0.01
INTENSITY_FRAME_S = 0.04
SILENCE_BELOW_REF_DB = 25.0
ABSOLUTE_SILENCE_DB = -70.0  # quieter than this is silence, however quiet the whole file is
MIN_PAUSE_S = 0.25
MIN_PHRASE_S = 0.2
FINAL_WINDOW_S = 0.5
FINAL_MIN_S = 0.15
CONTOUR_SLOPE_ST_PER_S = 4.0
CONTOUR_MIN_CHANGE_ST = 1.0
NUCLEUS_PROMINENCE_DB = 2.0
NUCLEUS_MIN_GAP_S = 0.07
FORMANT_FRAMES = 2000
VOWEL_POINTS = 600
LPC_SR = 11025
LPC_ORDER = 10
LPC_WINDOW_S = 0.025
MAX_FORMANT_HZ = 5000.0
MAX_BANDWIDTH_HZ = 400.0

METHOD = ("pYIN pitch statistics; pauses and syllable nuclei from a 10 ms intensity envelope; "
          "LPC formants (order 10, 11.025 kHz)")


def intensity_db(samples: np.ndarray, sr: int) -> tuple[np.ndarray, float]:
    """Frame RMS level in dB (10 ms hop), block by block."""
    import librosa

    hop = int(round(INTENSITY_HOP_S * sr))
    frame = int(round(INTENSITY_FRAME_S * sr))
    if samples.size == 0:
        return np.full(1, -120.0), sr / hop
    rms = blocks.map_frames(lambda y: librosa.feature.rms(y=y, frame_length=frame, hop_length=hop)[0],
                            samples, sr, hop)
    return 20 * np.log10(np.maximum(rms, 1e-6)), sr / hop


def silence_threshold(db: np.ndarray) -> float:
    ref = float(np.percentile(db, 95))
    floor = float(np.percentile(db, 10))
    return max(ref - SILENCE_BELOW_REF_DB, floor + 0.25 * (ref - floor), ABSOLUTE_SILENCE_DB)


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """[start, end) index pairs of the True runs in a boolean array."""
    if mask.size == 0:
        return []
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))


def speech_regions(db: np.ndarray, rate: float) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """(phrases, pauses) in seconds. Short silences (stop closures) count as speech."""
    loud = db >= silence_threshold(db)
    if not loud.any():
        return [], []
    # Silences shorter than a pause are part of the phrase around them.
    speaking = loud.copy()
    first, last = int(np.argmax(loud)), int(loud.size - 1 - np.argmax(loud[::-1]))
    pauses: list[tuple[float, float]] = []
    for a, b in _runs(~loud):
        if a <= first or b > last:
            continue  # leading and trailing silence are not pauses
        if (b - a) / rate >= MIN_PAUSE_S:
            pauses.append((a / rate, b / rate))
        else:
            speaking[a:b] = True
    speaking[:first] = False
    speaking[last + 1:] = False
    phrases = [(a / rate, b / rate) for a, b in _runs(speaking) if (b - a) / rate >= MIN_PHRASE_S]
    return phrases, pauses


def _semitones(f0: np.ndarray, ref: float) -> np.ndarray:
    return 12 * np.log2(f0 / ref)


def _final_stretch(t: np.ndarray, rate: float) -> np.ndarray:
    """Mask of a phrase's final voiced stretch: its last voiced run, extended back over earlier runs
    until it lasts FINAL_MIN_S, and never longer than FINAL_WINDOW_S."""
    gap = 1.5 / rate
    k = t.size - 1
    while k > 0 and t[-1] - t[k - 1] <= FINAL_WINDOW_S and (t[k] - t[k - 1] <= gap or t[-1] - t[k] < FINAL_MIN_S):
        k -= 1
    return np.arange(t.size) >= k


def phrase_contour(times: np.ndarray, f0: np.ndarray, start: float, end: float, rate: float) -> Phrase:
    """Median pitch of a phrase and the direction of its final voiced stretch (the last syllable or two)."""
    from scipy.ndimage import median_filter

    inside = (times >= start) & (times < end) & np.isfinite(f0)
    if inside.sum() < 5:
        return Phrase(start_s=round(start, 3), end_s=round(end, 3), median_hz=None, final_slope_st_per_s=None,
                      contour="unvoiced")
    t, f = times[inside], f0[inside]
    median = float(np.median(f))
    tail = _final_stretch(t, rate)
    if tail.sum() < 4:
        return Phrase(start_s=round(start, 3), end_s=round(end, 3), median_hz=round(median, 2),
                      final_slope_st_per_s=None, contour="level")
    st = median_filter(_semitones(f[tail], median), size=3, mode="nearest")  # octave blips out
    slope = float(np.polyfit(t[tail], st, 1)[0])
    change = slope * float(t[tail][-1] - t[tail][0])
    contour = ("rising" if slope >= CONTOUR_SLOPE_ST_PER_S and change >= CONTOUR_MIN_CHANGE_ST else
               "falling" if slope <= -CONTOUR_SLOPE_ST_PER_S and change <= -CONTOUR_MIN_CHANGE_ST else "level")
    return Phrase(start_s=round(start, 3), end_s=round(end, 3), median_hz=round(median, 2),
                  final_slope_st_per_s=round(slope, 2), contour=contour)


def speaking_pitch(f0: np.ndarray, prob: np.ndarray, speaking: np.ndarray, rate: float) -> SpeakingPitch | None:
    voiced = speaking & np.isfinite(f0)
    if voiced.sum() < 10:
        return None
    f = f0[voiced]
    median = float(np.median(f))
    low, high = (float(v) for v in np.percentile(f, [5, 95]))
    confidence = min(1.0, voiced.sum() / (3 * rate)) * float(np.mean(prob[voiced]))
    return SpeakingPitch(
        median_hz=round(median, 2), low_hz=round(low, 2), high_hz=round(high, 2),
        range_semitones=round(float(_semitones(np.array(high), low)), 2),
        variability_semitones=round(float(np.std(_semitones(f, median))), 2),
        voiced_fraction=round(float(voiced.sum() / max(speaking.sum(), 1)), 3),
        confidence=round(float(np.clip(confidence, 0, 1)), 3),
    )


def syllable_nuclei(db: np.ndarray, rate: float, threshold: float, voiced_at) -> np.ndarray:
    """Times (s) of voiced intensity peaks that stand out from their surroundings."""
    from scipy.signal import find_peaks

    peaks, _ = find_peaks(db, height=threshold, prominence=NUCLEUS_PROMINENCE_DB,
                          distance=max(1, int(round(NUCLEUS_MIN_GAP_S * rate))))
    t = peaks / rate
    return t[voiced_at(t)] if t.size else t


def formants(samples: np.ndarray, sr: int, times: np.ndarray) -> tuple[Formants | None, list[VowelPoint]]:
    """LPC formants at the given (voiced) times: medians, plus a sample of F1/F2 points."""
    import librosa
    from scipy.signal import resample_poly

    if times.size == 0:
        return None, []
    if times.size > FORMANT_FRAMES:
        times = times[np.linspace(0, times.size - 1, FORMANT_FRAMES).round().astype(int)]
    ratio = Fraction(LPC_SR, sr).limit_denominator(1000)
    half = int(round(0.02 * sr))  # 40 ms of context, so the resampling filter settles
    centres = np.clip((times * sr).round().astype(int), half, max(half, samples.size - half - 1))
    if samples.size < 2 * half + 1:
        return None, []
    segs = np.stack([samples[c - half:c + half + 1] for c in centres]).astype(np.float64)
    y = resample_poly(segs, ratio.numerator, ratio.denominator, axis=1)
    fs = sr * ratio.numerator / ratio.denominator
    n = int(round(LPC_WINDOW_S * fs))
    mid = y.shape[1] // 2
    y = y[:, mid - n // 2: mid - n // 2 + n]
    y = np.concatenate([y[:, :1], y[:, 1:] - np.exp(-2 * np.pi * 50 / fs) * y[:, :-1]], axis=1)  # pre-emphasis
    y = y * np.hamming(n)
    energetic = np.sqrt(np.mean(y ** 2, axis=1)) > 1e-5
    out: list[tuple[float, float, float, float | None]] = []
    if energetic.any():
        coeffs = librosa.lpc(y[energetic], order=LPC_ORDER, axis=-1)
        for t, a in zip(times[energetic], coeffs):
            if not np.all(np.isfinite(a)):
                continue
            roots = np.roots(a)
            roots = roots[np.imag(roots) > 0]
            freqs = np.angle(roots) * fs / (2 * np.pi)
            bw = -fs / np.pi * np.log(np.maximum(np.abs(roots), 1e-12))
            cand = np.sort(freqs[(freqs > 90) & (freqs < MAX_FORMANT_HZ) & (bw < MAX_BANDWIDTH_HZ)])
            if cand.size < 2:
                continue
            f1, f2 = float(cand[0]), float(cand[1])
            if not (150 <= f1 <= 1200 and 500 <= f2 <= 3500 and f2 - f1 >= 150):
                continue
            out.append((float(t), f1, f2, float(cand[2]) if cand.size > 2 else None))
    if not out:
        return None, []
    arr = np.array([(t, f1, f2) for t, f1, f2, _ in out])
    f3s = [f3 for *_, f3 in out if f3 is not None]
    confidence = (len(out) / times.size) * min(1.0, len(out) / 50)
    result = Formants(
        f1_hz=round(float(np.median(arr[:, 1])), 1), f2_hz=round(float(np.median(arr[:, 2])), 1),
        f3_hz=round(float(np.median(f3s)), 1) if f3s else None, frames=len(out),
        confidence=round(float(np.clip(confidence, 0, 1)), 3),
    )
    keep = np.linspace(0, len(out) - 1, min(VOWEL_POINTS, len(out))).round().astype(int)
    points = [VowelPoint(time_s=round(float(arr[k, 0]), 3), f1_hz=round(float(arr[k, 1]), 1),
                         f2_hz=round(float(arr[k, 2]), 1)) for k in np.unique(keep)]
    return result, points


def analyse(samples: np.ndarray, sr: int, raw: RawF0) -> VoiceFeatures:
    duration = samples.size / sr
    db, rate = intensity_db(samples, sr)
    threshold = silence_threshold(db)
    phrases, pauses = speech_regions(db, rate)

    f0, prob, f0_rate = raw.f0, raw.voiced_prob, raw.frame_rate
    times = np.arange(f0.size) / f0_rate
    starts = np.array([a for a, _ in phrases])
    ends = np.array([b for _, b in phrases])

    def within_phrases(t: np.ndarray) -> np.ndarray:
        if not phrases or t.size == 0:
            return np.zeros(t.size, dtype=bool)
        k = np.searchsorted(starts, t, side="right") - 1
        return (k >= 0) & (t < ends[np.maximum(k, 0)])

    in_speech = within_phrases(times)

    def voiced_at(t: np.ndarray) -> np.ndarray:
        k = np.clip(np.round(t * f0_rate).astype(int), 0, max(0, f0.size - 1))
        near = [np.isfinite(f0[np.clip(k + d, 0, max(0, f0.size - 1))]) for d in (-1, 0, 1)]
        return (near[0] | near[1] | near[2]) if f0.size else np.zeros(t.size, dtype=bool)

    nuclei = syllable_nuclei(db, rate, threshold, voiced_at)
    nuclei = nuclei[within_phrases(nuclei)]
    speaking_time = float(sum(b - a for a, b in phrases))
    pause_total = float(sum(b - a for a, b in pauses))
    rate_out = SpeakingRate(
        syllables=int(nuclei.size), speaking_time_s=round(speaking_time, 3),
        articulation_rate=round(nuclei.size / speaking_time, 2) if speaking_time > 0 else 0.0,
        speech_rate=round(nuclei.size / duration, 2) if duration > 0 else 0.0,
        pause_count=len(pauses), pause_total_s=round(pause_total, 3),
        confidence=round(0.75 * min(1.0, nuclei.size / 8), 3),
    )

    # Formants on clear voiced frames: confident pitch and loud enough to be a vowel.
    level_at = np.interp(times, np.arange(db.size) / rate, db) if f0.size else np.array([])
    ref = float(np.percentile(db, 95))
    vowelish = in_speech & np.isfinite(f0) & (prob > 0.5) & (level_at >= ref - 15)
    found, points = formants(samples, sr, times[vowelish])

    pitch = speaking_pitch(f0, prob, in_speech, f0_rate)
    notes = [
        "Pitch: pYIN on voiced frames; the range is the 5th to 95th percentile, so a few octave errors do not stretch it.",
        f"Phrases are separated by silences of at least {MIN_PAUSE_S:g} s. A phrase whose pitch climbs at least "
        f"{CONTOUR_SLOPE_ST_PER_S:g} semitones per second over its last syllable or two is marked rising, as questions "
        "often are in English and French, though not in every language.",
        "Speaking rate counts syllable nuclei (voiced intensity peaks at least 2 dB above their surroundings, after "
        "de Jong & Wempe, 2009); expect an error of about 10 to 20 %.",
        "Formants come from LPC on clear voiced frames. They are reliable for vowels in clean speech; music, noise, "
        "whispering and very high voices make them unreliable.",
    ]
    if pitch and pitch.median_hz > 300:
        notes.append("The voice is high (median above 300 Hz): its harmonics are far apart, so formant estimates "
                     "are less reliable.")
    if not pauses and duration > 8:
        notes.append("There are no pauses: this may be singing or music rather than speech.")
    if found and pitch and pitch.median_hz > 300:
        found = found.model_copy(update={"confidence": round(found.confidence * 0.6, 3)})
    return VoiceFeatures(
        method=METHOD, pitch=pitch,
        phrases=[phrase_contour(times, f0, a, b, f0_rate) for a, b in phrases],
        pauses=[Pause(start_s=round(a, 3), end_s=round(b, 3)) for a, b in pauses],
        rate=rate_out, formants=found, vowel_points=points, notes=notes,
    )
