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
export type StagesCompleted = (
  "signal" | "frequency" | "musical" | "timbre" | "emotion" | "visual" | "separation" | "voice" | "speech"
)[];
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
/**
 * Top of the time signature, e.g. 3 in 3/4, 6 in 6/8
 */
export type Numerator = number;
/**
 * Bottom of the time signature: 4 or 8
 */
export type Denominator = number;
/**
 * Felt beats per bar: 3 in 3/4, 2 in 6/8
 */
export type BeatsPerBar = number;
/**
 * simple: beats split in two (quarter-note beats); compound: in three (dotted-quarter beats)
 */
export type Subdivision = "simple" | "compound";
/**
 * Time of the first downbeat (beat 1 of a bar)
 */
export type FirstDownbeatS = number;
export type Confidence5 = number;
export type Evidence = string[];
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
export type Confidence6 = number;
export type Evidence1 = string[];
export type Instruments = InstrumentEstimate[];
/**
 * Model name and version, e.g. nsynth-mlp-1
 */
export type Model = string;
export type Family1 = string;
/**
 * The model's averaged, calibrated probability
 */
export type Probability = number;
/**
 * Up to three families, most probable first
 */
export type Families = LearnedFamily[];
export type NotesUsed = number;
/**
 * Share of the notes whose own top family is the first one
 */
export type Agreement = number;
export type Note1 = string;
export type Method1 = string;
export type Name2 = string;
export type Description1 = string;
export type Url1 = string;
export type RmsDb = number;
export type Stems = Stem[];
export type Note2 = string;
export type Valence = number;
export type Arousal = number;
export type MoodLabel = string;
export type Confidence7 = number;
export type TimeS = number;
export type Valence1 = number;
export type Arousal1 = number;
export type Timeline = MoodPoint[];
export type Evidence2 = string[];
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
export type Method2 = string;
export type MedianHz1 = number;
/**
 * 5th percentile of voiced pitch
 */
export type LowHz = number;
/**
 * 95th percentile of voiced pitch
 */
export type HighHz = number;
/**
 * Between low_hz and high_hz
 */
export type RangeSemitones = number;
/**
 * Standard deviation of pitch around the median
 */
export type VariabilitySemitones = number;
/**
 * Share of speaking time with a pitch
 */
export type VoicedFraction1 = number;
export type Confidence8 = number;
export type StartS2 = number;
export type EndS2 = number;
export type MedianHz2 = number | null;
/**
 * Pitch slope over the final voiced stretch (last syllable or two, at most 0.5 s)
 */
export type FinalSlopeStPerS = number | null;
export type Contour = "rising" | "falling" | "level" | "unvoiced";
export type Phrases = Phrase[];
export type StartS3 = number;
export type EndS3 = number;
export type Pauses = Pause[];
/**
 * Syllable nuclei: voiced intensity peaks
 */
export type Syllables = number;
/**
 * Duration minus pauses
 */
export type SpeakingTimeS = number;
/**
 * Syllables per second of speaking time
 */
export type ArticulationRate = number;
/**
 * Syllables per second of the whole recording
 */
export type SpeechRate = number;
export type PauseCount = number;
export type PauseTotalS = number;
export type Confidence9 = number;
export type F1Hz = number;
export type F2Hz = number;
export type F3Hz = number | null;
/**
 * Voiced frames with a usable LPC estimate
 */
export type Frames = number;
export type Confidence10 = number;
export type TimeS1 = number;
export type F1Hz1 = number;
export type F2Hz1 = number;
/**
 * F1/F2 of sampled voiced frames (at most 600)
 */
export type VowelPoints = VowelPoint[];
/**
 * What the estimates rest on and where they are unreliable
 */
export type Notes1 = string[];
/**
 * e.g. faster-whisper
 */
export type Engine = string;
/**
 * Whisper model size: tiny, base or small
 */
export type Model1 = string;
/**
 * ISO 639-1 code, detected or chosen
 */
export type Language = string;
/**
 * None when the language was chosen
 */
export type LanguageConfidence = number | null;
export type Text = string;
export type StartS4 = number;
export type EndS4 = number;
export type Text1 = string;
/**
 * exp(mean token log-probability)
 */
