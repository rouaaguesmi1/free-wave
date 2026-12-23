# Universal Sound Representation (USR)

The USR is one JSON document per recording that holds everything Free-Wave knows about it. Every lab reads it; every analysis stage adds to it. It is defined in `backend/app/schemas/usr.py` (Pydantic), exported to `shared/schemas/usr.schema.json`, and generated into `frontend/lib/usr.d.ts`.

Current version: **1.4.0** (`usr_version`).

## Principles

1. **Estimates carry their confidence.** Key, tempo, notes, chords, instruments and mood each have a 0–1 `confidence`. The interface shows it; nothing is presented as more certain than it is.
2. **Absent means unknown, not zero.** A field is `null` when it could not be measured honestly: no key for a drum loop, no release time when every note is cut off by the next.
3. **Evidence over labels.** Instrument and mood estimates list the measurements that led to them (`evidence`), so a reader can disagree with the label and still use the numbers.
4. **Large data stays out.** Spectrograms and stems are files referenced by URL (`ArtifactRef`, `Stem.url`); the USR holds summaries and short series.
5. **Strict.** Unknown fields are rejected (`extra="forbid"`), and every field is present in serialised output, so TypeScript sees exact types.

## Structure

```
USR
├── usr_version, stages_completed[]
├── metadata            audio_id, source, origin, duration_s, sample rates, channels, created_at
├── audio_features      signal stage: framewise series + loudness
├── frequency           frequency stage: f0 track, spectral peaks, harmonics, spectrogram ref
├── musical_features    musical stage: tuning, tempo, beats, meter, key, notes, chords
├── timbre              timbre stage: envelope, harmonic fingerprint, flatness, vibrato…
├── instruments[]       timbre stage: family estimates with evidence
├── instruments_learned timbre stage: the trained model's families with probabilities
├── emotional_features  emotion stage: valence/arousal, label, dimensions, timeline
├── visual_parameters   visual stage: palette, geometry, energy, pulse
├── separation          separation stage (on demand): method, stems[]
├── voice               voice stage (on demand): pitch, phrases, pauses, rate, formants, vowel points
├── speech              speech stage (on demand): Whisper transcript with word times
└── artifacts[]         other files served for this recording
```

### `metadata`

| Field | Meaning |
|---|---|
| `audio_id` | 32-hex id; also the storage folder name |
| `source` | Original filename, or a generator name for synthesised audio |
| `origin` | `upload`, `recording` (microphone), `generated` (Wave Lab), `text` (Translation Studio) |
| `duration_s`, `sample_rate_hz`, `channels` | Of the original file |
| `analysis_sample_rate_hz` | Rate of the mono signal the engines analyse (22 050 Hz by default) |

### `audio_features` (stage `signal`)

Seven `FeatureSeries` (RMS energy, spectral centroid, bandwidth, contrast, flatness, zero-crossing rate, onset strength), each with `units`, `frame_rate_hz`, downsampled `values` and summary statistics. Plus `integrated_rms_dbfs` (level of the whole file) and `dynamic_range_db` (95th minus 10th percentile of framewise level over non-silent frames).

### `frequency` (stage `frequency`)

- `fundamental_frequencies`: pYIN f0 track (`values_hz`, `null` where unvoiced), per-frame `confidence`, `voiced_fraction`, `median_hz`.
- `dominant_peaks`: strongest peaks of the long-term spectrum, each with its nearest note and cents offset.
- `harmonics`: the harmonic series of the median f0: measured vs expected frequency and level relative to the fundamental.
- `spectrogram`: reference to the rendered spectrogram.

### `musical_features` (stage `musical`)

| Field | Notes |
|---|---|
| `tuning` | Reference A4 and the recording's average deviation in cents |
| `tempo`, `beats_s` | BPM refined from beat times; `null` under 2 s. In compound time the beat is the dotted quarter |
| `meter` | `numerator`, `denominator`, `beats_per_bar` (2 in 6/8), `subdivision` (`simple` or `compound`), `first_downbeat_s`, `confidence` and `evidence[]` in plain words. `null` with no tempo or fewer than 8 beats; scores then use 4/4 |
| `key` | Krumhansl–Kessler estimate with `alternatives`; `null` for flat chroma, fewer than three pitch classes, or predominantly percussive audio |
| `notes` | Polyphonic transcription, sorted by start time. Each note has velocity, confidence and a `voice`: `melody` (the most salient line, pYIN) or `accompaniment` (chords and bass under it, multi-pitch estimation on the melody-removed signal) |
| `chords` | Per beat, read from the accompaniment (melody removed); `N` means no chord |
| `transcription_method`, `polyphony_note` | How the notes were made, and a plain-language caveat shown next to them |
| `edited_notes` | The user's saved corrections, or `null`. `notes` is never overwritten, so the transcription can always be restored; exports and the score use `edited_notes` when present. Re-running the musical stage clears it, since it refers to the old transcription |

