"""Analysis pipeline: runs engine stages and folds their results into the USR.

Each stage reads the mono analysis signal plus the USR built so far, and writes one
section of the USR. Stages declare their dependencies; asking for ``emotion`` runs
everything it needs first. Results persist in ``usr.json``, so stages already completed
are skipped unless ``force`` is set.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from app.core import storage
from app.engines.signal import analysis
from app.schemas.usr import USR, ArtifactRef, Stage

logger = logging.getLogger("freewave.pipeline")


@dataclass
class Context:
    usr: USR
    samples: np.ndarray
    sr: int
    scratch: dict  # per-run intermediate values shared between stages (e.g. raw f0)


StageFn = Callable[[Context], None]

STAGES: dict[str, tuple[list[str], StageFn]] = {}
# Run only when asked for (a lab button), never by "Analyse everything".
ON_DEMAND = ("separation", "voice", "speech")


def stage(name: str, depends: list[str] | None = None):
    def register(fn: StageFn) -> StageFn:
        STAGES[name] = (depends or [], fn)
        return fn

    return register


# --------------------------------------------------------------------------- stages


@stage("signal")
def _signal(ctx: Context) -> None:
    ctx.usr.audio_features = analysis.frame_features(ctx.samples, ctx.sr)


def get_raw_f0(ctx: Context):
    """Raw (full-resolution) pYIN output: from this run, the on-disk cache, or computed."""
    from app.engines.pitch.pyin import RawF0, raw_f0

    if "f0" in ctx.scratch:
        return ctx.scratch["f0"]
    path = storage.cache_dir(ctx.usr.metadata.audio_id) / "f0.npz"
    if path.exists():
        data = np.load(path)
        raw = RawF0(f0=data["f0"], voiced_prob=data["prob"], frame_rate=float(data["rate"]))
    else:
        raw = raw_f0(ctx.samples, ctx.sr)
        np.savez(path, f0=raw.f0, prob=raw.voiced_prob, rate=raw.frame_rate)
    ctx.scratch["f0"] = raw
    return raw


UNPITCHED_PERCUSSIVE_RATIO = 0.85


def get_onset_envelope(ctx: Context) -> np.ndarray:
    if "onset_env" not in ctx.scratch:
        from app.engines.transcription.theory import onset_envelope

        ctx.scratch["onset_env"] = onset_envelope(ctx.samples, ctx.sr)
    return ctx.scratch["onset_env"]


def get_harmonic(ctx: Context) -> np.ndarray:
    """HPSS harmonic part; the same pass yields the percussive ratio (cached in scratch)."""
    if "harmonic" not in ctx.scratch:
        from app.engines.instruments.timbre import harmonic_and_percussive_ratio

        ctx.scratch["harmonic"], ratio = harmonic_and_percussive_ratio(ctx.samples, ctx.sr)
        ctx.scratch.setdefault("percussive_ratio", ratio)
    return ctx.scratch["harmonic"]


def get_percussive_ratio(ctx: Context) -> float:
    if "percussive_ratio" not in ctx.scratch:
        from app.engines.instruments.timbre import percussive_ratio

        ctx.scratch["percussive_ratio"] = percussive_ratio(ctx.samples)
    return ctx.scratch["percussive_ratio"]


@stage("frequency", depends=["signal"])
def _frequency(ctx: Context) -> None:
    from app.engines.pitch.pyin import harmonic_series, to_track
    from app.schemas.usr import SpectralPeak

    spec = analysis.spectrum(ctx.samples, ctx.sr, peaks=12, a4_hz=ctx.usr.musical_features.tuning.a4_hz)
    ctx.usr.frequency.dominant_peaks = [SpectralPeak(**p) for p in spec["peaks"]]
    track = to_track(get_raw_f0(ctx))
    ctx.usr.frequency.fundamental_frequencies = track
    ctx.usr.frequency.harmonics = harmonic_series(ctx.samples, ctx.sr, track.median_hz)
    ctx.usr.frequency.spectrogram = ArtifactRef(
        name="spectrogram", url=f"/api/audio/{ctx.usr.metadata.audio_id}/spectrogram",
        media_type="application/json", description="STFT magnitude (uint8, base64)",
    )


@stage("musical", depends=["frequency"])
def _musical(ctx: Context) -> None:
    import librosa

    from app.engines.transcription import meter, polyphony, segment, theory

    mf = ctx.usr.musical_features
    a4 = mf.tuning.a4_hz
    raw = get_raw_f0(ctx)

    env = get_onset_envelope(ctx)
    onsets = librosa.onset.onset_detect(onset_envelope=env, sr=ctx.sr, hop_length=theory.HOP)
    melody = segment.segment_notes(raw, ctx.samples, ctx.sr, a4_hz=a4, onset_frames=onsets)
    # The melody's note starts help the tempo: soft attacks barely show in the onset envelope.
    tempo, beats = theory.estimate_tempo(ctx.samples, ctx.sr, onset_env=env,
                                         note_onsets_s=[n.start_s for n in melody])
    mf.tempo, mf.beats_s = tempo, beats

    # Harmony is read from the harmonic (HPSS) component, so drums don't smear the chroma.
    # Predominantly percussive recordings get no key or chords: a pitch class read off a
    # kick drum's sweep is not harmony.
    harmonic = get_harmonic(ctx)
    perc = get_percussive_ratio(ctx)
    acc = None
    if perc >= UNPITCHED_PERCUSSIVE_RATIO:
        harmonic = None
        ctx.scratch.pop("harmonic", None)
        mf.key, mf.chords = None, []
    else:
        chroma = theory.chroma(harmonic, ctx.sr)
        rms = theory.rms(harmonic, ctx.sr)
        n = min(chroma.shape[1], rms.size)
        mf.key = theory.estimate_key(chroma[:, :n], rms[:n])
        flats = bool(mf.key and "b" in mf.key.tonic)
        # Chords are read from the accompaniment: the tracked melody is notched out first.
        acc = theory.remove_melody(harmonic, ctx.sr, raw.f0, raw.frame_rate)
        acc_chroma = theory.chroma(acc, ctx.sr)
        acc_rms = theory.rms(acc, ctx.sr)
        mf.chords = theory.estimate_chords(chroma, ctx.sr, beats, ctx.usr.metadata.duration_s, rms=rms,
                                           flats=flats, accompaniment=(acc_chroma, acc_rms))

    # Notes under the melody (chords, bass), read from the same melody-removed signal as the chords.
    accompaniment = (polyphony.accompaniment_notes(acc, harmonic, ctx.sr, melody, a4_hz=a4, onset_frames=onsets)
                     if acc is not None else [])
    mf.notes = sorted(melody + accompaniment, key=lambda n: (n.start_s, n.midi))
    # Meter: where the bars start, and whether beats split in two or three. Each source of onsets
    # (the onset detector, the melody, the accompaniment) is judged on its own: each has its own lag.
    groups = [librosa.frames_to_time(onsets, sr=ctx.sr, hop_length=theory.HOP).tolist(),
              [n.start_s for n in melody], [n.start_s for n in accompaniment]]
    mf.meter = (meter.estimate_meter(beats, env, ctx.sr / theory.HOP, mf.notes, mf.chords, onset_groups=groups,
                                     samples=ctx.samples, sr=ctx.sr)
                if tempo else None)
    mf.edited_notes = None  # corrections refer to the previous transcription
    mf.tuning.estimated_deviation_cents = segment.tuning_deviation_cents(raw, a4)
    mf.transcription_method = ("melody: pyin + semitone segmentation + onset splitting; accompaniment: "
                               "harmonic-template NMF on the melody-removed signal")
    mf.polyphony_note = (
        "Polyphonic transcription: the melody is tracked note by note, and chords and bass under it are "
        "read from the recording with the melody removed. Dense or reverberant mixes can add or miss "
        "inner notes; you can correct them below."
        if accompaniment else
        "A single line: nothing sounded under the melody, so there are no accompaniment notes."
        if melody else None
    )
    if perc >= UNPITCHED_PERCUSSIVE_RATIO:
        mf.polyphony_note = (f"This recording is {perc:.0%} percussive energy, so key, chords and "
                             "accompaniment notes are not estimated. Pitch read from drums is not harmony.")


@stage("timbre", depends=["musical"])
def _timbre(ctx: Context) -> None:
    import librosa

    from app.engines.instruments import learned, timbre

    af = ctx.usr.audio_features
    f0 = ctx.usr.frequency.fundamental_frequencies
    onsets = librosa.onset.onset_detect(onset_envelope=get_onset_envelope(ctx), sr=ctx.sr, hop_length=512,
                                        units="time", backtrack=True)
    profile = timbre.build_profile(
        ctx.samples, ctx.sr, get_raw_f0(ctx), ctx.usr.musical_features.melody(), [float(t) for t in onsets],
        af.spectral_centroid.mean if af else 0.0, af.spectral_flatness.mean if af else 0.0,
        perc_ratio=get_percussive_ratio(ctx),
    )
    ctx.usr.timbre = profile
    ctx.usr.instruments = timbre.estimate_families(
        profile, f0.voiced_fraction if f0 else 0.0, f0.median_hz if f0 else None
    )
    # A second opinion from the trained model, on the same notes; the rules stay beside it.
    ctx.usr.instruments_learned = learned.recognise(
        ctx.samples, ctx.sr, ctx.usr.musical_features.melody(), profile.percussive_ratio
    )


@stage("emotion", depends=["timbre"])
def _emotion(ctx: Context) -> None:
    from app.engines.emotion.mood import estimate

    ctx.usr.emotional_features = estimate(ctx.usr)


@stage("visual", depends=["emotion"])
def _visual(ctx: Context) -> None:
    from app.engines.visualization.mapping import visual_parameters

    ctx.usr.visual_parameters = visual_parameters(ctx.usr)


@stage("voice", depends=["frequency"])
def _voice(ctx: Context) -> None:
    from app.engines.voice.analysis import analyse

    ctx.usr.voice = analyse(ctx.samples, ctx.sr, get_raw_f0(ctx))


@stage("speech")
def _speech(ctx: Context) -> None:
    from app.engines.speech import whisper

    ctx.usr.speech = whisper.transcribe(ctx.samples, ctx.sr, model=whisper.DEFAULT_MODEL)


def run_speech(audio_id: str, *, model: str, language: str | None = None,
               progress: Callable[[str, int, int], None] | None = None) -> USR:
    """Transcribe the recording's speech (an optional engine) and save it in the USR."""
    from app.engines.speech import whisper

    with lock(audio_id):
        usr = storage.load_usr(audio_id)
        total = max(1, int(round(usr.metadata.duration_s)))
        if progress:
            progress("model", 0, total)
        samples = storage.load_samples(audio_id)
        usr.speech = whisper.transcribe(
            samples, usr.metadata.analysis_sample_rate_hz, model=model, language=language,
            progress=(lambda done: progress("speech", min(total, int(done)), total)) if progress else None,
        )
        if "speech" not in usr.stages_completed:
            usr.stages_completed.append("speech")
        storage.save_usr(usr)
        return usr