export type Confidence11 = number;
export type StartS5 = number;
export type EndS5 = number;
export type Text2 = string;
export type Confidence12 = number;
export type Words = SpokenWord[];
export type Segments = SpeechSegment[];
export type Note3 = string;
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
  instruments_learned: LearnedInstruments | null;
  separation: Separation | null;
  emotional_features: EmotionalFeatures | null;
  visual_parameters: VisualParameters | null;
  voice: VoiceFeatures | null;
  speech: SpeechTranscript | null;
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
  /**
   * Time signature and downbeat; null when there is no steady beat
   */
  meter: Meter | null;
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
 * How the beats group into bars, and where bar 1 starts.
 *
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Meter".
 */
export interface Meter {
  numerator: Numerator;
  denominator: Denominator;
  beats_per_bar: BeatsPerBar;
  subdivision: Subdivision;
  first_downbeat_s: FirstDownbeatS;
  confidence: Confidence5;
  evidence: Evidence;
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
  confidence: Confidence6;
  evidence: Evidence1;
}
/**
 * A trained model's family estimate, shown beside the rule-based ``instruments`` list.
 *
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "LearnedInstruments".
 */
export interface LearnedInstruments {
  model: Model;
  families: Families;
  notes_used: NotesUsed;
  agreement: Agreement;
  note: Note1;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "LearnedFamily".
 */
export interface LearnedFamily {
  family: Family1;
  probability: Probability;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Separation".
 */
export interface Separation {
  method: Method1;
  stems: Stems;
  note: Note2;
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
  confidence: Confidence7;
  dimensions: Dimensions;
  timeline: Timeline;
  evidence: Evidence2;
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
 * via the `definition` "VoiceFeatures".
 */
export interface VoiceFeatures {
  method: Method2;
  pitch: SpeakingPitch | null;
  phrases: Phrases;
  pauses: Pauses;
  rate: SpeakingRate;
  formants: Formants | null;
  vowel_points: VowelPoints;
  notes: Notes1;
}
/**
 * Statistics of the voiced pitch track. Describes the sound, never the speaker.
 *
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "SpeakingPitch".
 */
export interface SpeakingPitch {
  median_hz: MedianHz1;
  low_hz: LowHz;
  high_hz: HighHz;
  range_semitones: RangeSemitones;
  variability_semitones: VariabilitySemitones;
  voiced_fraction: VoicedFraction1;
  confidence: Confidence8;
}
/**
 * A stretch of speech between pauses, with the direction of its final pitch movement.
 *
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Phrase".
 */
export interface Phrase {
  start_s: StartS2;
  end_s: EndS2;
  median_hz: MedianHz2;
  final_slope_st_per_s: FinalSlopeStPerS;
  contour: Contour;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Pause".
 */
export interface Pause {
  start_s: StartS3;
  end_s: EndS3;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "SpeakingRate".
 */
export interface SpeakingRate {
  syllables: Syllables;
  speaking_time_s: SpeakingTimeS;
  articulation_rate: ArticulationRate;
  speech_rate: SpeechRate;
  pause_count: PauseCount;
  pause_total_s: PauseTotalS;
  confidence: Confidence9;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "Formants".
 */
export interface Formants {
  f1_hz: F1Hz;
  f2_hz: F2Hz;
  f3_hz: F3Hz;
  frames: Frames;
  confidence: Confidence10;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "VowelPoint".
 */
export interface VowelPoint {
  time_s: TimeS1;
  f1_hz: F1Hz1;
  f2_hz: F2Hz1;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "SpeechTranscript".
 */
export interface SpeechTranscript {
  engine: Engine;
  model: Model1;
  language: Language;
  language_confidence: LanguageConfidence;
  text: Text;
  segments: Segments;
  note: Note3;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "SpeechSegment".
 */
export interface SpeechSegment {
  start_s: StartS4;
  end_s: EndS4;
  text: Text1;
  confidence: Confidence11;
  words: Words;
}
/**
 * This interface was referenced by `USR`'s JSON-Schema
 * via the `definition` "SpokenWord".
 */
export interface SpokenWord {
  start_s: StartS5;
  end_s: EndS5;
  text: Text2;
  confidence: Confidence12;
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
  /**
   * Time signature and downbeat; null when there is no steady beat
   */
  meter: Meter | null;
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
