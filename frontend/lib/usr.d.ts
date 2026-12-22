/* Generated from shared/schemas/usr.schema.json by npm run types. Do not edit. */

export type UsrVersion = string;
export type AudioId = string;
/**
 * Original filename or generator name
 */
export type Source = string;
export type DurationS = number;
/**
 * Sample rate of the original file
 */
export type SampleRateHz = number;
export type Channels = number;
/**
 * Rate of the mono signal used for analysis
 */
export type AnalysisSampleRateHz = number;
export type CreatedAt = string;
export type Origin = "upload" | "recording" | "generated" | "text";
export type StagesCompleted = ("signal" | "frequency" | "musical" | "timbre" | "emotion" | "visual" | "separation")[];
export type Units = string;
export type FrameRateHz = number;
export type Values = number[];
export type Mean = number;
export type Std = number;
export type Min = number;
export type Max = number;
/**
 * Whole-file RMS level in dBFS (not a perceptual LUFS measurement)
 */
export type IntegratedRmsDbfs = number | null;
export type DynamicRangeDb = number | null;
export type Method = string;
export type FrameRateHz1 = number;
export type ValuesHz = (number | null)[];
export type Confidence = number[];
export type VoicedFraction = number;
export type MedianHz = number | null;
export type FrequencyHz = number;
export type MagnitudeDb = number;
export type Note = string | null;
export type CentsOffset = number | null;
export type DominantPeaks = SpectralPeak[];
/**
 * 1 = fundamental
 */
export type Number = number;
export type FrequencyHz1 = number;
export type ExpectedFrequencyHz = number;
/**
 * Level relative to the fundamental
 */
export type RelativeDb = number;
export type Harmonics = Harmonic[];
export type Name = string;
/**
 * API path that serves the artifact
 */
export type Url = string;
export type MediaType = string;
export type Description = string;
export type A4Hz = number;
export type System = "12-TET";
export type EstimatedDeviationCents = number | null;
export type Bpm = number;
export type Confidence1 = number;
export type Tonic = string;
export type Mode = "major" | "minor";
export type Label = string;
export type Confidence2 = number;
export type Correlation = number;
export type Alternatives = {
  [k: string]: number | string;
}[];
export type StartS = number;
export type EndS = number;
export type Midi = number;
/**
 * Scientific pitch notation, e.g. 'A4'
 */
export type Name1 = string;
export type FrequencyHz2 = number;
export type Velocity = number;
export type Confidence3 = number;
export type CentsOffset1 = number;
/**
 * 'melody': the single most salient line (pYIN). 'accompaniment': notes sounding under it (chords, bass), from multi-pitch estimation on the melody-removed signal.
 */
export type Voice = "melody" | "accompaniment";
export type Notes = NoteEvent[];
export type StartS1 = number;
export type EndS1 = number;
/**
 * e.g. 'C', 'Am', 'G7', or 'N' for no chord
 */
export type Label1 = string;
export type Root = string | null;
export type Quality = string | null;
export type Confidence4 = number;
export type Chords = ChordEvent[];
export type BeatsS = number[];
export type TranscriptionMethod = string | null;
/**
 * Caveat shown to users about how the notes were transcribed
 */
export type PolyphonyNote = string | null;
/**
 * The user's saved corrections to `notes`. `notes` is never overwritten, so the transcription can always be restored; exports use these when present.
 */
export type EditedNotes = NoteEvent[] | null;
export type AttackS = number;
export type DecayS = number;
/**
 * Sustain amplitude relative to peak
 */
export type SustainLevel = number;
/**
 * None when no note was free to ring out
 */
export type ReleaseS = number | null;
/**
 * Median per-note level of harmonics 1..N in dB relative to harmonic 1
 */
export type HarmonicFingerprint = number[];
export type SpectralCentroidHz = number;
export type SpectralFlatness = number;
/**
 * Median deviation of harmonics 2..6 from exact multiples of f0, in cents
 */
