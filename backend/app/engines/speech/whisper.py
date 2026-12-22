"""Speech-to-text with Whisper, run locally through faster-whisper (CTranslate2, int8 on the CPU).

Optional: install with ``pip install -r requirements-speech.txt``. Audio never leaves the machine;
the model itself is downloaded once from Hugging Face the first time a size is used, after a
free-space check, and cached in the Hugging Face cache folder.

Free-Wave hands Whisper its own decoded samples, resampled to 16 kHz, rather than a file path:
the decoder is already tested on every supported format, and faster-whisper's PyAV decoder is
not compatible with every PyAV release (plan.md D33).

Silero voice-activity detection (bundled with faster-whisper) skips silences, which keeps Whisper
from inventing text over long pauses.
"""

from __future__ import annotations

import importlib.util
import logging
import threading
from collections.abc import Callable
from pathlib import Path

import numpy as np

from app.core.errors import EngineUnavailableError, FreeWaveError
from app.schemas.usr import SpeechSegment, SpeechTranscript, SpokenWord

logger = logging.getLogger("freewave.speech")

WHISPER_SR = 16000
# Download sizes of the CTranslate2 conversions (Systran/faster-whisper-*), in MB.
MODELS: dict[str, int] = {"tiny": 75, "base": 145, "small": 484}
DEFAULT_MODEL = "base"
INSTALL_HINT = ("Speech-to-text needs the optional faster-whisper engine. In backend/, run "
                "pip install -r requirements-speech.txt, then restart the server.")
NOTE = ("Transcribed on this machine by Whisper ({model}). Words in a faint colour were heard with low "
        "confidence. Whisper can mishear names and rare words, and in a noisy or musical recording it may "
        "write words that were not said.")

_models: dict[str, object] = {}
_lock = threading.Lock()


def available() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


def languages() -> tuple[str, ...]:
    """Language codes Whisper accepts (empty when the engine is not installed)."""
    if not available():
        return ()
    from faster_whisper.tokenizer import _LANGUAGE_CODES

    return tuple(_LANGUAGE_CODES)


def cache_dir() -> Path:
    try:
        from huggingface_hub import constants
    except ImportError:  # the engine is not installed: where it would download to
        return Path.home() / ".cache" / "huggingface" / "hub"
    return Path(constants.HF_HUB_CACHE)


def downloaded(name: str) -> bool:
    if not available():
        return False
    from faster_whisper.utils import download_model

    try:
        download_model(name, local_files_only=True)
        return True
    except Exception:  # not in the cache (the hub raises several kinds of error for that)
        return False


def engines() -> dict:
    """What the interface needs to offer the choice of model."""
    ok = available()
    return {
        "available": ok,
        "install_hint": None if ok else INSTALL_HINT,
        "default_model": DEFAULT_MODEL,
        "models": [{"name": n, "size_mb": mb, "downloaded": downloaded(n)} for n, mb in MODELS.items()],
    }


def _load(name: str):
    if name not in MODELS:
        raise FreeWaveError(f"Unknown Whisper model '{name}'. Choose one of: {', '.join(MODELS)}.")
    if not available():
        raise EngineUnavailableError(INSTALL_HINT)
    with _lock:
        if name in _models:
            return _models[name]
        if not downloaded(name):
            from app.core import storage

            storage.require_space(MODELS[name] * 2**20, f"download the Whisper {name} model", cache_dir())
            logger.info("downloading whisper model=%s (%d MB)", name, MODELS[name])
        from faster_whisper import WhisperModel

        try:
            model = WhisperModel(name, device="cpu", compute_type="int8")
        except OSError as exc:
            raise EngineUnavailableError(
                f"The Whisper {name} model could not be loaded ({exc.__class__.__name__}). It is downloaded once "
                "from Hugging Face the first time it is used: check the internet connection and try again."
            ) from exc
        except Exception as exc:  # network and hub errors while downloading
            raise EngineUnavailableError(
                f"The Whisper {name} model could not be downloaded ({exc.__class__.__name__}). It is downloaded "
                "once from Hugging Face the first time it is used: check the internet connection and try again."
            ) from exc
        _models[name] = model
        return model


def to_16k(samples: np.ndarray, sr: int) -> np.ndarray:
    import librosa

    if sr == WHISPER_SR:
        return samples.astype(np.float32, copy=False)
    return librosa.resample(samples, orig_sr=sr, target_sr=WHISPER_SR).astype(np.float32)


def _confidence(avg_logprob: float) -> float:
    return round(float(np.clip(np.exp(avg_logprob), 0.0, 1.0)), 3)


def transcribe(samples: np.ndarray, sr: int, *, model: str = DEFAULT_MODEL, language: str | None = None,
               progress: Callable[[float], None] | None = None) -> SpeechTranscript:
    """Transcribe speech. ``progress`` receives the seconds of audio done so far."""
    whisper = _load(model)
    audio = to_16k(samples, sr)
    segments_iter, info = whisper.transcribe(audio, language=language or None, vad_filter=True,
                                             word_timestamps=True, beam_size=5)
    segments: list[SpeechSegment] = []
    for seg in segments_iter:  # a generator: decoding happens as it is consumed
        words = [SpokenWord(start_s=round(float(w.start), 3), end_s=round(float(w.end), 3), text=w.word.strip(),
                            confidence=round(float(np.clip(w.probability, 0, 1)), 3))
                 for w in (seg.words or []) if w.word.strip()]
        text = seg.text.strip()
        if text:
            segments.append(SpeechSegment(start_s=round(float(seg.start), 3), end_s=round(float(seg.end), 3),
                                          text=text, confidence=_confidence(seg.avg_logprob), words=words))
        if progress:
            progress(float(seg.end))
    return SpeechTranscript(
        engine="faster-whisper", model=model, language=info.language,
        language_confidence=None if language else round(float(info.language_probability), 3),
        text=" ".join(s.text for s in segments), segments=segments, note=NOTE.format(model=model),
    )


# --------------------------------------------------------------------------- export


def _stamp(t: float, sep: str) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def to_text(t: SpeechTranscript) -> str:
    return "\n".join(s.text for s in t.segments) + "\n"


def to_srt(t: SpeechTranscript) -> str:
    blocks = [f"{i}\n{_stamp(s.start_s, ',')} --> {_stamp(s.end_s, ',')}\n{s.text}\n"
              for i, s in enumerate(t.segments, 1)]
    return "\n".join(blocks)


def to_vtt(t: SpeechTranscript) -> str:
    cues = [f"{_stamp(s.start_s, '.')} --> {_stamp(s.end_s, '.')}\n{s.text}\n" for s in t.segments]
    return "WEBVTT\n\n" + "\n".join(cues)
