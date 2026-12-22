"""Estimated musical mood on the valence/arousal plane (Russell's circumplex).

This is an **interpretable heuristic**, not a psychological measurement (README §4.5):

* arousal  ← loudness, tempo, onset density, brightness
* valence  ← major/minor mode (weighted by key confidence), brightness, tempo, minus tension
* tension  ← dissonant chord qualities, spectral noisiness, minor mode

Every output lists the evidence behind it, and confidence is capped well below 1.
"""

from __future__ import annotations

import numpy as np

from app.schemas.usr import USR, EmotionalFeatures, MoodPoint

DISCLAIMER = (
    "Estimated musical mood from acoustic features (tempo, mode, loudness, brightness, rhythm). "
    "Emotion is subjective: this describes the music's character, not how any listener feels."
)
MAX_CONFIDENCE = 0.7


def _ramp(x: float | None, lo: float, hi: float, default: float = 0.5) -> float:
    if x is None or not np.isfinite(x):
        return default
    return float(np.clip((x - lo) / (hi - lo), 0.0, 1.0))


def label_for(valence: float, arousal: float) -> str:
    if np.hypot(valence, arousal) < 0.18:
        return "Neutral / ambiguous"
    if arousal >= 0 and valence >= 0:
        return "Euphoric / energetic" if arousal > 0.5 else "Joyful / uplifting"
    if arousal >= 0 > valence:
        return "Tense / aggressive" if arousal > 0.5 else "Restless / dramatic"
    if valence >= 0 > arousal:
        return "Calm / serene" if arousal < -0.5 else "Warm / relaxed"
    return "Sad / sombre" if arousal < -0.5 else "Melancholic / reflective"


def estimate(usr: USR) -> EmotionalFeatures:
    af = usr.audio_features
    mf = usr.musical_features
    duration = max(usr.metadata.duration_s, 1e-6)
    evidence: list[str] = []

    loud = af.integrated_rms_dbfs if af else None
    energy = _ramp(loud, -40.0, -10.0)
    bpm = mf.tempo.bpm if mf.tempo else None
    tempo_n = _ramp(bpm, 60.0, 160.0)
    centroid = af.spectral_centroid.mean if af else None
    brightness = _ramp(centroid, 800.0, 3500.0)
    flatness = af.spectral_flatness.mean if af else None
    noisiness = _ramp(flatness, 0.01, 0.2)
    melody = mf.melody()  # chord tones sounding together are one event, not several
    onset_rate = (len(melody) / duration) if melody else None
    if af and onset_rate is None:  # unpitched material: fall back to onset-strength peaks
        onset_rate = float(np.mean(af.onset_strength.values) / 2.0)
    density = _ramp(onset_rate, 0.5, 6.0)

    chords = [c for c in mf.chords if c.label != "N"]
    dissonant = sum(c.end_s - c.start_s for c in chords if c.quality in ("dim", "aug", "7"))
    chord_time = sum(c.end_s - c.start_s for c in chords) or 1.0
    dissonance = dissonant / chord_time if chords else 0.0

    mode_v = 0.0
    if mf.key:
        # Mode only counts as much as we trust the key estimate.
        mode_v = (1.0 if mf.key.mode == "major" else -1.0) * min(1.0, 1.5 * mf.key.confidence)
        evidence.append(f"{mf.key.label} tonality (confidence {mf.key.confidence:.0%})")
    if bpm:
        evidence.append(f"tempo ≈ {bpm:.0f} BPM")
    if loud is not None:
        evidence.append(f"level {loud:.1f} dBFS")
    if centroid is not None:
        evidence.append(f"brightness: spectral centroid {centroid:.0f} Hz")
    if chords and dissonance >= 0.05:  # only worth citing when it actually colours the mood
        evidence.append(f"{dissonance:.0%} of chord time on tense chords (dim/aug/dominant 7th)")

    tension = float(np.clip(0.45 * dissonance + 0.3 * noisiness + 0.25 * (1.0 if mode_v < 0 else 0.0), 0, 1))
    arousal01 = 0.4 * energy + 0.25 * tempo_n + 0.2 * density + 0.15 * brightness
    arousal = float(np.clip(2 * arousal01 - 1, -1, 1))
    valence = float(np.clip(0.5 * mode_v + 0.2 * (2 * brightness - 1) + 0.15 * (2 * tempo_n - 1)
                            - 0.3 * tension, -1, 1))
    valence01 = (valence + 1) / 2

    contrast = af.spectral_contrast.mean if af else None
    chord_rate = len(chords) / duration
    complexity = float(np.clip(0.4 * _ramp(chord_rate, 0.1, 1.5) + 0.3 * density + 0.3 * _ramp(contrast, 15, 30), 0, 1))
    dims = {
        "energy": energy,
        "tension": tension,
        "calmness": 1 - arousal01,
        "brightness": brightness,
        "melancholy": float(np.clip((1 - valence01) * (1.2 - arousal01), 0, 1)),
        "excitement": float(np.clip(valence01 * arousal01 * 1.6, 0, 1)),
        "complexity": complexity,
        "intensity": float(np.clip(0.6 * energy + 0.4 * density, 0, 1)),
    }

    # Confidence: strong, consistent signals far from the neutral centre → higher (capped).
    distance = float(np.hypot(valence, arousal) / np.sqrt(2))
    key_conf = mf.key.confidence if mf.key else 0.2
    confidence = float(np.clip(0.2 + 0.45 * distance + 0.2 * key_conf, 0, MAX_CONFIDENCE))

    return EmotionalFeatures(
        valence=round(valence, 3), arousal=round(arousal, 3), mood_label=label_for(valence, arousal),
        confidence=round(confidence, 3), dimensions={k: round(v, 3) for k, v in dims.items()},
        timeline=_timeline(usr, mode_v, tension), evidence=evidence, disclaimer=DISCLAIMER,
    )


def _timeline(usr: USR, mode_v: float, tension: float, window_s: float = 3.0) -> list[MoodPoint]:
    af = usr.audio_features
    if not af or not af.rms_energy.values:
        return []
    rate = af.rms_energy.frame_rate_hz
    rms = np.array(af.rms_energy.values)
    cen = np.array(af.spectral_centroid.values)
    ons = np.array(af.onset_strength.values)
    n = min(rms.size, cen.size, ons.size)
    step = max(1, int(window_s * rate))
    ons_ref = max(float(np.percentile(ons[:n], 95)), 1e-6) if n else 1.0
    points = []
    for a in range(0, n, step):
        b = min(n, a + step)
        level = 20 * np.log10(max(float(np.sqrt(np.mean(rms[a:b] ** 2))), 1e-6))
        e = _ramp(level, -40, -10)
        br = _ramp(float(cen[a:b].mean()), 800, 3500)
        d = float(np.clip(ons[a:b].mean() / ons_ref, 0, 1))
        arousal = float(np.clip(2 * (0.5 * e + 0.25 * d + 0.25 * br) - 1, -1, 1))
        valence = float(np.clip(0.5 * mode_v + 0.3 * (2 * br - 1) - 0.3 * tension, -1, 1))
        points.append(MoodPoint(time_s=round(a / rate, 3), valence=round(valence, 3), arousal=round(arousal, 3)))
    return points
