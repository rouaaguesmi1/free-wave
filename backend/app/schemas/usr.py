"""Universal Sound Representation (USR), version 1.

The USR is the shared contract between every Free-Wave engine and the frontend.
Rules (README §05):

* every quantity carries explicit units in its field name (``_s``, ``_hz``, ``_db``) or ``units``;
* every estimate carries a ``confidence`` in [0, 1];
* time is always seconds from the start of the recording;
* large numeric arrays (raw samples, full spectrograms, stems) are **not** embedded: they are
  stored as artifacts and referenced through :class:`ArtifactRef`;
* the schema is versioned (``usr_version``), so stored documents can be migrated.

This module is the single source of truth. ``scripts/export_schema.py`` writes it to
``shared/schemas/usr.schema.json``, and the frontend TypeScript types are generated from that file.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

USR_VERSION = "1.4.0"

Confidence = float  # documented as 0..1; validated with Field(ge=0, le=1) where it is set


class StrictModel(BaseModel):
    # Fields with defaults are always present in API output, so mark them required in the schema.
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


# --------------------------------------------------------------------------- metadata


class Metadata(StrictModel):
    audio_id: str
    source: str = Field(description="Original filename or generator name")
    duration_s: float = Field(ge=0)
    sample_rate_hz: int = Field(gt=0, description="Sample rate of the original file")
    channels: int = Field(ge=1)
    analysis_sample_rate_hz: int = Field(gt=0, description="Rate of the mono signal used for analysis")
    created_at: datetime
    origin: Literal["upload", "recording", "generated", "text"] = "upload"


class ArtifactRef(StrictModel):
    """A pointer to a numerical artifact served by the API (never embedded)."""

    name: str
    url: str = Field(description="API path that serves the artifact")
    media_type: str
    description: str = ""


# --------------------------------------------------------------------------- features


class FeatureSeries(StrictModel):
    """A time series sampled every ``1 / frame_rate_hz`` seconds, starting at t = 0.

    ``values`` may be downsampled for transport. ``frame_rate_hz`` always describes the
    transported values, not the internal analysis hop.
    """

    units: str
    frame_rate_hz: float = Field(gt=0)
    values: list[float]
    mean: float
    std: float
    min: float
    max: float


class AudioFeatures(StrictModel):
    rms_energy: FeatureSeries
    spectral_centroid: FeatureSeries
    spectral_bandwidth: FeatureSeries
    spectral_contrast: FeatureSeries
    spectral_flatness: FeatureSeries
    zero_crossing_rate: FeatureSeries
    onset_strength: FeatureSeries
    integrated_rms_dbfs: float | None = Field(
        default=None, description="Whole-file RMS level in dBFS (not a perceptual LUFS measurement)"
    )
    dynamic_range_db: float | None = None


# --------------------------------------------------------------------------- frequency


class F0Track(StrictModel):
    """Fundamental-frequency track. ``None`` marks unvoiced frames."""

    method: str
    frame_rate_hz: float = Field(gt=0)
    values_hz: list[float | None]
    confidence: list[float]
    voiced_fraction: float = Field(ge=0, le=1)
    median_hz: float | None = None


class SpectralPeak(StrictModel):
    frequency_hz: float
    magnitude_db: float
    note: str | None = None
    cents_offset: float | None = None


class Harmonic(StrictModel):
    number: int = Field(ge=1, description="1 = fundamental")
    frequency_hz: float
    expected_frequency_hz: float
    relative_db: float = Field(description="Level relative to the fundamental")


class FrequencyFeatures(StrictModel):
    fundamental_frequencies: F0Track | None = None
    dominant_peaks: list[SpectralPeak] = []
    harmonics: list[Harmonic] = []
    spectrogram: ArtifactRef | None = None


# --------------------------------------------------------------------------- musical


class Tuning(StrictModel):
    a4_hz: float = 440.0
    system: Literal["12-TET"] = "12-TET"
    estimated_deviation_cents: float | None = None


class NoteEvent(StrictModel):
    start_s: float = Field(ge=0)
    end_s: float = Field(ge=0)
    midi: int = Field(ge=0, le=127)
    name: str = Field(description="Scientific pitch notation, e.g. 'A4'")
    frequency_hz: float
    velocity: int = Field(ge=1, le=127)
    confidence: float = Field(ge=0, le=1)
    cents_offset: float = 0.0
    voice: Literal["melody", "accompaniment"] = Field(
        default="melody",
        description="'melody': the single most salient line (pYIN). 'accompaniment': notes sounding "
        "under it (chords, bass), from multi-pitch estimation on the melody-removed signal.",
    )


class TempoEstimate(StrictModel):
    bpm: float
    confidence: float = Field(ge=0, le=1)


class KeyEstimate(StrictModel):
    tonic: str
    mode: Literal["major", "minor"]
    label: str
    confidence: float = Field(ge=0, le=1)
    correlation: float
    alternatives: list[dict[str, float | str]] = []


class Meter(StrictModel):
    """How the beats group into bars, and where bar 1 starts."""

    numerator: int = Field(ge=1, le=16, description="Top of the time signature, e.g. 3 in 3/4, 6 in 6/8")
    denominator: int = Field(description="Bottom of the time signature: 4 or 8")
    beats_per_bar: int = Field(ge=1, le=8, description="Felt beats per bar: 3 in 3/4, 2 in 6/8")
    subdivision: Literal["simple", "compound"] = Field(
        description="simple: beats split in two (quarter-note beats); compound: in three (dotted-quarter beats)"
    )
    first_downbeat_s: float = Field(description="Time of the first downbeat (beat 1 of a bar)")
    confidence: float = Field(ge=0, le=1)
    evidence: list[str] = []

    @property
    def label(self) -> str:
        return f"{self.numerator}/{self.denominator}"


class ChordEvent(StrictModel):
    start_s: float
    end_s: float
    label: str = Field(description="e.g. 'C', 'Am', 'G7', or 'N' for no chord")
    root: str | None
    quality: str | None
    confidence: float = Field(ge=0, le=1)


class MusicalFeatures(StrictModel):
    tuning: Tuning = Tuning()
    tempo: TempoEstimate | None = None
    key: KeyEstimate | None = None
    notes: list[NoteEvent] = []
    chords: list[ChordEvent] = []
    beats_s: list[float] = []
    meter: Meter | None = Field(
        default=None, description="Time signature and downbeat; null when there is no steady beat"
    )
    transcription_method: str | None = None
    polyphony_note: str | None = Field(
        default=None, description="Caveat shown to users about how the notes were transcribed"
    )
    edited_notes: list[NoteEvent] | None = Field(
        default=None,
        description="The user's saved corrections to `notes`. `notes` is never overwritten, so the "
        "transcription can always be restored; exports use these when present.",
    )

    def melody(self) -> list[NoteEvent]:
        """The transcribed melody line, without the accompaniment under it."""
        return [n for n in self.notes if n.voice == "melody"]

    def effective_notes(self) -> list[NoteEvent]:
        """The notes a user means: their saved corrections if any, otherwise the transcription."""
        return self.notes if self.edited_notes is None else self.edited_notes


# --------------------------------------------------------------------------- instruments / timbre


class Envelope(StrictModel):
    attack_s: float
    decay_s: float
    sustain_level: float = Field(ge=0, le=1, description="Sustain amplitude relative to peak")
    release_s: float | None = Field(default=None, description="None when no note was free to ring out")


class TimbreProfile(StrictModel):
    envelope: Envelope | None = None
    harmonic_fingerprint: list[float] = Field(
        default=[], description="Median per-note level of harmonics 1..N in dB relative to harmonic 1"
    )
    spectral_centroid_hz: float
    spectral_flatness: float
    inharmonicity: float | None = Field(
        default=None, description="Median deviation of harmonics 2..6 from exact multiples of f0, in cents"
    )
    percussive_ratio: float = Field(ge=0, le=1)
    vibrato_rate_hz: float | None = None
    vibrato_depth_cents: float | None = None


class InstrumentEstimate(StrictModel):
    family: str
    confidence: float = Field(ge=0, le=1)
    evidence: list[str] = []


class LearnedFamily(StrictModel):
    family: str
    probability: float = Field(ge=0, le=1, description="The model's averaged, calibrated probability")


class LearnedInstruments(StrictModel):
    """A trained model's family estimate, shown beside the rule-based ``instruments`` list."""

    model: str = Field(description="Model name and version, e.g. nsynth-mlp-1")
    families: list[LearnedFamily] = Field(default=[], description="Up to three families, most probable first")
    notes_used: int = Field(ge=0)
    agreement: float = Field(ge=0, le=1, description="Share of the notes whose own top family is the first one")
    note: str