@stage("separation")
def _separation(ctx: Context) -> None:
    run_separation(ctx.usr, method="spectral")


def run_learned_instruments(audio_id: str) -> USR:
    """Run only the trained instrument model, on the notes already stored.

    Recordings analysed before the model existed get its answer without running the timbre
    stage again, which would re-run transcription and drop saved score corrections.
    """
    from app.engines.instruments import learned

    with lock(audio_id):
        usr = storage.load_usr(audio_id)
        if usr.timbre is None:
            usr = _run(audio_id, ["timbre"], force=False, progress=None)
        samples = storage.load_samples(audio_id)
        usr.instruments_learned = learned.recognise(samples, usr.metadata.analysis_sample_rate_hz,
                                                    usr.musical_features.melody(), usr.timbre.percussive_ratio)
        storage.save_usr(usr)
        return usr


def run_separation(usr: USR, method: str = "spectral") -> None:
    """Separate the original file into stems saved as WAV beside the USR."""
    with lock(usr.metadata.audio_id):
        usr = storage.load_usr(usr.metadata.audio_id)  # the latest stages, not a stale copy
        _separate(usr, method)


def _separate(usr: USR, method: str) -> None:
    from app.engines.separation import separate
    from app.engines.wave.synth import to_wav_bytes
    from app.schemas.usr import Separation, Stem

    audio_id = usr.metadata.audio_id
    original = storage.original_path(audio_id)
    folder = storage.stems_dir(audio_id)

    def url(name: str) -> str:
        return f"/api/instruments/{audio_id}/stems/{name}"

    if method == "demucs":
        stems = separate.demucs_separation(original)  # raises when unavailable: old stems stay
        for old in folder.glob("*.wav"):
            old.unlink()
        out = []
        for s in stems:
            (folder / f"{s.name}.wav").write_bytes(to_wav_bytes(s.signal, 44100))
            out.append(Stem(name=s.name, description=s.description, rms_db=separate.rms_db(s.signal), url=url(s.name)))
        label, note = "demucs-htdemucs", "Neural source separation (Demucs htdemucs). Quality varies with the mix."
    else:
        # Four 16-bit mono stems at the original rate; the old stems' space is reused.
        need = 4 * 2 * int(usr.metadata.duration_s * usr.metadata.sample_rate_hz)
        held = sum(f.stat().st_size for f in folder.glob("*.wav"))
        storage.require_space(need - held, "write the separated stems")
        for old in folder.glob("*.wav"):
            old.unlink()
        # Streamed: each block is separated and appended to the stem files, so memory stays flat.
        _rate, levels = separate.spectral_separation_to_files(original, folder)
        out = [Stem(name=name, description=desc, rms_db=levels[name], url=url(name))
               for name, desc in separate.STEMS.items()]
        label = "hpss+bands"
        note = ("Spectral separation splits tonal vs. percussive content and frequency bands. It does not "
                "isolate individual instruments; install Demucs for neural instrument separation.")
    usr.separation = Separation(method=label, stems=out, note=note)
    if "separation" not in usr.stages_completed:
        usr.stages_completed.append("separation")
    storage.save_usr(usr)