### `timbre` and `instruments` (stage `timbre`)

`timbre.envelope` holds attack (10 %→90 % of peak), decay, sustain level and release (or `null`). `harmonic_fingerprint` is the median level of harmonics 1–10 across clear notes. `inharmonicity` (cents), `percussive_ratio` (HPSS energy share), and vibrato rate/depth (measured inside long notes only).

`instruments` are rule-based family estimates (percussion, voice, bowed strings, plucked strings, piano/keys, wind, synthesizer, bass), each with `confidence` (capped at 0.75: this is not a trained classifier) and `evidence`.

`instruments_learned` is the trained model's opinion, or `null` for recordings analysed before 1.4.0 (`POST /api/instruments/recognise` fills it in from the stored notes). `model` names the model; `families` holds up to three NSynth families with a calibrated `probability`, averaged over `notes_used` notes; `agreement` is the share of those notes whose own first family is the first one; `note` states the training set and its scores on unseen instruments. `families` is empty, with the reason in `note`, for mostly percussive recordings and recordings without clear notes.

### `emotional_features` (stage `emotion`)

Valence and arousal in −1…1, a `mood_label`, eight 0–1 `dimensions` (energy, calmness, melancholy, complexity, tension, brightness, excitement, intensity), a `timeline` in 3 s windows, `evidence`, and a `disclaimer`. Confidence is capped at 0.7: mood describes the music's character, not a listener's feelings.

### `visual_parameters` (stage `visual`)

Palette and `base_hue` from the key on the circle of fifths (minor keys opposite), saturation from energy, lightness from brightness; `pulse_bpm` from tempo; `particle_count` (800–4000) from energy; `turbulence` from tension and intensity. Geometry: percussive → lattice, tense → spiral, calm → sphere, otherwise torus.

### `separation` (stage `separation`, on demand)

`method` (`spectral` or `demucs`), a `note` on what that method can and cannot do, and `stems[]` with name, description, level and URL.

### `voice` (stage `voice`, on demand; needs `frequency`)

Measurements of a speaking voice. They describe the sound, never the speaker: nothing about sex, gender, age, identity or health is inferred or stored.

- `pitch`: `median_hz`, `low_hz` and `high_hz` (5th and 95th percentile of voiced frames), `range_semitones`, `variability_semitones` (standard deviation around the median), `voiced_fraction`, `confidence`. `null` when there is no steady voiced pitch.
- `phrases[]`: `start_s`, `end_s`, `median_hz`, `final_slope_st_per_s` and `contour` (`rising`, `falling`, `level`, or `unvoiced` when the end has no pitch).
- `pauses[]`: `start_s`, `end_s` for silences of at least 0.25 s between phrases.
- `rate`: `syllables`, `speaking_time_s`, `articulation_rate` (syllables per second of speaking), `speech_rate` (per second including pauses), `pause_count`, `pause_total_s`, `confidence`.
- `formants`: medians of `f1_hz`, `f2_hz`, `f3_hz` over clear vowel frames, with the frame count and a confidence; `vowel_points[]` (`time_s`, `f1_hz`, `f2_hz`, at most 600) for the vowel chart.
- `method` and `notes[]`: how each value was measured and when it is unreliable.

### `speech` (stage `speech`, on demand)

`engine` (`faster-whisper`), `model` (`tiny`, `base` or `small`), `language` and `language_confidence` (`null` when the language was chosen rather than detected), the full `text`, `segments[]` (`start_s`, `end_s`, `text`, `confidence`, `words[]` with `text`, `start_s`, `end_s`, `confidence`) and a `note` on what Whisper can get wrong.

## Versioning

- Additive, optional fields: bump the patch or minor version; old documents still validate.
- Renamed or removed fields, or changed meanings: bump the major version and re-run analysis (`force: true`) on stored recordings.
- 1.1.0 (additive): `NoteEvent.voice`, `musical_features.edited_notes`. 1.0.0 documents still validate; their notes read as `melody`.
- 1.2.0 (additive): `voice`, `speech`, and the stages of the same names. 1.1.0 documents still validate; both read as `null`.
- 1.3.0 (additive): `musical_features.meter`. Older documents still validate; the meter reads as `null` until the musical stage runs again.
- 1.4.0 (additive): `instruments_learned`. Older documents still validate and read it as `null`.
- After any change: `python scripts/export_schema.py` in `backend/`, then `npm run types` in `frontend/`.
