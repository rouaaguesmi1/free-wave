"""Learned instrument-family recognition (a small network trained on NSynth).

The rule-based estimates in :mod:`timbre` explain themselves but are capped and coarse. This
module adds a second opinion: a one-hidden-layer network, run in plain numpy, trained on the
NSynth test split (4,096 isolated notes, CC BY 4.0, Engel et al. 2017) by
``scripts/train_instrument_model.py``. Training and inference share :func:`note_features`, so
the model always sees features computed exactly as they are computed here.

What it can and cannot know:

* It learned from **single notes of one instrument**, played in isolation. Notes in a mix also
  carry whatever else is sounding, so its answer on a band recording is weaker than on a solo.
* NSynth has no drum kits, so percussion stays with the rules.
* Its families are NSynth's eleven; "keyboard" covers acoustic and electric pianos and keyboard
  synthesizers alike.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from app.schemas.usr import LearnedFamily, LearnedInstruments, NoteEvent

MODEL_PATH = Path(__file__).with_name("nsynth_family_model.npz")
FEATURE_VERSION = 1

FEATURE_SR = 16000
N_FFT = 1024
HOP = 256
N_MELS = 40
HARMONICS = 8
MAX_WINDOW_S = 2.0
MIN_WINDOW_S = 0.2
MAX_NOTES = 24
SKIP_PERCUSSIVE = 0.6  # above this share of percussive energy the recording is mostly drums

LABELS = {
    "bass": "Bass",
    "brass": "Brass (trumpet, trombone, horn)",
    "flute": "Flute",
    "guitar": "Guitar",
    "keyboard": "Keyboard (piano, electric piano)",
    "mallet": "Mallet (marimba, xylophone, vibraphone)",
    "organ": "Organ",
    "reed": "Reed (clarinet, saxophone, oboe)",
    "string": "Bowed strings (violin, cello)",
    "synth_lead": "Synth lead",
    "vocal": "Voice",
}


# --------------------------------------------------------------------------- features


@lru_cache(maxsize=1)
def _mel_basis() -> np.ndarray:
    import librosa

    return librosa.filters.mel(sr=FEATURE_SR, n_fft=N_FFT, n_mels=N_MELS, fmin=30.0, fmax=8000.0)


def feature_names() -> list[str]:
    return ([f"mel_mean_{i}" for i in range(N_MELS)] + [f"mel_std_{i}" for i in range(N_MELS)]
            + ["centroid_over_f0", "centroid_spread", "bandwidth_over_f0", "rolloff_over_f0", "flatness",
               "flux", "zero_crossings"]
            + ["attack", "peak_time", "end_level", "decay_slope", "temporal_centroid"]
            + [f"harmonic_{k}" for k in range(2, HARMONICS + 1)]
            + ["pitch", "window"])


def note_features(y: np.ndarray, f0_hz: float) -> np.ndarray | None:
    """Feature vector for one note: ``y`` is mono audio at 16 kHz starting at the note's onset.

    Everything is relative (to the crop's peak, or to its fundamental), so recording level
    does not matter. Returns None for silence or a crop shorter than ``MIN_WINDOW_S``.
    """
    import librosa

    y = np.asarray(y, dtype=np.float64)
    if y.size < MIN_WINDOW_S * FEATURE_SR or not np.isfinite(y).all():
        return None
    peak = float(np.max(np.abs(y)))
    if peak < 1e-5 or not f0_hz or f0_hz <= 0:
        return None
    y = y / peak
    f0 = float(f0_hz)

    S = np.abs(librosa.stft(y, n_fft=N_FFT, hop_length=HOP, center=True)) ** 2
    energy = S.sum(axis=0) + 1e-12
    frame_db = 10 * np.log10(energy / energy.max())
    active = frame_db >= -50
    mel = 10 * np.log10(_mel_basis() @ S[:, active] + 1e-10)
    mel = np.maximum(mel - mel.max(), -80.0)
    mel_mean, mel_std = mel.mean(axis=1), mel.std(axis=1)

    freqs = np.linspace(0, FEATURE_SR / 2, S.shape[0])
    Sa = S[:, active]
    p = Sa / (Sa.sum(axis=0) + 1e-12)
    centroid = (freqs[:, None] * p).sum(axis=0)
    bandwidth = np.sqrt((((freqs[:, None] - centroid) ** 2) * p).sum(axis=0))
    rolloff = freqs[np.argmax(np.cumsum(p, axis=0) >= 0.85, axis=0)]
    flatness = np.exp(np.log(Sa + 1e-12).mean(axis=0)) / (Sa.mean(axis=0) + 1e-12)
    flux = np.abs(np.diff(mel, axis=1)).mean() if mel.shape[1] > 1 else 0.0
    zc = float(np.mean(np.abs(np.diff(np.signbit(y)))))
    log_c = np.log2(np.maximum(centroid, 1.0) / f0)
    shape = [float(np.median(log_c)), float(np.std(log_c)),
             float(np.log2(max(float(np.median(bandwidth)), 1.0) / f0)),
             float(np.log2(max(float(np.median(rolloff)), 1.0) / f0)),
             float(np.log10(np.median(flatness) + 1e-6)), float(flux), zc]

    # Envelope on a fine 4 ms grid: attack needs better than the STFT's 16 ms.
    fine = 64
    n = y.size // fine
    env = np.sqrt((y[: n * fine].reshape(n, fine) ** 2).mean(axis=1)) + 1e-9
    env_db = 20 * np.log10(env / env.max())
    peak_i = int(np.argmax(env_db))
    start_i = int(np.argmax(env_db >= -20))
    step = fine / FEATURE_SR
    tail = env_db[peak_i:]
    if tail.size >= 4:
        t = np.arange(tail.size) * step
        slope = float(np.polyfit(t, tail, 1)[0])
    else:
        slope = 0.0
    w = env**2
    tc = float((np.arange(n) * w).sum() / w.sum()) / n
    end_level = float(np.mean(env_db[-max(1, n // 10):]))
    envelope = [float(np.log10(max(peak_i - start_i, 0) * step + 1e-3)), peak_i / n,
                end_level / 80, float(np.clip(slope, -400, 50)) / 100, tc]

    # Harmonic levels relative to the fundamental, read from one long FFT of the crop.
    seg = y[: int(MAX_WINDOW_S * FEATURE_SR)]
    nfft = 1 << int(np.ceil(np.log2(seg.size * 2)))
    spec = 20 * np.log10(np.abs(np.fft.rfft(seg * np.hanning(seg.size), n=nfft)) + 1e-9)
    df = FEATURE_SR / nfft
    levels = []
    for k in range(1, HARMONICS + 1):
        target = k * f0
        if target * 1.03 >= FEATURE_SR / 2:
            levels.append(np.nan)
            continue
        lo, hi = int(target * 0.97 / df), int(target * 1.03 / df) + 1
        levels.append(float(spec[lo:max(hi, lo + 1)].max()))
    ref = levels[0] if np.isfinite(levels[0]) else float(np.nanmax(levels) if np.isfinite(levels).any() else 0)
    harmonics = [float(np.clip(v - ref, -80, 40)) / 40 if np.isfinite(v) else -2.0 for v in levels[1:]]

    pitch = [float(np.log2(f0 / 440.0)), float(np.log2(y.size / FEATURE_SR))]
    vec = np.concatenate([mel_mean / 40, mel_std / 20, shape, envelope, harmonics, pitch]).astype(np.float32)
    return vec if np.isfinite(vec).all() else None


def note_crop(samples: np.ndarray, sr: int, start_s: float, end_s: float) -> np.ndarray:
    """The 16 kHz crop the model reads for one note: from just before the onset to the end of
    the note plus a short tail, at most ``MAX_WINDOW_S``."""
    import librosa

    a = max(0, int((start_s - 0.01) * sr))
    length = min(MAX_WINDOW_S, max(end_s - start_s + 0.1, MIN_WINDOW_S))
    b = min(samples.size, a + int(length * sr))
    y = samples[a:b].astype(np.float32)
    if sr != FEATURE_SR and y.size:
        y = librosa.resample(y, orig_sr=sr, target_sr=FEATURE_SR)
    return y


# --------------------------------------------------------------------------- model


class Model:
    """A one-hidden-layer network with stored standardisation and a calibration temperature."""

    def __init__(self, arrays: dict[str, np.ndarray]):
        self.mean, self.std = arrays["mean"], arrays["std"]
        self.w1, self.b1, self.w2, self.b2 = arrays["w1"], arrays["b1"], arrays["w2"], arrays["b2"]
        self.temperature = float(arrays["temperature"])
        self.families = [str(f) for f in arrays["families"]]
        self.info = json.loads(str(arrays["info"]))

    def logits(self, x: np.ndarray) -> np.ndarray:
        h = np.maximum(0.0, ((x - self.mean) / self.std) @ self.w1 + self.b1)
        return h @ self.w2 + self.b2

    def probabilities(self, x: np.ndarray) -> np.ndarray:
        z = self.logits(np.atleast_2d(x)) / self.temperature
        z = z - z.max(axis=1, keepdims=True)
        e = np.exp(z)
        return e / e.sum(axis=1, keepdims=True)


@lru_cache(maxsize=1)
def load_model() -> Model | None:
    if not MODEL_PATH.exists():
        return None
    with np.load(MODEL_PATH, allow_pickle=False) as data:
        model = Model({k: data[k] for k in data.files})
    if model.info.get("feature_version") != FEATURE_VERSION or model.w1.shape[0] != len(feature_names()):
        return None
    return model


def _notes_for(notes: list[NoteEvent]) -> list[NoteEvent]:
    good = [n for n in notes if n.end_s - n.start_s >= 0.12 and n.confidence >= 0.3 and n.frequency_hz > 0]
    return sorted(good, key=lambda n: n.end_s - n.start_s, reverse=True)[:MAX_NOTES]


def recognise(samples: np.ndarray, sr: int, notes: list[NoteEvent], percussive: float) -> LearnedInstruments | None:
    """Average the model's family probabilities over the clearest notes of a recording.

    Returns None only when the model file is missing; otherwise an answer, empty when there
    is nothing it can judge (drums, or no clear notes), with the reason in ``note``.
    """
    model = load_model()
    if model is None:
        return None
    info = model.info
    if percussive >= SKIP_PERCUSSIVE:
        return LearnedInstruments(model=info["name"], families=[], notes_used=0, agreement=0.0,
                                  note="Mostly percussive, and the model was not trained on drums, so it "
                                       "gives no answer here. See the rule-based estimate.")
    rows = []
    for n in _notes_for(notes):
        f0 = n.frequency_hz * 2 ** (n.cents_offset / 1200)
        x = note_features(note_crop(samples, sr, n.start_s, n.end_s), f0)
        if x is not None:
            rows.append(x)
    if not rows:
        return LearnedInstruments(model=info["name"], families=[], notes_used=0, agreement=0.0,
                                  note="No clear pitched notes to read, so the model gives no answer here.")
    p = model.probabilities(np.stack(rows))
    mean = p.mean(axis=0)
    order = np.argsort(mean)[::-1]
    top = int(order[0])
    agreement = float(np.mean(p.argmax(axis=1) == top))
    families = [LearnedFamily(family=LABELS.get(model.families[i], model.families[i]),
                              probability=round(float(mean[i]), 3))
                for i in order[:3] if mean[i] >= 0.05]
    note = (f"A small network trained on {info['notes']:,} single notes from {info['instruments']} NSynth "
            f"instruments (CC BY 4.0). Tested on instruments it never heard, it named the right one of "
            f"{len(model.families)} families for {info['unseen_accuracy']:.0%} of single notes and "
            f"{info['unseen_recording_accuracy']:.0%} of instruments judged over many notes. In a mix each note "
            "also carries the other parts, so expect less.")
    return LearnedInstruments(model=info["name"], families=families, notes_used=len(rows),
                              agreement=round(agreement, 3), note=note)