# --------------------------------------------------------------------------- runner


def _resolve(requested: list[str]) -> list[str]:
    order: list[str] = []

    def visit(name: str, trail: tuple[str, ...] = ()) -> None:
        if name not in STAGES:
            raise ValueError(f"Unknown stage '{name}'. Available: {', '.join(STAGES)}")
        if name in trail:
            raise ValueError(f"Stage dependency cycle: {' -> '.join(trail + (name,))}")
        for dep in STAGES[name][0]:
            visit(dep, trail + (name,))
        if name not in order:
            order.append(name)

    for name in requested:
        visit(name)
    return order


def available_stages() -> list[str]:
    return list(STAGES)


_locks: dict[str, threading.RLock] = {}
_locks_guard = threading.Lock()


def lock(audio_id: str) -> threading.RLock:
    """One writer per recording: a background job and a request never interleave stages."""
    with _locks_guard:
        return _locks.setdefault(audio_id, threading.RLock())


def run(audio_id: str, stages: list[str] | None = None, *, force: bool = False,
        progress: Callable[[str, int, int], None] | None = None) -> USR:
    with lock(audio_id):
        return _run(audio_id, stages, force=force, progress=progress)


def _run(audio_id: str, stages: list[str] | None, *, force: bool,
         progress: Callable[[str, int, int], None] | None) -> USR:
    usr = storage.load_usr(audio_id)
    samples = storage.load_samples(audio_id)
    plan = _resolve(stages or [s for s in STAGES if s not in ON_DEMAND])
    ctx = Context(usr=usr, samples=samples, sr=usr.metadata.analysis_sample_rate_hz, scratch={})

    # A forced stage invalidates the stages after it, since they consumed its output.
    rerun = set(plan) if force else set()
    todo = [name for name in plan if name not in usr.stages_completed or name in rerun]
    for i, name in enumerate(todo):
        if progress:
            progress(name, i, len(todo))
        t0 = time.perf_counter()
        STAGES[name][1](ctx)
        if name not in usr.stages_completed:
            usr.stages_completed.append(name)  # type: ignore[arg-type]
        logger.info("stage=%s audio_id=%s ms=%.0f", name, audio_id, (time.perf_counter() - t0) * 1000)
        storage.save_usr(usr)  # persist after every stage: partial progress survives a crash
    return usr


def ensure(usr_or_id: USR | str, stages: list[Stage]) -> USR:
    audio_id = usr_or_id if isinstance(usr_or_id, str) else usr_or_id.metadata.audio_id
    with lock(audio_id):  # waits for a running job, then finds its stages done
        usr = storage.load_usr(audio_id)
        missing = [s for s in stages if s not in usr.stages_completed]
        return _run(audio_id, missing, force=False, progress=None) if missing else usr
