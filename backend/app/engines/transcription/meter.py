"""Meter: how the tracked beats group into bars, and whether they split in two or in three.

* **Grouping (3 or 4 beats).** Each beat gets four kinds of evidence that a bar starts there:
  a chord change, a bass note, a jump in low-frequency energy (a kick drum, a bass), and the
  strength of the onset. For every grouping and every
  phase, the evidence on the candidate downbeats is compared with the rest; the grouping
  whose downbeats stand out most wins, and its phase says where bar 1 starts.
* **Subdivision (simple or compound).** The onsets inside each beat are tested for how well
  they line up on thirds of the beat, and on halves or quarters. The test ignores where the
  beat itself was placed, so a tracker running a little late or early does not tip it. The
  piece is compound when nearly every beat that can be judged splits in three.

2/4 is reported as 4/4, and 12/8 as 6/8: from the audio alone the difference is a matter of
where the barlines are drawn, not of what is heard.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass

import numpy as np

from app.schemas.usr import ChordEvent, Meter, NoteEvent

MIN_BEATS = 8  # two bars of 4: fewer beats say nothing about grouping
ON_BEAT_FRAC = 0.12  # onsets this close to a beat (as a fraction of the beat) are on it
VOTE_MARGIN = 0.03  # used by the score: how much better a beat must fit thirds to be written as a triplet
SPLIT_MARGIN = 0.15  # a beat splits in three (or two) when that alignment beats the other by this much
COMPOUND_SHARE = 0.65  # of the beats that can be judged, for compound time
MIN_JUDGED = 6  # beats judged to split in three: a few triplets in 4/4 are not compound time
WEIGHTS = {"change": 1.0, "bass": 0.7, "low": 0.7, "accent": 0.5}
LOW_HZ = 150.0  # kick drums and bass notes live below this
LOW_WINDOW_S = 0.07
LOW_MAX_DB = 30.0
BINARY = (0.25, 0.5, 0.75)
TERNARY = (1 / 3, 2 / 3)


@dataclass
class Subdivision:
    compound: bool
    ternary_beats: int
    binary_beats: int


def place_in_beat(t: float, beats: np.ndarray) -> tuple[int, float] | None:
    """(beat index, fraction of the beat) for a time between the first and last beat."""
    k = bisect.bisect_right(beats, t) - 1
    if k < 0 or k >= beats.size - 1:
        return None
    return k, (t - beats[k]) / (beats[k + 1] - beats[k])


def split_of(fracs: list[float]) -> int:
    """3 if the onsets within one beat line up on thirds, 2 on halves or quarters, 0 if unclear.

    For each grid, the onsets' positions are wrapped onto a circle that turns once per grid step;
    if they all sit at the same point of the grid, their mean vector is long. Moving every onset
    by the same amount turns the vector without shortening it, so a late beat does not matter.
    """
    if len(fracs) < 2:
        return 0
    z = np.exp(2j * np.pi * np.asarray(fracs))
    r2, r3, r4 = (float(abs((z ** k).mean())) for k in (2, 3, 4))
    if r3 > max(r2, r4) + SPLIT_MARGIN:
        return 3
    if max(r2, r4) > r3 + SPLIT_MARGIN:
        return 2
    return 0


def subdivision(onset_groups: list[list[float]], beats: np.ndarray) -> Subdivision:
    """Judge each beat's split separately for each source of onsets (detected onsets, melody notes,
    accompaniment notes), then pool the verdicts. Each source has its own steady lag, which the
    split test ignores, but mixing sources inside one beat would blur them together."""
    period = float(np.median(np.diff(beats)))
    t3 = b2 = 0
    for group in onset_groups:
        per_beat: dict[int, list[float]] = {}
        for t in group:
            placed = place_in_beat(t + ON_BEAT_FRAC * period, beats)  # an onset just before a beat belongs to it
            if placed is not None:
                per_beat.setdefault(placed[0], []).append(placed[1] - ON_BEAT_FRAC)
        splits = [split_of(f) for f in per_beat.values()]
        t3 += splits.count(3)
        b2 += splits.count(2)
    compound = t3 >= MIN_JUDGED and t3 >= COMPOUND_SHARE * (t3 + b2)
    return Subdivision(compound, t3, b2)


def low_jumps(samples: np.ndarray, sr: int, beats: np.ndarray) -> np.ndarray:
    """Rise in energy below LOW_HZ across each beat, 70 ms after vs. before, in dB (0 to 30).

    Measured against a floor of 1 % of the typical after-beat energy: the quiet before a hit is
    often near digital silence, and dividing by it would turn any leakage into a huge jump.
    """
    w = int(LOW_WINDOW_S * sr)
    window = np.hanning(w)
    band = np.fft.rfftfreq(w, 1 / sr) < LOW_HZ

    def low_energy(a: int) -> float:
        seg = samples[max(0, a):a + w]
        if seg.size < w:
            return 0.0
        return float((np.abs(np.fft.rfft(seg * window))[band] ** 2).sum())

    idx = np.round(beats * sr).astype(int)
    before = np.array([low_energy(i - w - w // 4) for i in idx])
    after = np.array([low_energy(i - w // 8) for i in idx])
    floor = 0.01 * after.mean() + 1e-12
    return np.clip(10 * np.log10((after + floor) / (before + floor)), 0.0, LOW_MAX_DB)


def beat_evidence(beats: np.ndarray, onset_env: np.ndarray, env_rate: float, notes: list[NoteEvent],
                  chords: list[ChordEvent], samples: np.ndarray | None = None,
                  sr: int | None = None) -> dict[str, np.ndarray]:
    """Per beat: chord change (0/1), bass onset (0/1), low-frequency jump (dB) and onset strength."""
    n = beats.size
    period = float(np.median(np.diff(beats)))
    tol = period / 6

    accent = np.zeros(n)
    if onset_env.size:
        half = max(1, int(round(0.07 * env_rate)))
        for k, b in enumerate(beats):
            f = int(round(b * env_rate))
            window = onset_env[max(0, f - half):f + half + 1]
            accent[k] = float(window.max()) if window.size else 0.0

    change = np.zeros(n)
    prev = None
    for ch in chords:
        if ch.label == "N":
            prev = None
            continue
        if ch.label != prev:
            k = int(np.argmin(np.abs(beats - ch.start_s)))
            if abs(beats[k] - ch.start_s) <= period / 4:
                change[k] = 1.0
        prev = ch.label

    bass = np.zeros(n)
    pool = [nt for nt in notes if nt.voice == "accompaniment"] or notes
    if pool:
        # The bass register: up to a fifth above the lowest notes (chord tones usually outnumber them).
        low = np.percentile([nt.midi for nt in pool], 10) + 7
        for nt in pool:
            if nt.midi <= low:
                k = int(np.argmin(np.abs(beats - nt.start_s)))
                if abs(beats[k] - nt.start_s) <= tol:
                    bass[k] = 1.0
    low = low_jumps(samples, sr, beats) if samples is not None and sr else np.zeros(n)
    return {"change": change, "bass": bass, "low": low, "accent": accent}


def grouping_scores(evidence: dict[str, np.ndarray], m: int) -> list[float]:
    """Score of each phase p for bars of m beats: how much more evidence falls on beats
    p, p+m, p+2m… than on the others, in units of each kind of evidence's spread."""
    n = next(iter(evidence.values())).size
    idx = np.arange(n)
    scores = []
    for p in range(m):
        on = idx % m == p
        total = 0.0
        for name, f in evidence.items():
            spread = f.std()
            if spread < 1e-9 or on.all() or not on.any():
                continue
            total += WEIGHTS[name] * (f[on].mean() - f[~on].mean()) / spread
        scores.append(total)
    return scores


