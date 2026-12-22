"""Timbre analysis and heuristic instrument-family estimation.

Identification ≠ separation (README §4.4). This module only **describes** a sound
(envelope, harmonic fingerprint, vibrato, noisiness) and turns those descriptors into
*instrument-family estimates*. The estimates come from transparent rules, not a trained
classifier, so each one lists the evidence that produced it and its confidence is capped.

Descriptors are measured **per note** (then summarised by the median). Measuring
harmonics or vibrato over a whole multi-note recording mixes the notes together and
produces artefacts such as "vibrato" that is really a melody's pitch steps.
"""

from __future__ import annotations

import numpy as np

from app.engines.pitch.pyin import RawF0
from app.schemas.usr import Envelope, InstrumentEstimate, NoteEvent, TimbreProfile

ENV_HOP = 128
MAX_CONFIDENCE = 0.75  # heuristics never claim near-certainty
MAX_NOTES = 24


def percussive_ratio(samples: np.ndarray) -> float:
    """Share of spectral energy that HPSS assigns to the percussive (transient) part."""
    import librosa

    from app.engines.signal import blocks

    eh = ep = 0.0
    for y in blocks.blocks(samples, 22050):  # energy sums: one block at a time
        if y.size < 2048:
            continue
        H, P = librosa.decompose.hpss(np.abs(librosa.stft(y, n_fft=2048, hop_length=512)))
        eh, ep = eh + float((H**2).sum()), ep + float((P**2).sum())
    if eh + ep == 0 and samples.size:  # shorter than one STFT frame
        H, P = librosa.decompose.hpss(np.abs(librosa.stft(samples, n_fft=2048, hop_length=512)))
        eh, ep = float((H**2).sum()), float((P**2).sum())
    return ep / (eh + ep) if eh + ep > 0 else 0.0


