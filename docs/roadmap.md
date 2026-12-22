# Roadmap

The six phases in the README are built: every lab works end to end on the bundled DSP engine. This page lists what comes next, ordered by how much each item would improve what a user can trust or do. Each item names the limit it removes.

## Now: built

| Phase | Delivered |
|---|---|
| 1 Foundation | Upload and microphone intake, decoding, waveform, spectrum, spectrogram, framewise features, playback |
| 2 Musical intelligence | pYIN pitch, note segmentation, tempo and beats, key, chords from the accompaniment, MIDI and MusicXML export, sheet music, note editing |
| 3 Wave laboratory | Oscillators, harmonic builder, interference and beating, live spectrum, physics readouts, WAV export |
| 4 Instrument intelligence | Envelope, harmonic fingerprint, inharmonicity, vibrato, family estimates with evidence, spectral separation, stem mixer, optional Demucs |
| 5 Emotion and visuals | Valence/arousal with timeline and evidence, eight mood dimensions, 3D universe driven by the recording or the microphone |
| 6 Translation | Text and symbol mappings, melody rendering, round trip through the analyser, project bundle export |
| Voice and speech | Local Whisper transcripts with word times and TXT/SRT/VTT export; intonation, phrases, pauses, speaking rate, formants and a vowel chart |

## Limits removed since the first release

### Polyphonic transcription
Notes used to be monophonic: in a chord, only the most salient pitch was written down. Now the melody is tracked by pYIN and everything under it (chords, pads, bass) by harmonic-template NMF on the melody-removed signal; every note says which voice it belongs to, and scores are written on a grand staff with real chords. On the bundled examples the accompaniment scores precision 0.93 / recall 0.99 (strings and flute) and 0.88 / 0.87 (with bass and drums), and a solo line adds nothing. Method and limits: [signal-processing.md](signal-processing.md#accompaniment-notes-transcriptionpolyphonypy). A trained model (Basic Pitch) would still do better on dense mixes; it remains a possible optional engine.

### Saved note corrections
Corrections used to live in the browser session. **Save corrections** now stores them in the USR (`musical_features.edited_notes`, USR 1.1.0) beside the untouched transcription, so they survive reloads, drive every export and the project bundle, and **Restore transcription** always works.

### Longer recordings
Uploads were capped at 10 minutes, analysis ran inside one HTTP request, and memory grew with length (1.7 GB for 10 minutes). Now:

- every frame-local step runs over 60-second overlapping blocks, global estimates (tempo, loudness) are reduced block by block, and decoding and separation stream, so memory no longer grows with the size of the analysis (only the stage's three working signals do, at 317 MB each per hour);
- analysis and separation run as background jobs with per-stage progress, picked up again after a reload;
- the default caps are 2 hours and 1 GB per upload, set by `FREEWAVE_MAX_DURATION_S` and `FREEWAVE_MAX_UPLOAD_MB`.

Measured on this laptop's CPU with a mixed recording (melody, pads, bass, drums):

| Recording | Analysis | Analysis peak memory | Spectral separation | Separation peak memory |
|---|---|---|---|---|
| 10 min, first release (one piece, in the request) | 92 s | 1.7 GB | — | — |
| 10 min, now | 58 s | 525 MB | 45 s | 344 MB |
| 60 min, now | 6 min 1 s | 1.5 GB | 4 min 27 s | 334 MB |

For the hour-long file, the MusicXML export (12,767 notes, 5.2 MB) takes 0.3 s and the spectrogram view 6.5 s.

Time still grows with length (about 0.1 s of engine time per second of audio for analysis, about six minutes for an hour, and 0.08 s for separation of engine time per minute of audio), which is why the work runs in the background. The caps are a guard for disk space, not a technical limit: a stored hour takes about 1.6 GB (the 22.05 kHz analysis copy, 317 MB, and four 16-bit stems, 1.27 GB) plus the upload itself. Ingest and separation check free space before writing and refuse with a plain message instead of failing halfway.

### Readable long transcriptions
The piano roll used to draw the whole recording at once, and the score rendered every bar, so an hour of notes was unreadable and slow. Now the piano roll shows a 30-second window that follows the playhead (with Earlier and Later controls; recordings under 45 seconds are shown whole), and the score pages through 16 bars at a time, with a jump to the bars at the playhead.

### Speech
A microphone recording could be analysed as music but not read as speech. The Voice Lab now transcribes it on the same machine with Whisper (optional install, model chosen per transcription) and measures the voice: intonation, phrase endings, pauses, pace and vowels.

## Next

### 1. Time signatures and rhythm
**Limit removed:** scores are always 4/4 with a 16th-note grid.
**Approach:** meter from beat-strength periodicity (accent every 3 vs 4 beats), triplet-aware quantisation when onsets cluster at thirds of a beat.

### 2. Learned instrument recognition
**Limit removed:** instrument families come from transparent rules, capped at 75 % confidence.
**Approach:** a small classifier on the existing timbre features plus embeddings, trained on an openly licensed dataset (e.g. NSynth), shipped as an optional engine. The rule-based evidence stays visible beside any learned score.

### 3. Streaming live analysis
**Limit removed:** live input reaches only the Visual Universe and the Wave Lab spectrum.
**Approach:** pitch and level from the microphone in an AudioWorklet (YIN in the browser), shown in the Sound Lab as a live tuner and trace.

## Later

- **Projects and sharing.** Group recordings, name them, and export or import a project bundle (the zip export is the first half).
- **Hosted deployment.** Authentication, per-user storage and upload scanning before any public deployment (see plan.md D12). Background jobs would then move from the engine's memory to a persistent queue.
- **Alternative tunings.** Tuning systems besides 12-TET in `Tuning.system`, with cents shown against just intonation.
- **Accessibility of visual data.** Sonified or tabular alternatives for the spectrogram and mood map, beyond the current text descriptions.

## Not planned

- **Emotion as a claim about listeners.** Mood stays a description of acoustic character, with its disclaimer.
- **Guessing who is speaking.** No sex, gender, age, identity, health or emotion-of-the-speaker inference from a voice, and no speaker identification.
- **A mandatory ML stack.** Heavy models stay optional; the default install must run on an ordinary laptop.

- **Phoneme alignment.** Vowel points come from all clear vowel frames; aligning them to the transcript's phonemes would label each point with its vowel.

## Known and accepted

- **A three.js deprecation warning in the browser console** (`THREE.Clock: This module has been deprecated`) on the Visual Universe. It comes from inside @react-three/fiber 9.8.2, the latest stable release, which still creates a `THREE.Clock`; the 10.x line (beta at the time of writing) no longer does. It changes nothing on screen. Upgrade when 10.0 is stable rather than ship a beta renderer to silence a notice.