def estimate_meter(beats_s: list[float], onset_env: np.ndarray, env_rate: float, notes: list[NoteEvent],
                   chords: list[ChordEvent], onset_groups: list[list[float]] | None = None,
                   samples: np.ndarray | None = None, sr: int | None = None) -> Meter | None:
    """``onset_groups``: onset times from separate sources (detected onsets, melody notes,
    accompaniment notes); by default the melody and accompaniment note starts."""
    beats = np.asarray(beats_s, dtype=float)
    if beats.size < MIN_BEATS:
        return None
    if onset_groups is None:
        onset_groups = [[nt.start_s for nt in notes if nt.voice == v] for v in ("melody", "accompaniment")]
    sub = subdivision(onset_groups, beats)
    evidence = beat_evidence(beats, onset_env, env_rate, notes, chords, samples, sr)
    candidates = (2, 3) if sub.compound else (3, 4)
    results = {m: grouping_scores(evidence, m) for m in candidates}
    best = {m: (max(s), int(np.argmax(s))) for m, s in results.items()}
    # Ties go to the more common grouping: 4/4 in simple time, 6/8 in compound.
    preferred = candidates[1] if not sub.compound else candidates[0]
    other = candidates[0] if preferred == candidates[1] else candidates[1]
    m = other if best[other][0] > best[preferred][0] + 0.1 else preferred
    score, phase = best[m]
    margin = score - best[other if m == preferred else preferred][0]
    # How clearly bar 1 is placed: a kick on beats 1 and 3 alone cannot tell them apart.
    runner_up = sorted(results[m])[-2]
    placement = float(np.tanh(2 * (score - runner_up)))

    used = sum(WEIGHTS[k] for k, f in evidence.items() if f.std() > 1e-9)
    strength = score / used if used else 0.0
    grouping = 0.25 + 0.35 * np.tanh(margin) + 0.3 * np.tanh(2 * strength)
    confidence = float(np.clip(grouping * (0.5 + 0.5 * placement), 0.05, 0.9))
    if sub.compound:
        numerator, denominator = 3 * m, 8
    else:
        numerator, denominator = m, 4

    on = np.arange(beats.size) % m == phase
    reasons = []
    ch = evidence["change"]
    if ch.sum() >= 2:
        reasons.append(f"chords change on beat 1 in {int(ch[on].sum())} of {int(ch.sum())} changes")
    bs = evidence["bass"]
    if bs.sum() >= 2:
        reasons.append(f"low notes start on beat 1 in {int(bs[on].sum())} of {int(bs.sum())} cases")
    lo = evidence["low"]
    if lo.std() > 1e-9:
        reasons.append(f"low-frequency energy (kick drum, bass) rises {lo[on].mean():.0f} dB on beat 1 "
                       f"against {lo[~on].mean():.0f} dB on the others")
    ac = evidence["accent"]
    if ac.std() > 1e-9:
        ratio = ac[on].mean() / max(ac[~on].mean(), 1e-9)
        reasons.append(f"onsets on beat 1 are {ratio:.1f}× as strong as on the other beats")
    judged = sub.ternary_beats + sub.binary_beats
    if judged >= MIN_JUDGED or sub.ternary_beats:  # "1 of 1 beats split in two" says nothing
        reasons.append(
            f"{sub.ternary_beats} of {judged} beats split in three (compound time)" if sub.compound else
            f"{sub.binary_beats} of {judged} beats split in two"
            + (f", {sub.ternary_beats} in three (written as triplets)" if sub.ternary_beats else "")
        )
    return Meter(numerator=numerator, denominator=denominator, beats_per_bar=m,
                 subdivision="compound" if sub.compound else "simple",
                 first_downbeat_s=round(float(beats[phase]), 4), confidence=round(confidence, 3),
                 evidence=reasons)