export type Inharmonicity = number | null;
export type PercussiveRatio = number;
export type VibratoRateHz = number | null;
export type VibratoDepthCents = number | null;
export type Family = string;
export type Confidence5 = number;
export type Evidence = string[];
export type Instruments = InstrumentEstimate[];
export type Method1 = string;
export type Name2 = string;
export type Description1 = string;
export type Url1 = string;
export type RmsDb = number;
export type Stems = Stem[];
export type Note1 = string;
export type Valence = number;
export type Arousal = number;
export type MoodLabel = string;
export type Confidence6 = number;
export type TimeS = number;
export type Valence1 = number;
export type Arousal1 = number;
export type Timeline = MoodPoint[];
export type Evidence1 = string[];
export type Disclaimer = string;
/**
 * Hex colours derived from key, mode and brightness
 */
export type Palette = string[];
export type BaseHue = number;
export type Energy = number;
export type Brightness = number;
export type Turbulence = number;
export type PulseBpm = number;
export type ParticleCount = number;
export type Geometry = "sphere" | "torus" | "lattice" | "spiral";
export type Artifacts = ArtifactRef[];

export interface USR {
  usr_version: UsrVersion;
  metadata: Metadata;
  stages_completed: StagesCompleted;
  audio_features: AudioFeatures | null;
  frequency: FrequencyFeatures;
  musical_features: MusicalFeatures;
  timbre: TimbreProfile | null;
  instruments: Instruments;
  separation: Separation | null;
  emotional_features: EmotionalFeatures | null;
  visual_parameters: VisualParameters | null;
  artifacts: Artifacts;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Metadata".
 */
export interface Metadata {
  audio_id: AudioId;
  source: Source;
  duration_s: DurationS;
  sample_rate_hz: SampleRateHz;
  channels: Channels;
  analysis_sample_rate_hz: AnalysisSampleRateHz;
  created_at: CreatedAt;
  origin: Origin;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "AudioFeatures".
 */
export interface AudioFeatures {
  rms_energy: FeatureSeries;
  spectral_centroid: FeatureSeries;
  spectral_bandwidth: FeatureSeries;
  spectral_contrast: FeatureSeries;
  spectral_flatness: FeatureSeries;
  zero_crossing_rate: FeatureSeries;
  onset_strength: FeatureSeries;
  integrated_rms_dbfs: IntegratedRmsDbfs;
  dynamic_range_db: DynamicRangeDb;
}
/**
 * A time series sampled every ``1 / frame_rate_hz`` seconds, starting at t = 0.
 *
 * ``values`` may be downsampled for transport. ``frame_rate_hz`` always describes the
 * transported values, not the internal analysis hop.
 *
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "FeatureSeries".
 */
export interface FeatureSeries {
  units: Units;
  frame_rate_hz: FrameRateHz;
  values: Values;
  mean: Mean;
  std: Std;
  min: Min;
  max: Max;
}
export interface FrequencyFeatures {
  fundamental_frequencies: F0Track | null;
  dominant_peaks: DominantPeaks;
  harmonics: Harmonics;
  spectrogram: ArtifactRef | null;
}
/**
 * Fundamental-frequency track. ``None`` marks unvoiced frames.
 *
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "F0Track".
 */
export interface F0Track {
  method: Method;
  frame_rate_hz: FrameRateHz1;
  values_hz: ValuesHz;
  confidence: Confidence;
  voiced_fraction: VoicedFraction;
  median_hz: MedianHz;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "SpectralPeak".
 */
export interface SpectralPeak {
  frequency_hz: FrequencyHz;
  magnitude_db: MagnitudeDb;
  note: Note;
  cents_offset: CentsOffset;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Harmonic".
 */
export interface Harmonic {
  number: Number;
  frequency_hz: FrequencyHz1;
  expected_frequency_hz: ExpectedFrequencyHz;
  relative_db: RelativeDb;
}
/**
 * A pointer to a numerical artifact served by the API (never embedded).
 *
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "ArtifactRef".
 */
export interface ArtifactRef {
  name: Name;
  url: Url;
  media_type: MediaType;
  description: Description;
}
export interface MusicalFeatures {
  tuning: Tuning;
  tempo: TempoEstimate | null;
  key: KeyEstimate | null;
  notes: Notes;
  chords: Chords;
  beats_s: BeatsS;
  transcription_method: TranscriptionMethod;
  polyphony_note: PolyphonyNote;
  edited_notes: EditedNotes;
}
export interface Tuning {
  a4_hz: A4Hz;
  system: System;
  estimated_deviation_cents: EstimatedDeviationCents;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "TempoEstimate".
 */
export interface TempoEstimate {
  bpm: Bpm;
  confidence: Confidence1;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "KeyEstimate".
 */
export interface KeyEstimate {
  tonic: Tonic;
  mode: Mode;
  label: Label;
  confidence: Confidence2;
  correlation: Correlation;
  alternatives: Alternatives;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "NoteEvent".
 */
export interface NoteEvent {
  start_s: StartS;
  end_s: EndS;
  midi: Midi;
  name: Name1;
  frequency_hz: FrequencyHz2;
  velocity: Velocity;
  confidence: Confidence3;
  cents_offset: CentsOffset1;
  voice: Voice;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "ChordEvent".
 */
export interface ChordEvent {
  start_s: StartS1;
  end_s: EndS1;
  label: Label1;
  root: Root;
  quality: Quality;
  confidence: Confidence4;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "TimbreProfile".
 */
export interface TimbreProfile {
  envelope: Envelope | null;
  harmonic_fingerprint: HarmonicFingerprint;
  spectral_centroid_hz: SpectralCentroidHz;
  spectral_flatness: SpectralFlatness;
  inharmonicity: Inharmonicity;
  percussive_ratio: PercussiveRatio;
  vibrato_rate_hz: VibratoRateHz;
  vibrato_depth_cents: VibratoDepthCents;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Envelope".
 */
export interface Envelope {
  attack_s: AttackS;
  decay_s: DecayS;
  sustain_level: SustainLevel;
  release_s: ReleaseS;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "InstrumentEstimate".
 */
export interface InstrumentEstimate {
  family: Family;
  confidence: Confidence5;
  evidence: Evidence;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Separation".
 */
export interface Separation {
  method: Method1;
  stems: Stems;
  note: Note1;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Stem".
 */
export interface Stem {
  name: Name2;
  description: Description1;
  url: Url1;
  rms_db: RmsDb;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "EmotionalFeatures".
 */
export interface EmotionalFeatures {
  valence: Valence;
  arousal: Arousal;
  mood_label: MoodLabel;
  confidence: Confidence6;
  dimensions: Dimensions;
  timeline: Timeline;
  evidence: Evidence1;
  disclaimer: Disclaimer;
}
/**
 * Named 0..1 dimensions (energy, tension, ...)
 */
export interface Dimensions {
  [k: string]: number;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "MoodPoint".
 */
export interface MoodPoint {
  time_s: TimeS;
  valence: Valence1;
  arousal: Arousal1;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "VisualParameters".
 */
export interface VisualParameters {
  palette: Palette;
  base_hue: BaseHue;
  energy: Energy;
  brightness: Brightness;
  turbulence: Turbulence;
  pulse_bpm: PulseBpm;
  particle_count: ParticleCount;
  geometry: Geometry;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "FrequencyFeatures".
 */
export interface FrequencyFeatures1 {
  fundamental_frequencies: F0Track | null;
  dominant_peaks: DominantPeaks;
  harmonics: Harmonics;
  spectrogram: ArtifactRef | null;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "MusicalFeatures".
 */
export interface MusicalFeatures1 {
  tuning: Tuning;
  tempo: TempoEstimate | null;
  key: KeyEstimate | null;
  notes: Notes;
  chords: Chords;
  beats_s: BeatsS;
  transcription_method: TranscriptionMethod;
  polyphony_note: PolyphonyNote;
  edited_notes: EditedNotes;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Tuning".
 */
export interface Tuning1 {
  a4_hz: A4Hz;
  system: System;
  estimated_deviation_cents: EstimatedDeviationCents;
}
