"""Train the learned instrument-family model on the NSynth test split.

    python scripts/train_instrument_model.py features <nsynth-test folder> <cache.npz>
    python scripts/train_instrument_model.py evaluate <cache.npz> [report.json]
    python scripts/train_instrument_model.py train <cache.npz> [report.json]

Get the data (349.5 MB, CC BY 4.0) from
https://storage.googleapis.com/download.magenta.tensorflow.org/datasets/nsynth/nsynth-test.jsonwav.tar.gz
and unpack it anywhere: the folder holds ``examples.json`` and ``audio/``.

``features`` computes :func:`app.engines.instruments.learned.note_features` for every note,
cut to several lengths and mixed into chords, accompaniment and noise, because the notes the
app sees are short and rarely alone. ``evaluate`` holds out one instrument at a time (each is
tested by a model that never heard it) and fits the calibration temperature on those held-out
answers. ``train`` does that, then fits the final model on every instrument and writes it to
``app/engines/instruments/nsynth_family_model.npz``.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engines.instruments import learned  # noqa: E402

SEED = 7
# Chosen by a sweep of the held-out-instrument score (plan.md D42): wider and shorter-trained
# networks with heavy dropout and input noise generalise as well as any and are the least overconfident.
WINDOWS = (0.25, 0.5, 1.0, 2.0)
HIDDEN = 128
EPOCHS = 10
BATCH = 256
LR = 2e-3
WEIGHT_DECAY = 1e-3
DROPOUT = 0.5
INPUT_NOISE = 0.5
VERBOSE = True
KINDS = ("clean", "chord", "accompanied", "noisy")


def midi_hz(pitch: int) -> float:
    return 440.0 * 2 ** ((pitch - 69) / 12)


# --------------------------------------------------------------------------- features


def build_features(folder: Path, cache: Path) -> None:
    import soundfile as sf

    meta = json.loads((folder / "examples.json").read_text(encoding="utf-8"))
    keys = sorted(meta)
    rng = np.random.default_rng(SEED)
    audio: dict[str, np.ndarray] = {}

    def load(key: str) -> np.ndarray:
        if key not in audio:
            y, sr = sf.read(str(folder / "audio" / f"{key}.wav"), dtype="float32")
            assert sr == learned.FEATURE_SR, f"{key}: {sr} Hz"
            audio[key] = y
        return audio[key]

    by_instrument: dict[str, list[str]] = {}
    for k in keys:
        by_instrument.setdefault(meta[k]["instrument_str"], []).append(k)
    families = sorted({meta[k]["instrument_family_str"] for k in keys})
    instruments = sorted(by_instrument)

    def crop(y: np.ndarray, window: float) -> np.ndarray:
        lead = int(rng.uniform(0.0, 0.03) * learned.FEATURE_SR)  # onset detection is never exact
        body = y[: int(window * learned.FEATURE_SR)]
        return np.concatenate([np.zeros(lead, dtype=np.float32), body])[: body.size]

    rows, labels, groups, kinds, windows = [], [], [], [], []
    t0 = time.time()
    for i, k in enumerate(keys):
        m = meta[k]
        y, f0 = load(k), midi_hz(m["pitch"])
        same = by_instrument[m["instrument_str"]]
        variants: list[tuple[str, float, np.ndarray]] = [("clean", w, crop(y, w)) for w in WINDOWS]

        # Chord: the note plus one or two others of the same instrument within an octave.
        near = [o for o in same if o != k and abs(meta[o]["pitch"] - m["pitch"]) <= 12]
        w = float(rng.choice(WINDOWS))
        mix = y.copy()
        for o in rng.choice(near, size=min(len(near), int(rng.integers(1, 3))), replace=False) if near else []:
            mix = mix + rng.uniform(0.4, 1.0) * load(str(o))
        variants.append(("chord", w, crop(mix, w)))

        # Accompanied: another family underneath, 10 to 20 dB quieter.
        other = keys[int(rng.integers(len(keys)))]
        while meta[other]["instrument_family_str"] == m["instrument_family_str"]:
            other = keys[int(rng.integers(len(keys)))]
        o = load(other)
        gain = 10 ** (-rng.uniform(10, 20) / 20) * (np.sqrt(np.mean(y**2)) / (np.sqrt(np.mean(o**2)) + 1e-9))
        w = float(rng.choice(WINDOWS))
        variants.append(("accompanied", w, crop(y + gain * o, w)))

        # Noisy: white noise 20 to 40 dB below the note.
        w = float(rng.choice(WINDOWS))
        noise = rng.standard_normal(y.size).astype(np.float32) * np.sqrt(np.mean(y**2)) * 10 ** (-rng.uniform(20, 40) / 20)
        variants.append(("noisy", w, crop(y + noise, w)))

        for kind, w, z in variants:
            x = learned.note_features(z, f0)
            if x is None:
                continue
            rows.append(x)
            labels.append(families.index(m["instrument_family_str"]))
            groups.append(instruments.index(m["instrument_str"]))
            kinds.append(KINDS.index(kind))
            windows.append(w)
        if len(audio) > 600:
            audio.clear()
        if (i + 1) % 500 == 0:
            print(f"{i + 1}/{len(keys)} notes, {time.time() - t0:.0f} s", flush=True)

    np.savez_compressed(cache, x=np.stack(rows), y=np.array(labels), group=np.array(groups),
                        kind=np.array(kinds), window=np.array(windows, dtype=np.float32),
                        families=np.array(families), instruments=np.array(instruments),
                        feature_version=np.array(learned.FEATURE_VERSION))
    print(f"{len(rows)} rows from {len(keys)} notes in {time.time() - t0:.0f} s -> {cache}")


# --------------------------------------------------------------------------- network


def fit(x: np.ndarray, y: np.ndarray, n_classes: int, groups: np.ndarray, seed: int = SEED) -> dict[str, np.ndarray]:
    """One hidden ReLU layer, weighted cross-entropy, dropout, Adam.

    Every family weighs the same, and within a family every instrument weighs the same, so a
    family is not defined by whichever instrument happens to have the most notes.
    """
    rng = np.random.default_rng(seed)
    mean, std = x.mean(axis=0), x.std(axis=0) + 1e-6
    xs = (x - mean) / std
    n, d = xs.shape
    sample_w = np.zeros(n)
    present = np.unique(y)
    for c in present:
        in_class = y == c
        members = np.unique(groups[in_class])
        for g in members:
            rows = in_class & (groups == g)
            sample_w[rows] = 1.0 / (present.size * members.size * rows.sum())
    sample_w *= n  # mean weight 1
    params = {"w1": rng.normal(0, np.sqrt(2 / d), (d, HIDDEN)), "b1": np.zeros(HIDDEN),
              "w2": rng.normal(0, np.sqrt(1 / HIDDEN), (HIDDEN, n_classes)), "b2": np.zeros(n_classes)}
    m = {k: np.zeros_like(v) for k, v in params.items()}
    v = {k: np.zeros_like(p) for k, p in params.items()}
    step = 0
    for _epoch in range(EPOCHS):
        order = rng.permutation(n)
        for a in range(0, n, BATCH):
            idx = order[a:a + BATCH]
            xb, yb = xs[idx], y[idx]
            xb = xb + rng.normal(0, INPUT_NOISE, xb.shape)
            h_pre = xb @ params["w1"] + params["b1"]
            h = np.maximum(0, h_pre)
            mask = (rng.random(h.shape) >= DROPOUT) / (1 - DROPOUT)
            hd = h * mask
            z = hd @ params["w2"] + params["b2"]
            z -= z.max(axis=1, keepdims=True)
            p = np.exp(z)
            p /= p.sum(axis=1, keepdims=True)
            wb = sample_w[idx]
            g = p.copy()
            g[np.arange(idx.size), yb] -= 1
            g *= (wb / wb.sum())[:, None]
            grads = {"w2": hd.T @ g, "b2": g.sum(axis=0)}
            gh = (g @ params["w2"].T) * mask * (h_pre > 0)
            grads["w1"], grads["b1"] = xb.T @ gh, gh.sum(axis=0)
            step += 1
            for k in params:
                gk = grads[k] + (WEIGHT_DECAY * params[k] if k.startswith("w") else 0)
                m[k] = 0.9 * m[k] + 0.1 * gk
                v[k] = 0.999 * v[k] + 0.001 * gk**2
                params[k] -= LR * (m[k] / (1 - 0.9**step)) / (np.sqrt(v[k] / (1 - 0.999**step)) + 1e-8)
    return {"mean": mean, "std": std, **params}


def logits(net: dict[str, np.ndarray], x: np.ndarray) -> np.ndarray:
    h = np.maximum(0, ((x - net["mean"]) / net["std"]) @ net["w1"] + net["b1"])
    return h @ net["w2"] + net["b2"]


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


# --------------------------------------------------------------------------- evaluation


def evaluate(data: dict[str, np.ndarray]) -> dict:
    """Leave one instrument out: every instrument is judged by a model trained without it."""
    x, y, group, kind, window = data["x"], data["y"], data["group"], data["kind"], data["window"]
    families, instruments = [str(f) for f in data["families"]], [str(i) for i in data["instruments"]]
    nc = len(families)
    oof = np.zeros((x.shape[0], nc))
    t0 = time.time()
    for g in range(len(instruments)):
        test = group == g
        net = fit(x[~test], y[~test], nc, group[~test], seed=SEED + g)
        oof[test] = logits(net, x[test])
        if VERBOSE:
            print(f"held out {instruments[g]:28s} {time.time() - t0:5.0f} s", flush=True)

    temps = np.exp(np.linspace(np.log(0.5), np.log(8), 60))
    nll = [float(-np.log(softmax(oof / t)[np.arange(y.size), y] + 1e-12).mean()) for t in temps]
    temperature = float(temps[int(np.argmin(nll))])
    prob = softmax(oof / temperature)
    pred = prob.argmax(axis=1)

    def recall_table(sel: np.ndarray) -> tuple[float, float, dict[str, float]]:
        per = {f: float(np.mean(pred[sel & (y == c)] == c)) for c, f in enumerate(families) if (sel & (y == c)).any()}
        return float(np.mean(pred[sel] == y[sel])), float(np.mean(list(per.values()))), per

    clean = kind == 0
    acc, bal, per_family = recall_table(clean)
    by_window = {f"{w:g}s": recall_table(clean & np.isclose(window, w))[0] for w in WINDOWS}
    by_kind = {k: recall_table(kind == i)[0] for i, k in enumerate(KINDS)}
    confusion = np.zeros((nc, nc), dtype=int)
    for t, p in zip(y[clean], pred[clean]):
        confusion[t, p] += 1

    # What the app does: average the probabilities over a recording's notes (up to 24).
    rng = np.random.default_rng(SEED)
    hits, per_instrument = [], {}
    for g, name in enumerate(instruments):
        rows = np.flatnonzero((group == g) & clean)
        trials = []
        for _ in range(20):
            pick = rng.choice(rows, size=min(24, rows.size), replace=False)
            trials.append(int(prob[pick].mean(axis=0).argmax() == y[rows[0]]))
        per_instrument[name] = float(np.mean(trials))
        hits.extend(trials)
    return {
        "temperature": round(temperature, 3),
        "note_accuracy": round(acc, 4),
        "note_balanced_accuracy": round(bal, 4),
        "note_recall_by_family": {k: round(v, 3) for k, v in per_family.items()},
        "note_accuracy_by_window": {k: round(v, 4) for k, v in by_window.items()},
        "note_accuracy_by_kind": {k: round(v, 4) for k, v in by_kind.items()},
        "recording_accuracy": round(float(np.mean(hits)), 4),
        "recording_accuracy_by_instrument": {k: round(v, 3) for k, v in per_instrument.items()},
        "confusion_rows_true_cols_predicted": confusion.tolist(),
        "families": families,
        "seconds": round(time.time() - t0),
    }


def train(data: dict[str, np.ndarray], report: dict) -> Path:
    families = [str(f) for f in data["families"]]
    net = fit(data["x"], data["y"], len(families), data["group"])
    info = {
        "name": "nsynth-mlp-1",
        "feature_version": learned.FEATURE_VERSION,
        "dataset": "NSynth test split (Engel et al. 2017), CC BY 4.0",
        "notes": int(np.sum(data["kind"] == 0) // len(WINDOWS)),
        "instruments": len(data["instruments"]),
        "rows": int(data["x"].shape[0]),
        "hidden": HIDDEN,
        "epochs": EPOCHS,
        "unseen_accuracy": report["note_accuracy"],
        "unseen_balanced_accuracy": report["note_balanced_accuracy"],
        "unseen_recording_accuracy": report["recording_accuracy"],
    }
    out = learned.MODEL_PATH
    np.savez_compressed(out, **{k: v.astype(np.float32) for k, v in net.items()},
                        temperature=np.array(report["temperature"], dtype=np.float32),
                        families=np.array(families), info=np.array(json.dumps(info)))
    return out


def main(argv: list[str]) -> None:
    if len(argv) >= 3 and argv[0] == "features":
        build_features(Path(argv[1]), Path(argv[2]))
        return
    if len(argv) >= 2 and argv[0] in ("evaluate", "train"):
        with np.load(argv[1], allow_pickle=False) as f:
            data = {k: f[k] for k in f.files}
        if int(data["feature_version"]) != learned.FEATURE_VERSION:
            raise SystemExit("The feature cache is from an older feature version: run `features` again.")
        report = evaluate(data)
        summary = {k: v for k, v in report.items() if not isinstance(v, (dict, list))}
        print(json.dumps(summary, indent=2))
        print(json.dumps(report["note_recall_by_family"], indent=2))
        if len(argv) >= 3:
            Path(argv[2]).write_text(json.dumps(report, indent=2), encoding="utf-8")
        if argv[0] == "train":
            print("wrote", train(data, report))
        return
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