def harmonic_and_percussive_ratio(samples: np.ndarray, sr: int, hop: int = 512) -> tuple[np.ndarray, float]:
    """One HPSS pass for both the harmonic signal and :func:`percussive_ratio`.

    The harmonic part equals ``librosa.effects.harmonic`` (run block by block like
    :func:`blocks.map_samples`); the energy ratio is summed over the frames each block keeps.
    Running HPSS twice was a quarter of the analysis time on long recordings.
    """
    import librosa

    from app.engines.signal import blocks

    n = samples.size
    if blocks._single(n, sr, blocks.BLOCK_S, blocks.PAD_S):
        pieces = [(0, 1 + n // hop, 0, n)]
    else:
        pieces = list(blocks.plan(n, sr, hop))
    out = np.empty(n, dtype=np.float32)
    eh = ep = 0.0
    for f0, f1, s0, s1 in pieces:
        y = samples[s0:s1]
        D = librosa.stft(y, n_fft=2048, hop_length=hop)
        H, P = librosa.decompose.hpss(D)
        k0, k1 = f0 - s0 // hop, f1 - s0 // hop
        eh += float((np.abs(H[:, k0:k1]) ** 2).sum())
        ep += float((np.abs(P[:, k0:k1]) ** 2).sum())
        yh = librosa.istft(H, hop_length=hop, n_fft=2048, length=y.size, dtype=y.dtype)
        a, b = f0 * hop, min(n, f1 * hop)
        out[a:b] = yh[a - s0:b - s0]
    return out, (ep / (eh + ep) if eh + ep > 0 else 0.0)


def _clear_notes(notes: list[NoteEvent], min_s: float = 0.15) -> list[NoteEvent]:
    good = [n for n in notes if n.end_s - n.start_s >= min_s and n.confidence >= 0.3]
    return sorted(good, key=lambda n: n.end_s - n.start_s, reverse=True)[:MAX_NOTES]


# --------------------------------------------------------------------------- envelope


def _envelope(samples: np.ndarray) -> np.ndarray:
    n = samples.size // ENV_HOP
    if n == 0:
        return np.zeros(1)
    frames = samples[: n * ENV_HOP].reshape(n, ENV_HOP)
    out = np.empty(n)
    step = max(1, (1 << 20) // ENV_HOP)  # about a million samples at a time, in float64
    for a in range(0, n, step):
        chunk = frames[a:a + step].astype(np.float64)
        out[a:a + step] = np.sqrt((chunk**2).mean(axis=1))
    return out


def estimate_envelope(samples: np.ndarray, sr: int, notes: list[NoteEvent],
                      onset_times: list[float]) -> Envelope | None:
    """Median ADSR over clear notes (or onset-to-onset segments when there are no notes).

    Release is measured only where the sound is allowed to ring out, that is when
    nothing starts within the following 1.5 s. Otherwise it is "not measurable".
    """
    env = _envelope(samples)
    rate = sr / ENV_HOP
    duration = samples.size / sr
    starts = sorted([n.start_s for n in notes] or list(onset_times))
    if notes:
        spans = [(n.start_s, n.end_s) for n in _clear_notes(notes)]
    else:
        bounds = list(onset_times) + [duration]
        spans = list(zip(bounds[:-1], bounds[1:]))[:40]
    attacks, decays, sustains, releases = [], [], [], []
    for start, end in spans:
        a = max(0, int((start - 0.03) * rate))
        b = min(env.size, int(end * rate))
        seg = env[a:b]
        if seg.size < 4 or seg.max() <= 1e-5:
            continue
        peak = seg.max()
        # Attack = 10 % → 90 % of peak (robust for flat tones, where the exact maximum is arbitrary).
        start_i = int(np.argmax(seg >= 0.1 * peak))
        peak_i = start_i + int(np.argmax(seg[start_i:] >= 0.9 * peak))
        attacks.append((peak_i - start_i) / rate)
        body = seg[peak_i:]
        middle = body[body.size // 4 : max(body.size * 3 // 4, body.size // 4 + 1)]
        sustain = min(1.0, float(np.median(middle)) / peak)
        sustains.append(sustain)
        reach = np.flatnonzero(body <= sustain * peak * 1.05)
        decays.append((reach[0] if reach.size else body.size) / rate)

        nxt = next((s for s in starts if s > end + 0.02), duration + 10)
        if nxt - end >= 1.5 or nxt > duration:
            tail = env[b : min(env.size, b + int(1.5 * rate))]
            level = seg[-1]
            drop = np.flatnonzero(tail <= level * 10 ** (-30 / 20)) if level > 0 else np.array([])
            if drop.size:
                releases.append(drop[0] / rate)
    if not attacks:
        return None
    return Envelope(attack_s=round(float(np.median(attacks)), 4), decay_s=round(float(np.median(decays)), 4),
                    sustain_level=round(float(np.clip(np.median(sustains), 0, 1)), 3),
                    release_s=round(float(np.median(releases)), 4) if releases else None)


# --------------------------------------------------------------------------- vibrato


def vibrato(raw: RawF0, notes: list[NoteEvent]) -> tuple[float | None, float | None]:
    """Median vibrato rate (Hz) and depth (cents, half peak-to-peak) inside long single notes."""
    rate = raw.frame_rate
    rates, depths = [], []
    for n in _clear_notes(notes, min_s=0.45):
        a, b = int((n.start_s + 0.08) * rate), int((n.end_s - 0.08) * rate)
        f0 = raw.f0[a:b]
        f0 = f0[np.isfinite(f0)]
        if f0.size < int(0.3 * rate):
            continue
        cents = 1200 * np.log2(f0 / np.median(f0))
        x = np.arange(cents.size)
        cents = cents - np.polyval(np.polyfit(x, cents, 1), x)  # remove slow drift / glide
        spec = np.abs(np.fft.rfft(cents * np.hanning(cents.size), n=1024))
        freqs = np.fft.rfftfreq(1024, 1 / rate)
        band = (freqs >= 3.5) & (freqs <= 9.0)
        depth = float((np.percentile(cents, 95) - np.percentile(cents, 5)) / 2)
        if band.any() and depth >= 8 and spec[band].max() > 3 * (np.median(spec[1:]) + 1e-9):
            rates.append(float(freqs[band][np.argmax(spec[band])]))
            depths.append(depth)
    if len(rates) < max(1, len(_clear_notes(notes, min_s=0.45)) // 3):  # must be a habit, not a fluke
        return None, None
    return round(float(np.median(rates)), 2), round(float(np.median(depths)), 1)


# --------------------------------------------------------------------------- harmonics


def note_harmonics(samples: np.ndarray, sr: int, notes: list[NoteEvent],
                   count: int = 10) -> tuple[list[float], float | None]:
    """Per-note harmonic fingerprint (median relative dB for harmonics 1..count) and
    inharmonicity (median absolute deviation of harmonics 2..6 from k·f0, in cents)."""
    levels: list[list[float]] = [[] for _ in range(count)]
    deviations: list[float] = []
    for n in _clear_notes(notes):
        dur = n.end_s - n.start_s
        a, b = int((n.start_s + 0.2 * dur) * sr), int((n.end_s - 0.2 * dur) * sr)
        seg = samples[a:b].astype(np.float64)
        if seg.size < 1024:
            continue
        nfft = 1 << int(np.ceil(np.log2(seg.size * 4)))
        spec = 20 * np.log10(np.abs(np.fft.rfft(seg * np.hanning(seg.size), n=nfft)) + 1e-12)
        df = sr / nfft
        f0 = n.frequency_hz * 2 ** (n.cents_offset / 1200)
        ref = None
        for k in range(1, count + 1):
            target = k * f0
            if target * 1.03 >= sr / 2:
                break
            lo, hi = int(target * 0.97 / df), int(target * 1.03 / df) + 1
            i = lo + int(np.argmax(spec[lo:hi]))
            if 0 < i < spec.size - 1:  # parabolic interpolation → sub-bin accuracy
                al, be, ga = spec[i - 1], spec[i], spec[i + 1]
                p = 0.5 * (al - ga) / (al - 2 * be + ga) if (al - 2 * be + ga) != 0 else 0.0
                freq, level = (i + p) * df, be - 0.25 * (al - ga) * p
            else:
                freq, level = i * df, spec[i]
            if ref is None:
                ref = level
            levels[k - 1].append(level - ref)
            if 2 <= k <= 6 and level - ref > -40:
                deviations.append(abs(1200 * np.log2(freq / target)))
    fingerprint = [round(max(-80.0, float(np.median(v))), 2) for v in levels if v]  # −80 dB = absent
    inharm = round(float(np.median(deviations)), 2) if deviations else None
    return fingerprint, inharm


def build_profile(samples: np.ndarray, sr: int, raw: RawF0, notes: list[NoteEvent], onset_times: list[float],
                  centroid_hz: float, flatness: float, perc_ratio: float | None = None) -> TimbreProfile:
    rate, depth = vibrato(raw, notes)
    fingerprint, inharm = note_harmonics(samples, sr, notes)
    return TimbreProfile(
        envelope=estimate_envelope(samples, sr, notes, onset_times),
        harmonic_fingerprint=fingerprint,
        spectral_centroid_hz=round(centroid_hz, 2),
        spectral_flatness=round(flatness, 5),
        inharmonicity=inharm,
        percussive_ratio=round(float(np.clip(perc_ratio if perc_ratio is not None else percussive_ratio(samples),
                                             0, 1)), 4),
        vibrato_rate_hz=rate,
        vibrato_depth_cents=depth,
    )


# --------------------------------------------------------------------------- family estimation


def _ramp(x: float | None, lo: float, hi: float) -> float:
    """0 at lo, 1 at hi, linear in between (works in either direction)."""
    if x is None:
        return 0.0
    if lo < hi:
        return float(np.clip((x - lo) / (hi - lo), 0, 1))
    return float(np.clip((lo - x) / (lo - hi), 0, 1))


def _band(x: float | None, lo: float, hi: float, soft: float) -> float:
    if x is None:
        return 0.0
    return min(_ramp(x, lo - soft, lo), _ramp(x, hi + soft, hi))


def estimate_families(t: TimbreProfile, voiced_fraction: float, median_f0: float | None) -> list[InstrumentEstimate]:
    env = t.envelope
    attack = env.attack_s if env else None
    sustain = env.sustain_level if env else None
    fp = t.harmonic_fingerprint
    slope = (fp[min(5, len(fp) - 1)] - fp[0]) / min(5, len(fp) - 1) if len(fp) >= 3 else None  # dB/harmonic
    odd_even = None
    if len(fp) >= 5:
        odd_even = float(np.mean([fp[2], fp[4]]) - np.mean([fp[1], fp[3]]))  # (h3,h5) − (h2,h4)
    vib = t.vibrato_depth_cents
    has_vibrato = _band(vib, 15, 120, 10) * _band(t.vibrato_rate_hz, 4.0, 8.0, 1.0)
    pitched = _ramp(voiced_fraction, 0.1, 0.4)  # pitched families need pitched material
    ms = lambda s: f"{(s or 0) * 1000:.0f} ms"  # noqa: E731

    # family: (gate 0..1, [(weight, score 0..1, evidence)])
    rules: dict[str, tuple[float, list[tuple[float, float, str]]]] = {
        "Percussion / drums": (1.0, [
            (3, _ramp(t.percussive_ratio, 0.4, 0.8), f"percussive energy {t.percussive_ratio:.0%}"),
            (2, _ramp(voiced_fraction, 0.4, 0.1), f"pitched frames only {voiced_fraction:.0%}"),
            (1, _ramp(attack, 0.03, 0.005), f"very sharp attacks ({ms(attack)})"),
        ]),
        "Human voice": (pitched * (0.25 + 0.75 * has_vibrato), [
            (3, has_vibrato, f"vibrato ≈{vib or 0:.0f} cents at {t.vibrato_rate_hz or 0:.1f} Hz"),
            (2, _band(median_f0, 85, 1000, 30), f"pitch typical of singing ({median_f0 or 0:.0f} Hz)"),
            (1, _band(attack, 0.03, 0.25, 0.03), f"soft attack ({ms(attack)})"),
        ]),
        "Bowed strings (violin, cello)": (pitched, [
            (2, _ramp(attack, 0.03, 0.12), f"slow bow-like attack ({ms(attack)})"),
            (2, _ramp(sustain, 0.5, 0.85), f"sustained tone (sustain {sustain or 0:.2f})"),
            (2, _ramp(slope, -8, -3), "strong upper harmonics"),
            (1, has_vibrato, "vibrato"),
        ]),
        "Plucked strings (guitar, harp)": (pitched, [
            (3, _ramp(attack, 0.03, 0.006), f"sharp attack ({ms(attack)})"),
            (3, _ramp(sustain, 0.45, 0.1), f"tone decays freely (sustain {sustain or 0:.2f})"),
            (1, _band(t.inharmonicity, 0.5, 8, 1), "nearly harmonic partials"),
        ]),
        "Piano / keys": (pitched, [
            (3, _ramp(attack, 0.03, 0.006), f"hammer-like attack ({ms(attack)})"),
            (2, _band(sustain, 0.15, 0.6, 0.1), f"slow natural decay (sustain {sustain or 0:.2f})"),
            (2, _band(t.inharmonicity, 2, 25, 1.5), f"stretched partials ({t.inharmonicity or 0:.1f} cents)"),
            (1, 1.0 - has_vibrato, "no vibrato"),
        ]),
        "Wind (flute, clarinet, sax)": (pitched, [
            (2, _ramp(slope, -5, -12), "energy concentrated in the lowest harmonics"),
            (1, _ramp(odd_even, 3, 10), "odd harmonics dominate (clarinet-like)"),
            (2, _ramp(sustain, 0.6, 0.9), f"breath-sustained tone (sustain {sustain or 0:.2f})"),
            (2, _band(attack, 0.02, 0.15, 0.02), f"breathy onset ({ms(attack)})"),
        ]),
        "Synthesizer / electronic": (pitched, [
            (3, _ramp(t.inharmonicity, 1.0, 0.1), f"mathematically exact harmonics ({t.inharmonicity or 0:.2f} cents)"),
            (2, 1.0 - has_vibrato, "perfectly steady pitch"),
            (2, _ramp(sustain, 0.85, 0.98), f"flat sustain (sustain {sustain or 0:.2f})"),
        ]),
        "Bass (electric / double bass)": (pitched, [
            (4, _ramp(median_f0, 160, 70), f"low fundamental ({median_f0 or 0:.0f} Hz)"),
            (1, _ramp(t.spectral_centroid_hz, 1200, 400), f"dark spectrum (centroid {t.spectral_centroid_hz:.0f} Hz)"),
        ]),
    }

    scored = []
    for family, (gate, parts) in rules.items():
        total_w = sum(w for w, _, _ in parts)
        score = gate * sum(w * s for w, s, _ in parts) / total_w
        evidence = [text for w, s, text in sorted(parts, key=lambda p: -p[0] * p[1]) if s >= 0.5][:3]
        scored.append((score, family, evidence))
    scored.sort(reverse=True)
    runner_up = scored[1][0] if len(scored) > 1 else 0.0
    out = []
    for score, family, evidence in scored[:3]:
        if score <= 0.2:
            continue
        # Confidence grows with the rule score and with the margin over the alternatives.
        margin = score - runner_up if family == scored[0][1] else 0.0
        conf = min(MAX_CONFIDENCE, 0.8 * score * (0.6 + margin))
        out.append(InstrumentEstimate(family=family, confidence=round(float(conf), 3), evidence=evidence))
    return out
