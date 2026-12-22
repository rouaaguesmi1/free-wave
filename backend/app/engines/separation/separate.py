"""Source separation.

Default (no extra dependencies): **spectral separation**
    * harmonic / percussive split by median-filtering HPSS (Fitzgerald 2010);
    * the harmonic part split into a bass band (< 250 Hz) and a melodic band (250 Hz – 6 kHz).
This splits *kinds of content* (tonal vs transient, low vs mid). It does not isolate
"the violin". The UI says so.

Optional: **Demucs** (htdemucs) when the ``demucs`` package is installed. It produces
vocals / drums / bass / other with a trained neural model. It needs PyTorch.

Long files are processed in overlapping chunks to bound memory.
"""

from __future__ import annotations

import importlib.util
import logging
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.core.errors import EngineUnavailableError
from app.engines.signal import blocks

logger = logging.getLogger("freewave.separation")

N_FFT = 2048
HOP = 512
CHUNK_S = 20.0
PAD_S = 1.0
MAX_SR = 44100


@dataclass
class StemAudio:
    name: str
    description: str
    signal: np.ndarray


def demucs_available() -> bool:
    return importlib.util.find_spec("demucs") is not None


def _hpss_chunk(x: np.ndarray, sr: int) -> dict[str, np.ndarray]:
    import librosa

    D = librosa.stft(x, n_fft=N_FFT, hop_length=HOP)
    H, P = librosa.decompose.hpss(D, margin=1.0)  # soft masks: H + P ≈ D (energy-preserving)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=N_FFT)
    bass_mask = (freqs < 250)[:, None]
    mel_mask = ((freqs >= 250) & (freqs < 6000))[:, None]

    def inv(X: np.ndarray) -> np.ndarray:
        return librosa.istft(X, hop_length=HOP, length=x.size)

    return {
        "harmonic": inv(H),
        "percussive": inv(P),
        "bass": inv(H * bass_mask),
        "melodic": inv(H * mel_mask),
    }


STEMS = {
    "harmonic": "Tonal, sustained content (melody, chords, vocals' vowels)",
    "percussive": "Transients and noise bursts (drums, plucks, consonants)",
    "bass": "Harmonic content below 250 Hz",
    "melodic": "Harmonic content 250 Hz – 6 kHz",
}


def spectral_separation_to_files(original: Path, folder: Path) -> tuple[int, dict[str, float]]:
    """Stream the original file through spectral separation into one 16-bit WAV per stem.

    Blocks are read, separated and written one at a time, so memory stays flat however long
    the recording is. Returns the stems' sample rate and their RMS levels in dBFS.
    """
    import soundfile as sf

    from app.engines.signal.decode import mono_blocks

    rate = min(int(sf.info(str(original)).samplerate), MAX_SR) if _sf_readable(original) else MAX_SR
    writers = {name: sf.SoundFile(str(folder / f"{name}.wav"), "w", samplerate=rate, channels=1, subtype="PCM_16")
               for name in STEMS}
    energy = dict.fromkeys(STEMS, 0.0)
    count = 0
    try:
        for y, a, b, _pos in mono_blocks(original, rate, block_s=CHUNK_S, pad_s=PAD_S):
            for name, stem in _hpss_chunk(y, rate).items():
                piece = np.clip(stem[a:b], -1.0, 1.0)
                writers[name].write(piece)
                energy[name] += float(np.sum(piece.astype(np.float64) ** 2))
            count += b - a
    finally:
        for w in writers.values():
            w.close()
    levels = {name: round(float(20 * np.log10(max(np.sqrt(e / max(count, 1)), 1e-9))), 2)
              for name, e in energy.items()}
    return rate, levels


def _sf_readable(path: Path) -> bool:
    import soundfile as sf

    try:
        sf.info(str(path))
        return True
    except Exception:
        return False


def spectral_separation(signal: np.ndarray, sr: int) -> list[StemAudio]:
    """In-memory variant (tests, short signals): same chunking as the streamed version."""
    chunk, pad = int(CHUNK_S * sr), int(PAD_S * sr)
    parts: dict[str, list[np.ndarray]] = {}
    for start in range(0, signal.size, chunk):
        a, b = max(0, start - pad), min(signal.size, start + chunk + pad)
        out = _hpss_chunk(signal[a:b], sr)
        keep_from = start - a
        keep_to = keep_from + min(chunk, signal.size - start)
        for name, y in out.items():
            parts.setdefault(name, []).append(y[keep_from:keep_to])
    return [StemAudio(name, desc, np.concatenate(parts[name]).astype(np.float32)) for name, desc in STEMS.items()]


def demucs_separation(original: Path) -> list[StemAudio] | None:
    if not demucs_available():
        raise EngineUnavailableError("Demucs is not installed. Run: pip install demucs (needs PyTorch).")
    import soundfile as sf

    tmp = Path(tempfile.mkdtemp(prefix="freewave-demucs-"))
    try:
        cmd = [sys.executable, "-m", "demucs", "-n", "htdemucs", "-o", str(tmp), str(original)]
        subprocess.run(cmd, check=True, capture_output=True, timeout=1800)
        stems_dir = next(tmp.glob(f"htdemucs/{original.stem}"))
        descriptions = {"vocals": "Singing / speech (neural model)", "drums": "Drum kit (neural model)",
                        "bass": "Bass instruments (neural model)", "other": "Everything else (neural model)"}
        stems = []
        for name, desc in descriptions.items():
            path = stems_dir / f"{name}.wav"
            if path.exists():
                data, _sr = sf.read(str(path), dtype="float32", always_2d=True)
                stems.append(StemAudio(name, desc, data.mean(axis=1)))
        return stems
    except subprocess.CalledProcessError as exc:
        logger.error("demucs failed: %s", exc.stderr.decode(errors="replace")[-2000:])
        raise EngineUnavailableError("Demucs failed to separate this file; see server logs.") from exc
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def rms_db(x: np.ndarray) -> float:
    return round(float(20 * np.log10(max(np.sqrt(blocks.mean_square(x)), 1e-9))), 2)