class Stem(StrictModel):
    name: str
    description: str
    url: str
    rms_db: float


class Separation(StrictModel):
    method: str
    stems: list[Stem]
    note: str


# --------------------------------------------------------------------------- emotion / visual


class MoodPoint(StrictModel):
    time_s: float
    valence: float = Field(ge=-1, le=1)
    arousal: float = Field(ge=-1, le=1)


class EmotionalFeatures(StrictModel):
    valence: float = Field(ge=-1, le=1)
    arousal: float = Field(ge=-1, le=1)
    mood_label: str
    confidence: float = Field(ge=0, le=1)
    dimensions: dict[str, float] = Field(description="Named 0..1 dimensions (energy, tension, ...)")
    timeline: list[MoodPoint] = []
    evidence: list[str] = []
    disclaimer: str


class VisualParameters(StrictModel):
    palette: list[str] = Field(description="Hex colours derived from key, mode and brightness")
    base_hue: float = Field(ge=0, lt=360)
    energy: float = Field(ge=0, le=1)
    brightness: float = Field(ge=0, le=1)
    turbulence: float = Field(ge=0, le=1)
    pulse_bpm: float
    particle_count: int
    geometry: Literal["sphere", "torus", "lattice", "spiral"]


# --------------------------------------------------------------------------- voice and speech


class SpeakingPitch(StrictModel):
    """Statistics of the voiced pitch track. Describes the sound, never the speaker."""

    median_hz: float
    low_hz: float = Field(description="5th percentile of voiced pitch")
    high_hz: float = Field(description="95th percentile of voiced pitch")
    range_semitones: float = Field(description="Between low_hz and high_hz")
    variability_semitones: float = Field(description="Standard deviation of pitch around the median")
    voiced_fraction: float = Field(ge=0, le=1, description="Share of speaking time with a pitch")
    confidence: float = Field(ge=0, le=1)


class Phrase(StrictModel):
    """A stretch of speech between pauses, with the direction of its final pitch movement."""

    start_s: float
    end_s: float
    median_hz: float | None
    final_slope_st_per_s: float | None = Field(description="Pitch slope over the final voiced stretch (last syllable or two, at most 0.5 s)")
    contour: Literal["rising", "falling", "level", "unvoiced"]


class Pause(StrictModel):
    start_s: float
    end_s: float


class SpeakingRate(StrictModel):
    syllables: int = Field(ge=0, description="Syllable nuclei: voiced intensity peaks")
    speaking_time_s: float = Field(description="Duration minus pauses")
    articulation_rate: float = Field(description="Syllables per second of speaking time")
    speech_rate: float = Field(description="Syllables per second of the whole recording")
    pause_count: int = Field(ge=0)
    pause_total_s: float
    confidence: float = Field(ge=0, le=1)


class Formants(StrictModel):
    f1_hz: float
    f2_hz: float
    f3_hz: float | None
    frames: int = Field(ge=0, description="Voiced frames with a usable LPC estimate")
    confidence: float = Field(ge=0, le=1)


class VowelPoint(StrictModel):
    time_s: float
    f1_hz: float
    f2_hz: float


class VoiceFeatures(StrictModel):
    method: str
    pitch: SpeakingPitch | None = None
    phrases: list[Phrase] = []
    pauses: list[Pause] = []
    rate: SpeakingRate
    formants: Formants | None = None
    vowel_points: list[VowelPoint] = Field(default=[], description="F1/F2 of sampled voiced frames (at most 600)")
    notes: list[str] = Field(default=[], description="What the estimates rest on and where they are unreliable")


class SpokenWord(StrictModel):
    start_s: float
    end_s: float
    text: str
    confidence: float = Field(ge=0, le=1)


class SpeechSegment(StrictModel):
    start_s: float
    end_s: float
    text: str
    confidence: float = Field(ge=0, le=1, description="exp(mean token log-probability)")
    words: list[SpokenWord] = []


class SpeechTranscript(StrictModel):
    engine: str = Field(description="e.g. faster-whisper")
    model: str = Field(description="Whisper model size: tiny, base or small")
    language: str = Field(description="ISO 639-1 code, detected or chosen")
    language_confidence: float | None = Field(ge=0, le=1, description="None when the language was chosen")
    text: str
    segments: list[SpeechSegment] = []
    note: str


# --------------------------------------------------------------------------- root


Stage = Literal["signal", "frequency", "musical", "timbre", "emotion", "visual", "separation", "voice", "speech"]


class USR(StrictModel):
    usr_version: str = USR_VERSION
    metadata: Metadata
    stages_completed: list[Stage] = []
    audio_features: AudioFeatures | None = None
    frequency: FrequencyFeatures = FrequencyFeatures()
    musical_features: MusicalFeatures = MusicalFeatures()
    timbre: TimbreProfile | None = None
    instruments: list[InstrumentEstimate] = []
    instruments_learned: LearnedInstruments | None = None
    separation: Separation | None = None
    emotional_features: EmotionalFeatures | None = None
    visual_parameters: VisualParameters | None = None
    voice: VoiceFeatures | None = None
    speech: SpeechTranscript | None = None
    artifacts: list[ArtifactRef] = []
