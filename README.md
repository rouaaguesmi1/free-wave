<h1 align="center">FREE-WAVE</h1>

<p align="center"><strong>The Universal Language of Sound</strong></p>

<p align="center">
  <strong>Where sound becomes mathematics, mathematics becomes music, and music becomes something you can see.</strong>
</p>
<p align="center">
  <em>Analyze · Translate · Compose · Visualize · Experiment</em>
</p>

<p align="center">
  <img src="docs/media/hero.gif" width="560" alt="The Free-Wave dashboard trace: moving the pointer across it changes the pitch from left to right and adds harmonics from bottom to top, turning a sine wave into a sawtooth.">
</p>

<p align="center">
  <a href="#10-getting-started">Getting started</a> ·
  <a href="#04-main-modules">The labs</a> ·
  <a href="#06-technical-architecture">Architecture</a> ·
  <a href="#09-api-design">API</a> ·
  <a href="docs/">Documentation</a> ·
  <a href="#license">License</a>
</p>

---

## Contents

1. [What is Free-Wave?](#01-what-is-free-wave)
2. [Core Philosophy](#02-core-philosophy)
3. [System Overview](#03-system-overview)
4. [Main Modules](#04-main-modules)
5. [Universal Sound Representation (USR)](#05-universal-sound-representation-usr)
6. [Technical Architecture](#06-technical-architecture)
7. [How to Build Free-Wave](#07-how-to-build-free-wave)
8. [Repository Structure](#08-repository-structure)
9. [API Design](#09-api-design)
10. [Getting Started](#10-getting-started)
11. [Development Priorities](#11-development-priorities)
12. [Engineering Challenges](#12-engineering-challenges)
13. [Testing Strategy](#13-testing-strategy)
14. [Future Possibilities](#14-future-possibilities)
15. [Project Roadmap](#15-project-roadmap)
16. [The Vision](#16-the-vision)

---

## 01. What is Free-Wave?

Free-Wave is an interactive musical intelligence and sound exploration environment.

It transforms sound into multiple interconnected representations: mathematical signals, frequencies, musical notes, sheet music, instruments, waveforms, and visual experiences.

The objective is to make sound understandable and manipulatable across different domains.

A user should be able to upload an audio recording, inspect its frequency composition, identify its musical notes, isolate instruments, generate sheet music, experiment with waveforms, and reconstruct the result into a new composition.

Free-Wave is not simply an audio visualizer.

It is a universal sound translation and experimentation studio.

<p align="center">
  <img src="docs/media/dashboard.png" alt="Free-Wave dashboard: the headline 'See what you hear.', a live oscilloscope trace, the list of eight labs and recent recordings.">
</p>

## 02. Core Philosophy

Everything begins with a sound signal.

A musical recording can be interpreted through several different perspectives:

| Perspective | Representation |
|---|---|
| Physical | Frequency, amplitude, phase, wavelength |
| Mathematical | Fourier transforms, harmonic series, signal functions |
| Musical | Notes, chords, scales, rhythm, tempo |
| Instrumental | Timbre, resonance, instrument signatures |
| Visual | Waveforms, spectrograms, particles, 3D geometry |
| Emotional | Perceived tension, energy, brightness, mood |
| Linguistic | Text, phonetics, syllables, symbolic mappings |

The key engineering principle is to create a common representation that connects these perspectives.

## 03. System Overview

```mermaid
flowchart TD
    A["INPUT SOURCES"] --> B["UNIVERSAL SOUND REPRESENTATION"]

    A1["Audio Files"] --> A
    A2["Microphone"] --> A
    A3["Text and Words"] --> A
    A4["MIDI and Notes"] --> A
    A5["Instrument Recordings"] --> A
    A6["Speech"] --> A

    B --> C["ANALYSIS ENGINE"]
    C --> D["TRANSLATION ENGINE"]

    D --> E["WAVE LAB"]
    D --> F["MUSIC STUDIO"]
    D --> G["INSTRUMENT LAB"]
    D --> H["EMOTION ENGINE"]
    D --> I["VISUAL ENGINE"]
    D --> V["VOICE LAB"]

    E --> J["INTERACTIVE SOUND EXPERIENCE"]
    F --> J
    G --> J
    H --> J
    I --> J
    V --> J

    J --> K["EXPORT: AUDIO / MIDI / SHEET MUSIC / SUBTITLES / VISUALS"]
```

## 04. Main Modules

Every module below is built and running. Each one reads the same analysis of a recording, so a sound opened in one lab is already understood by all the others.

| Module | Lab in the app | Route |
|---|---|---|
| 4.1 Sound Intelligence | Sound Lab | `/sound-lab` |
| 4.2 Wave Laboratory | Wave Lab | `/wave-lab` |
| 4.3 Musical Translation Studio | Music Studio | `/music-studio` |
| 4.4 Instrument Universe | Instrument Lab | `/instrument-lab` |
| 4.5 Emotion Intelligence | Emotion Lab | `/emotion-lab` |
| 4.6 Visual Universe | Visual Universe | `/visual-universe` |
| 4.7 Universal Translation | Translation Studio | `/translation-studio` |
| 4.8 Voice and Speech | Voice Lab | `/voice-lab` |

### 4.1 Sound Intelligence

*Audio → Mathematical and Musical Analysis*

The sound intelligence module accepts audio recordings and extracts meaningful information.

Features:

- Audio upload and microphone recording.
- Live input: a tuner and pitch trace from the microphone, measured in the browser as you play.
- Waveform extraction.
- Short-Time Fourier Transform (STFT).
- Frequency spectrum analysis.
- Fundamental frequency estimation.
- Harmonic detection.
- Pitch and note detection.
- BPM and beat estimation.
- Key and chord estimation.
- Audio segmentation.

Expected outputs:

- Waveform.
- Spectrogram.
- Frequency distribution.
- Detected notes.
- Musical timeline.
- Audio analysis metadata.

<p align="center">
  <img src="docs/media/sound-lab.png" alt="Sound Lab with a mixed recording: waveform, a log-frequency spectrogram showing drum hits and chord tones, the averaged spectrum with its strongest peak labelled C5, and measurements such as level, dynamic range and median pitch.">
</p>

**Listen live** turns the microphone into a tuner: the note, how many cents sharp or flat it is, the frequency to a tenth of a hertz, the input level, and a trace of the last ten seconds of pitch. It runs in the browser (YIN in an AudioWorklet, about 47 readings a second), so nothing is recorded or uploaded. It follows one note at a time; chords and noise leave gaps.

<p align="center">
  <img src="docs/media/live.gif" width="820" alt="Live input in the Sound Lab while a C major scale plays into the microphone: the note readout steps from C4 up to C5 and back, the cents needle stays in the green in-tune band, and the pitch trace on the right climbs in steps with the level strip pulsing underneath each note.">
</p>

### 4.2 Wave Laboratory

*Explore the physics of sound.*

An interactive scientific environment where users can manipulate sound waves and observe their behavior.

Features:

- Sine waves.
- Square waves.
- Triangle waves.
- Sawtooth waves.
- Frequency manipulation.
- Amplitude manipulation.
- Phase shifting.
- Harmonic composition.
- Wave interference.
- Resonance visualization.
- Real-time synthesis.

Mathematical foundation:

Frequency and wavelength:

```math
v = f \times \lambda
```

Sinusoidal wave:

```math
x(t) = A \sin(2\pi f t + \varphi)
```

Where:

- $A$: Amplitude.
- $f$: Frequency in Hertz.
- $t$: Time.
- $\varphi$: Phase.
- $v$: Wave propagation speed.
- $\lambda$: Wavelength.

Users should be able to modify these parameters and immediately hear and visualize the result.

<p align="center">
  <img src="docs/media/wave.gif" width="820" alt="Wave Lab stepping through experiments: a single tone, a perfect fifth, a square wave built from harmonics, beating between 440 and 444 Hz, then two waves in cancellation whose phase is swept from 180° to 0° until they reinforce each other.">
</p>

<details>
<summary>Full Wave Lab screen</summary>

<img src="docs/media/wave-lab.png" alt="Wave Lab: experiment presets, oscilloscope of two beating waves and their sum, per-oscillator frequency, amplitude, phase and shape controls, a live spectrum and the beat-frequency readout.">
</details>

### 4.3 Musical Translation Studio

*Sound ↔ Notes ↔ Sheet Music ↔ MIDI*

This module connects physical sound with musical notation.

Features:

- Audio-to-MIDI transcription.
- Pitch-to-note conversion.
- Note-to-frequency conversion.
- Chord recognition.
- Scale identification.
- Piano roll.
- Sheet music generation.
- MIDI editing.
- Musical composition.

A fundamental reference:

| Note | Frequency |
|---|---|
| C4 | 261.63 Hz |
| D4 | 293.66 Hz |
| E4 | 329.63 Hz |
| F4 | 349.23 Hz |
| G4 | 392.00 Hz |
| A4 | 440.00 Hz |
| B4 | 493.88 Hz |
| C5 | 523.25 Hz |

Frequencies depend on the selected tuning system. The table uses standard equal temperament with A4 = 440 Hz.

<p align="center">
  <img src="docs/media/roll.gif" width="820" alt="Music Studio playing back a transcription: the playhead moves across the piano roll, the melody in amber and the chords and bass under it in grey light up as they sound, and the chord lane above reads C, Am, F, G.">
</p>

Transcription is polyphonic: the melody is tracked note by note, and the chords and bass under it are read from the recording with the melody removed. The score puts them on a grand staff, melody above and accompaniment below.

The time signature is read from the recording too: where the chords change, where the bass and kick drum land, and whether beats split in two or in three. A waltz is written in 3/4 with its pickup note before bar 1, a jig-like piece in 6/8 with a dotted-quarter tempo, and triplets inside 4/4 get their bracketed 3. The Music Studio says which signature it chose and why, draws the bar lines in the piano roll, and puts the same signature in the MIDI and MusicXML exports.

Transcriptions can be corrected in place: select a note, move it with the arrow keys or delete it, and the score, playback and exports follow. **Save corrections** stores them with the recording, beside the original transcription, so they survive reloads and **Restore transcription** always works.

<p align="center">
  <img src="docs/media/edit.gif" width="820" alt="Editing notes in the piano roll: a C5 is selected and raised four semitones to E5, then a B4 is selected and deleted; the header counts the unsaved corrections, which are then saved with 'Save corrections'.">
</p>

<details>
<summary>Full Music Studio screen</summary>

<img src="docs/media/music-studio.png" alt="Music Studio with the waltz example: key C major, 120 BPM, time signature 3/4 at 88% confidence ('3 beats a bar, each split in two'), the piano roll with bar lines every three beats, and a grand-staff score in 3/4 that opens with a one-beat pickup before bar 1, then the chord timeline and a note-frequency converter.">
</details>

### 4.4 Instrument Universe

*Understand the individual identity of every instrument.*

Features:

- Instrument classification.
- Instrument isolation.
- Timbre analysis.
- Harmonic fingerprints.
- Attack, decay, sustain and release analysis.
- Frequency comparison.
- Instrument visualization.
- Multi-track reconstruction.

Potential instrument categories:

- Piano.
- Guitar.
- Violin.
- Cello.
- Flute.
- Drums.
- Synthesizers.
- Human voice.

Instrument recognition and source separation are separate tasks. The system should distinguish between identifying an instrument and actually isolating its audio.

The Instrument Lab gives two opinions side by side. **By the rules** reasons from attack, sustain, harmonics and vibrato and lists its evidence. **By the trained model** is a small network trained on NSynth recordings of real instruments. On instruments it never heard in training, it names the right one of ten families for 39 % of single notes and 47 % of instruments (chance is 10 %). Its probabilities are calibrated to that record, so it seldom sounds sure. When no family reaches 35 %, the page says "No clear answer" and shows what it leans towards. On the bundled synthesised examples it has no clear answer, and the rules are the better guide. Recordings analysed before the model existed get a **Run the trained model** button that leaves score corrections alone.

<p align="center">
  <img src="docs/media/instrument-lab.png" alt="Instrument Lab on the mixed demo: the rule-based family estimates with confidence and evidence beside the trained model, which has no clear answer and lists what it leans towards; the harmonic fingerprint, the note envelope, timbre measurements, and a stem mixer with a waveform, volume, mute and solo for each separated stem.">
</p>

### 4.5 Emotion Intelligence

*Translate musical characteristics into visual emotional interpretations.*

The emotion engine explores relationships between audio features and perceived emotional characteristics.

Possible dimensions:

- Energy.
- Tension.
- Calmness.
- Brightness.
- Melancholy.
- Excitement.
- Complexity.
- Intensity.

The engine can combine acoustic features with machine-learning predictions.

> [!IMPORTANT]
> Emotional interpretation is subjective. Frequency alone cannot establish a person's emotional state. Outputs must be presented as estimated musical mood, not objective psychological measurements.

<p align="center">
  <img src="docs/media/emotion-lab.png" alt="Emotion Lab: the valence-arousal map with the recording's position and an uncertainty ring, the estimated mood label with its confidence, the evidence it is based on, a disclaimer, and eight mood dimensions.">
</p>

### 4.6 Visual Universe

*Make sound visible.*

The visual engine transforms audio features into interactive visual environments.

Visual representations:

- Real-time waveforms.
- Frequency spectrums.
- Spectrograms.
- Floating particles.
- 3D sound structures.
- Harmonic geometries.
- Multi-instrument visual layers.
- Reactive visual environments.

The visual system should respond to actual audio data rather than random animation.

<p align="center">
  <img src="docs/media/universe.gif" width="560" alt="Visual Universe: a torus of coloured particles turning while the recording plays; bass swells it, mid frequencies turn it and treble makes it shimmer.">
</p>

Colour comes from the key on the circle of fifths, the shape from the music's character, and the motion from the live spectrum of the recording or the microphone.

### 4.7 Universal Translation

*Text ↔ Symbols ↔ Melody ↔ Audio*

Text and symbol sequences become melodies through explicit, deterministic mappings (letters, syllables or character codes onto a chosen scale). The melody can be played, exported, or rendered to audio and analysed like any recording, which closes the loop back to the Music Studio.

<p align="center">
  <img src="docs/media/translation-studio.png" alt="Translation Studio: a sentence typed into the text box, the mapping controls (syllables, pentatonic major scale, home note D4, piano, 96 BPM), the melody written as note names above each syllable, a piano roll and export buttons.">
</p>

### 4.8 Voice and Speech

*What was said, and how it was said.*

Speak into the microphone or upload a recording, and the Voice Lab does two separate things with it:

- **Speech to text.** [Whisper](https://github.com/openai/whisper) runs on this machine through [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (CTranslate2, 8-bit on the CPU, no PyTorch). Every word gets a start time and a confidence; the transcript follows the playhead, a click on a word plays from there, and it exports as text, SRT subtitles or WebVTT. Three model sizes: tiny (75 MB), base (145 MB, the default) and small (484 MB, the one to use outside English). The model downloads once, the first time it is used; audio never leaves the machine.
- **Voice measurements.** The pitch of the voice drawn as intonation, in semitones around the speaker's own median, with phrases, pauses and rising or falling phrase endings; speaking pitch, range and variation; speaking rate in syllables per second; and the vowel resonances (formants F1 to F3) plotted on a vowel chart against reference vowels.

<p align="center">
  <img src="docs/media/voice-lab.png" alt="Voice Lab: the intonation trace of a spoken English clip with phrase bands, a rising ending on the question and the words under the trace; the Whisper transcript with the word 'rises' highlighted at the playhead and export buttons; voice readings (speaking pitch 176 Hz, range 138 to 224 Hz, 4.4 syllables per second, 3 pauses, formants F1 346, F2 1857, F3 3031 Hz); and a vowel chart with the voice's vowel frames against reference vowels.">
</p>

The measurements describe the sound, never the person: Free-Wave does not guess sex, gender, age, identity or health from a voice. Whisper can mishear names and rare words, and in noisy or musical recordings it can write words that were not said; words heard with low confidence are drawn fainter. Speech to text is optional (`pip install -r requirements-speech.txt`); without it the voice measurements still work.

---

## 05. Universal Sound Representation (USR)

This is the most important architectural component.

Instead of creating isolated modules that independently process audio, Free-Wave uses a common intermediate data representation.

Every input is converted into a structured representation that other modules can consume.

```mermaid
flowchart LR
    A["Raw Input"] --> B["Input Adapter"]
    B --> C["Audio / Musical Features"]
    C --> D["USR"]

    D --> E["Wave Engine"]
    D --> F["Pitch Engine"]
    D --> G["Instrument Engine"]
    D --> H["Emotion Engine"]
    D --> I["Visual Engine"]
    D --> K["Voice and Speech Engines"]

    E --> J["Output Adapters"]
    F --> J
    G --> J
    H --> J
    I --> J
    K --> J
```

### USR structure (v1.4.0)

The schema is defined once in Pydantic ([`backend/app/schemas/usr.py`](backend/app/schemas/usr.py)), exported as JSON Schema to [`shared/schemas/usr.schema.json`](shared/schemas/usr.schema.json), and generated into TypeScript types for the frontend. It uses typed models, explicit units, timestamps, confidence values, and versioning.

A real USR, trimmed, for the `chord-progression.wav` example:

```json
{
  "usr_version": "1.4.0",
  "metadata": {
    "source": "chord-progression.wav",
    "origin": "upload",
    "duration_s": 8.46,
    "sample_rate_hz": 44100,
    "channels": 1
  },
  "stages_completed": ["signal", "frequency", "musical", "timbre", "emotion", "visual", "separation"],
  "audio_features": {
    "rms_energy": { "units": "amplitude (linear RMS)", "frame_rate_hz": 43.07, "values": ["…"] },
    "integrated_rms_dbfs": -8.13
  },
  "frequency": {
    "fundamental_frequencies": { "method": "pyin", "median_hz": 523.28, "voiced_fraction": 0.95 },
    "spectrogram": { "url": "/api/audio/{id}/spectrogram", "description": "STFT magnitude (uint8, base64)" }
  },
  "musical_features": {
    "tempo": { "bpm": 120.36, "confidence": 0.85 },
    "meter": {
      "numerator": 4, "denominator": 4, "beats_per_bar": 4, "subdivision": "simple",
      "first_downbeat_s": 0.0697, "confidence": 0.899,
      "evidence": ["chords change on beat 1 in 4 of 4 changes", "low notes start on beat 1 in 4 of 4 cases", "…"]
    },
    "key": { "label": "C major", "confidence": 0.522 },
    "notes": [
      { "start_s": 0.0, "end_s": 0.51, "midi": 72, "name": "C5", "frequency_hz": 523.251, "velocity": 113, "confidence": 0.616, "voice": "melody" },
      { "start_s": 0.07, "end_s": 6.15, "midi": 48, "name": "C3", "frequency_hz": 130.813, "velocity": 84, "confidence": 0.908, "voice": "accompaniment" }
    ],
    "edited_notes": null,
    "chords": [
      { "start_s": 0.0, "end_s": 2.04, "label": "C", "confidence": 0.998 },
      { "start_s": 2.04, "end_s": 4.04, "label": "Am", "confidence": 1.0 }
    ]
  },
  "instruments": [
    {
      "family": "Wind (flute, clarinet, sax)",
      "confidence": 0.447,
      "evidence": ["energy concentrated in the lowest harmonics", "breathy onset (46 ms)", "breath-sustained tone (sustain 0.86)"]
    }
  ],
  "instruments_learned": {
    "model": "nsynth-mlp-1",
    "families": [
      { "family": "Organ", "probability": 0.248 },
      { "family": "Guitar", "probability": 0.171 },
      { "family": "Keyboard (piano, electric piano)", "probability": 0.168 }
    ],
    "notes_used": 16, "agreement": 0.5,
    "note": "A small network trained on 4,096 single notes from 53 NSynth instruments (CC BY 4.0). Tested on instruments it never heard, …"
  },
  "emotional_features": { "valence": 0.216, "arousal": 0.203, "mood_label": "Joyful / uplifting", "confidence": 0.399 },
  "visual_parameters": { "palette": ["#ae0404", "#d66e05", "#95044d", "#06e073", "#037c7c"], "geometry": "torus", "pulse_bpm": 120.36 }
}
```

A spoken recording opened in the Voice Lab adds two sections (trimmed; real values from the English test clip):

```json
{
  "stages_completed": ["signal", "frequency", "voice", "speech"],
  "voice": {
    "pitch": { "median_hz": 176, "low_hz": 138, "high_hz": 224, "range_semitones": 8.4, "variability_semitones": 2.4, "confidence": 0.37 },
    "phrases": ["… 4 phrases: start_s, end_s, median_hz, final_slope_st_per_s, contour (rising / falling / level / unvoiced)"],
    "rate": { "syllables": 42, "articulation_rate": 4.4, "speech_rate": 3.3, "pause_count": 3, "pause_total_s": 2.2, "confidence": 0.75 },
    "formants": { "f1_hz": 346, "f2_hz": 1857, "f3_hz": 3031, "frames": 104, "confidence": 0.85 }
  },
  "speech": {
    "engine": "faster-whisper",
    "model": "base",
    "language": "en",
    "language_confidence": 1.0,
    "text": "Sound is a wave of pressure moving through the air. Can you hear how my voice rises at the end of a question? …",
    "segments": [
      { "start_s": 0.0, "end_s": 2.48, "text": "Sound is a wave of pressure moving through the air.", "words": ["… each word with start_s, end_s, confidence"] }
    ]
  }
}
```

Both are computed only when asked for (they are not part of "Analyse everything"), so music recordings never pay for them.

For large audio files, waveform and spectrogram arrays are stored as separate numerical artifacts rather than embedded directly in JSON; the USR references them by URL.

Full field reference: [docs/universal-sound-representation.md](docs/universal-sound-representation.md).

## 06. Technical Architecture

### Technology Stack

| Layer | Technology | Responsibility | In use |
|---|---|---|---|
| Frontend | Next.js 16 + React 19 + TypeScript | Application interface | Yes |
| Styling | Tailwind CSS 4 | Design system | Yes |
| 3D Graphics | Three.js / React Three Fiber | Immersive visualization | Yes |
| Audio Playback | Web Audio API | Playback and synthesis | Yes |
| Sheet music | OpenSheetMusicDisplay | MusicXML rendering | Yes |
| Audio Processing | Python + NumPy + SciPy | Signal processing | Yes |
| Feature Extraction | Librosa | Audio analysis | Yes |
| Pitch Detection | pYIN (CREPE planned) | Pitch estimation | pYIN |
| Transcription | pYIN note segmentation (Basic Pitch planned) | Audio-to-MIDI | Built-in |
| MIDI | mido | MIDI files | Yes |
| Source Separation | HPSS + band split, Demucs optional | Instrument separation | Built-in, Demucs if installed |
| Speech to text | faster-whisper (Whisper on CTranslate2, int8, CPU) | Transcripts with word times | Optional install |
| Voice analysis | pYIN, intensity envelope, LPC formants (NumPy, SciPy, Librosa) | Intonation, pace, vowels | Built-in |
| Backend | FastAPI | API and orchestration | Yes |
| Data Validation | Pydantic | USR schemas | Yes |
| Testing | Pytest + Vitest | Quality assurance | Yes |

### Architecture Diagram

```mermaid
flowchart TB
    subgraph FRONTEND["FRONTEND · Next.js"]
        UI["Seven labs + dashboard"]
        VIS["Canvas scopes · Three.js universe"]
        PLAYER["Web Audio player and synth"]
        EDITOR["Piano roll editor · sheet music"]
    end

    subgraph BACKEND["BACKEND · FastAPI"]
        API["API routers"]
        SCHEMA["USR / Pydantic"]
        PROCESS["Processing pipeline"]
        STORE[("Filesystem store<br/>usr.json · samples · stems")]
    end

    subgraph ENGINES["ANALYSIS ENGINES"]
        DSP["Signal processing"]
        PITCH["Pitch detection"]
        MIDI["Music transcription"]
        SEP["Source separation"]
        TIMBRE["Timbre and instruments"]
        EMOTION["Emotion estimate"]
        VMAP["Visual mapping"]
    end

    subgraph OUTPUT["OUTPUT LAYER"]
        WAVE["Wave data"]
        NOTES["Musical notes"]
        SHEET["Sheet music / MIDI / WAV"]
        FEATURES["Audio features"]
    end

    UI --> API
    EDITOR --> API
    VIS --> PLAYER
    API --> SCHEMA
    SCHEMA --> PROCESS
    PROCESS --> STORE
    PROCESS --> DSP
    PROCESS --> PITCH
    PROCESS --> MIDI
    PROCESS --> SEP
    PROCESS --> TIMBRE
    PROCESS --> EMOTION
    PROCESS --> VMAP

    DSP --> WAVE
    PITCH --> NOTES
    MIDI --> SHEET
    SEP --> FEATURES
    TIMBRE --> FEATURES
    EMOTION --> FEATURES
    VMAP --> FEATURES

    OUTPUT --> API
    API --> UI
```

### Analysis pipeline

Stages are registered with their prerequisites and run in dependency order. The USR is saved after every stage, so a failure part-way keeps the work already done, and expensive intermediates (the pitch track, the STFT) are cached per recording.

```mermaid
flowchart LR
    S["signal<br/>waveform · features · loudness"] --> F["frequency<br/>pYIN f0 · peaks · harmonics"]
    F --> M["musical<br/>notes · tempo · key · chords"]
    M --> T["timbre<br/>envelope · fingerprint · families"]
    T --> E["emotion<br/>valence · arousal · dimensions"]
    E --> V["visual<br/>palette · geometry · pulse"]
    X["separation<br/>(on demand)"]

    style X stroke-dasharray: 5 5
```

### From upload to a lab

```mermaid
sequenceDiagram
    actor User
    participant Lab as Lab (browser)
    participant API as FastAPI
    participant Pipe as Pipeline
    participant Disk as Store

    User->>Lab: Drop a file or record
    Lab->>API: POST /api/audio/upload
    API->>Disk: original + mono samples + empty USR
    API-->>Lab: USR (metadata only)
    Lab->>API: POST /api/audio/analyze
    loop each missing stage
        API->>Pipe: run stage
        Pipe->>Disk: save USR
    end
    API-->>Lab: complete USR
    Lab->>API: GET waveform / spectrogram / exports
    API-->>Lab: views, MIDI, MusicXML, WAV
    Note over Lab: Every other lab now opens<br/>the same recording instantly
```

### Design

The interface follows one design system ([docs/design-system.md](docs/design-system.md)): an instrument-panel palette with a single phosphor trace colour, serif italic titles, tabular figures for every measurement, motion only where it carries data, and a layout that holds from desktop to phone.

<p align="center">
  <img src="docs/media/mobile.png" width="820" alt="Three phone-width screens: the dashboard, the Sound Lab and the Music Studio, with the lab navigation as a scrolling strip at the top.">
</p>

More on the architecture: [docs/architecture.md](docs/architecture.md).

## 07. How to Build Free-Wave

The project should be developed incrementally. Each stage should produce a functional application before introducing more advanced AI capabilities.

All six phases are complete. The full log of how each step was built is in [blueprint.md](blueprint.md); the plan and decisions are in [plan.md](plan.md).

### Phase 1 — Foundation ✅

**Goal:** Build the first functional sound laboratory.

Implement:

1. Next.js application.
2. FastAPI backend.
3. Audio upload.
4. Audio playback.
5. Waveform visualization.
6. Frequency spectrum.
7. Spectrogram.
8. Basic signal-processing API.

Signal-processing workflow:

```mermaid
flowchart TD
    A["Upload Audio"] --> B["Validate Format"]
    B --> C["Decode Audio"]
    C --> D["Extract Samples"]
    D --> E["Calculate Waveform"]
    D --> F["Apply FFT / STFT"]
    F --> G["Generate Frequency Spectrum"]
    F --> H["Generate Spectrogram"]
    E --> I["Visualization"]
    G --> I
    H --> I
```

**Completion criteria:** A user can upload an audio file and explore its waveform, spectrum, and spectrogram.

### Phase 2 — Musical Intelligence ✅

**Goal:** Convert audio into musical information.

Implement:

1. Pitch detection.
2. Frequency-to-note conversion.
3. Note timeline.
4. Tempo estimation.
5. Chord recognition.
6. MIDI generation.
7. Sheet music rendering.

```mermaid
flowchart TD
    A["Audio Samples"] --> B["Pitch Detection"]
    B --> C["Fundamental Frequency"]
    C --> D["Frequency-to-Note Mapping"]
    D --> E["Note Events"]
    E --> F["MIDI"]
    E --> G["Sheet Music"]
    E --> H["Piano Roll"]
```

**Completion criteria:** A user can inspect detected notes and export a musical representation.

### Phase 3 — Wave Laboratory ✅

**Goal:** Make mathematical sound manipulation interactive.

Implement:

1. Waveform generator.
2. Frequency controls.
3. Amplitude controls.
4. Phase controls.
5. Harmonic composition.
6. Wave interference.
7. Real-time audio synthesis.

**Completion criteria:** A user can construct a wave, manipulate its properties, hear the resulting sound, and observe the changes.

### Phase 4 — Instrument Intelligence ✅

**Goal:** Understand the composition of complex audio.

Implement:

1. Instrument classification.
2. Source separation.
3. Individual instrument playback.
4. Timbre analysis.
5. Harmonic fingerprints.
6. Multi-track visualization.

**Completion criteria:** A user can inspect a recording and explore its separated instrument tracks when separation is supported by the model.

### Phase 5 — Emotion and Visual Intelligence ✅

**Goal:** Connect audio characteristics with dynamic visual experiences.

Implement:

1. Audio feature extraction.
2. Mood classification.
3. Energy and tension estimation.
4. Visual parameter mapping.
5. Dynamic particle systems.
6. Frequency-reactive 3D environments.

**Completion criteria:** Visual environments react to actual audio characteristics and provide interpretable mood estimates.

### Phase 6 — Universal Translation Studio ✅

**Goal:** Connect all representations into one environment.

Implement:

1. Text-to-music experiments.
2. Symbol-to-sound mapping.
3. Music-to-visual translation.
4. Wave-to-musical representation.
5. Musical editing.
6. Bidirectional transformations.
7. Export and project management.

**Completion criteria:** Users can move between supported representations without losing their underlying musical data.

```mermaid
flowchart LR
    T["Text / symbols"] -->|mapping| N["Notes"]
    W["Wave Lab patch"] -->|render| A["Audio"]
    N -->|render| A
    A -->|analyse| U["USR"]
    U -->|transcribe| N
    N -->|export| O["MIDI · MusicXML · WAV"]
    U -->|map| V["Visual parameters"]
```

### Voice and Speech ✅ (added after the first release)

**Goal:** Read speech the way the other labs read music.

1. Local speech to text with word timestamps, model chosen per transcription.
2. Intonation, phrases and pauses from the pitch track.
3. Speaking rate from syllable nuclei.
4. Formants and a vowel chart.
5. Transcript export (text, SRT, WebVTT) and inclusion in the project bundle.

**Completion criteria:** A recording made with the microphone can be transcribed and measured on the same machine, without sending audio anywhere.

### Time Signatures and Triplets ✅ (roadmap item)

**Goal:** Write scores in the meter the music is in.

1. Meter from per-beat evidence: chord changes, bass notes, low-frequency hits and accents.
2. Simple or compound time from how each beat divides.
3. A score grid that holds 16ths and 8th-note triplets, chosen beat by beat.
4. Pickup bars, compound metronome marks, and the time signature in MIDI export and import.

**Completion criteria:** The bundled waltz, 6/8 and triplet recordings come out in 3/4, 6/8 and 4/4 with triplets, with bar 1 in the right place.

### Live Microphone Analysis ✅ (roadmap item)

**Goal:** Show pitch and level while someone plays or sings, not only after a recording.

1. YIN pitch detection in an AudioWorklet, off the page's main thread.
2. A tuner: note, cents, frequency and level, steadied so one stray frame doesn't move it.
3. A scrolling ten-second pitch trace with the level underneath.

**Completion criteria:** A steady A4 reads "A4, 440.0 Hz, in tune", a scale is followed note by note, and leaving the page releases the microphone.

### Learned Instrument Recognition ✅ (roadmap item, first model)

**Goal:** A trained second opinion beside the rule-based instrument families.

1. Per-note features shared by training and the app: mel spectrum, spectral shape, envelope, harmonic levels, pitch.
2. A one-hidden-layer network in plain numpy (56 KB, no new dependency), trained on the NSynth test split with notes cut short, mixed into chords, put under accompaniment and noise.
3. Leave-one-instrument-out scoring and probability calibration, so the stated probability matches how often it is right on unseen instruments.
4. Both opinions in the Instrument Lab; "No clear answer" below 35 %.

**Completion criteria:** Retrainable with one script; honest scores on instruments it never heard (39 % per note, 47 % per instrument, chance 10 %). Accuracy is limited by the 53 instruments in the split (see [docs/roadmap.md](docs/roadmap.md)).

---

## 08. Repository Structure

```text
free-wave/
│
├── frontend/                    Next.js studio
│   ├── app/
│   │   ├── page.tsx             dashboard (live trace, labs, recent recordings)
│   │   ├── sound-lab/
│   │   ├── music-studio/
│   │   ├── wave-lab/
│   │   ├── instrument-lab/
│   │   ├── emotion-lab/
│   │   ├── visual-universe/
│   │   ├── translation-studio/
│   │   └── voice-lab/
│   │
│   ├── components/
│   │   ├── visualizations/      canvas scopes, hero trace, 3D universe
│   │   ├── audio/               intake, transport, stem mixer
│   │   ├── music/               piano roll, sheet music
│   │   ├── voice/               intonation trace, transcript, vowel chart
│   │   └── interface/           navigation rack, controls, lab frame
│   │
│   ├── hooks/                   selected recording, USR loading, audio player
│   └── lib/                     API client, note maths, synth, generated USR types
│
├── backend/                     FastAPI engine
│   ├── app/
│   │   ├── api/                 HTTP routers
│   │   ├── core/                settings, errors, filesystem storage
│   │   ├── schemas/             USR (Pydantic)
│   │   ├── services/            analysis pipeline, audio service
│   │   └── engines/
│   │       ├── signal/
│   │       ├── pitch/
│   │       ├── transcription/
│   │       ├── separation/
│   │       ├── instruments/
│   │       ├── emotion/
│   │       ├── visualization/
│   │       ├── wave/
│   │       ├── translation/
│   │       ├── voice/           intonation, pace, formants
│   │       └── speech/          Whisper (optional)
│   │
│   ├── scripts/                 schema export
│   └── tests/
│
├── shared/
│   └── schemas/                 usr.schema.json
│
├── examples/
│   ├── audio/                   generated test recordings
│   └── midi/
│
├── docs/
│   ├── architecture.md
│   ├── signal-processing.md
│   ├── universal-sound-representation.md
│   ├── design-system.md
│   ├── roadmap.md
│   └── media/                   screenshots and GIFs used here
│
├── scripts/                     example generator
├── plan.md                      planning and decisions
├── blueprint.md                 step-by-step build log
├── LICENSE                      PolyForm Noncommercial 1.0.0
└── README.md
```

## 09. API Design

Interactive documentation is served by the backend at `/docs`.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/audio/upload` | Upload audio |
| POST | `/api/audio/analyze` | Analyze recording (all stages, or the ones named) |
| POST | `/api/jobs` | Start an analysis, separation or transcription (`kind: "speech"`, with `model` and `language`) in the background |
| GET | `/api/jobs/{id}/{kind}` | Job progress: state, current stage, estimate |
| GET | `/api/jobs/{id}` | Every job known for a recording (empty list when none) |
| GET | `/api/audio` | List recordings |
| GET, DELETE | `/api/audio/{id}` | Read the USR / delete the recording |
| GET | `/api/audio/{id}/file` | Stream the original audio |
| GET | `/api/audio/{id}/waveform` | Retrieve waveform |
| GET | `/api/audio/{id}/spectrum` | Retrieve spectrum (whole file or a time window) |
| GET | `/api/audio/{id}/spectrogram` | Retrieve spectrogram |
| POST | `/api/music/detect-notes` | Detect notes |
| PUT, DELETE | `/api/music/{id}/notes` | Save corrected notes / restore the transcription |
| POST | `/api/music/transcribe` | Audio-to-MIDI / MusicXML / WAV |
| POST | `/api/music/render` | Export edited or generated notes |
| POST | `/api/music/import-midi` | Read a MIDI file into notes |
| POST | `/api/music/convert` | Convert musical representations |
| GET | `/api/music/{id}/export/{fmt}` | Download MIDI, MusicXML or WAV |
| POST | `/api/wave/generate` | Generate waveform |
| GET | `/api/wave/coefficients/{shape}` | Fourier coefficients of a wave shape |
| GET | `/api/instruments/engines` | Which separation engines are available |
| POST | `/api/instruments/analyze` | Timbre and instrument estimates |
| POST | `/api/instruments/separate` | Separate sources |
| GET | `/api/instruments/{id}/stems/{stem}` | Download a stem |
| POST | `/api/emotion/analyze` | Estimated mood |
| POST | `/api/visual/parameters` | Visual parameters |
| GET | `/api/translate/schemes` | Available text-to-music mappings |
| POST | `/api/translate/text` | Text to melody |
| POST | `/api/translate/symbols` | Symbols to melody |
| POST | `/api/translate/to-audio` | Render notes to a recording and analyse it |
| POST | `/api/translate/wave-to-audio` | Render a Wave Lab patch and analyse it |
| GET | `/api/speech/engines` | Whether speech to text is installed, and which Whisper models are downloaded |
| GET | `/api/speech/{id}/export/{fmt}` | Download the transcript as `txt`, `srt` or `vtt` |
| GET | `/api/projects/{id}/export` | Project bundle (zip, with the transcript when there is one) |
| GET | `/api/health` | Health check |

Errors share one shape: `{"error": {"code": "...", "message": "..."}}`.

## 10. Getting Started

### Prerequisites

- Node.js 20+
- Python 3.11+
- Git
- FFmpeg (optional: WAV, FLAC, OGG and MP3 decode without it; other formats fall back to it)

### Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/free-wave.git
cd free-wave
```

### Backend setup

```bash
cd backend
python -m venv .venv
```

Activate the environment:

```bash
# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt

# Optional, for neural source separation (large download, CPU-heavy):
pip install -r requirements-ml.txt

# Optional, for speech to text in the Voice Lab (about 400 MB, no PyTorch;
# the Whisper model, 75 to 484 MB, downloads the first time it is used):
pip install -r requirements-speech.txt
```

Start the backend (http://localhost:8000, interactive API docs at `/docs`):

```bash
uvicorn app.main:app --reload
```

Run the tests:

```bash
python -m pytest
```

### Frontend setup

```bash
cd frontend
npm install
```

The frontend reads the engine's address from `NEXT_PUBLIC_API_URL`. Copy `.env.example` to `.env.local` and change it if the backend is not on `http://localhost:8000`.

Start the frontend:

```bash
npm run dev
```

Open http://localhost:3000.

Checks: `npm test` (unit tests), `npm run typecheck`, `npm run lint`, `npm run build`.

### Example recordings

With the backend environment active, run this from the repository root:

```bash
python scripts/generate_examples.py
```

It writes test recordings and MIDI files to `examples/` (a tuning tone, a scale, a chord progression, beating tones, a drum groove and a mixed demo). Upload any of them in the Sound Lab.

All analysis runs on the bundled DSP engine. Neural separation (Demucs) is the only module that needs extra model dependencies, and the Instrument Lab offers it only when it is installed.

## 11. Development Priorities

The recommended implementation order:

| Priority | Component | Complexity | Status |
|---|---|---|---|
| P0 | Audio upload and playback | Low | ✅ Done |
| P0 | Waveform visualization | Low | ✅ Done |
| P0 | FFT frequency analysis | Medium | ✅ Done |
| P0 | Interactive Wave Lab | Medium | ✅ Done |
| P1 | Pitch detection | Medium | ✅ Done |
| P1 | Spectrogram | Medium | ✅ Done |
| P1 | Note visualization | Medium | ✅ Done |
| P1 | MIDI export | Medium | ✅ Done |
| P2 | Instrument separation | High | ✅ Spectral built in, Demucs optional |
| P2 | Emotion classification | High | ✅ Feature-based estimate |
| P2 | Advanced 3D visualization | High | ✅ Done |
| P3 | Text-to-music | High | ✅ Done |
| P3 | Universal translation system | High | ✅ Done |
| P3 | Speech to text and voice analysis | High | ✅ Done (Whisper optional) |

Do not attempt to implement all modules simultaneously.

The first objective is to establish the shared representation and a reliable audio-analysis pipeline.

## 12. Engineering Challenges

Free-Wave involves several non-trivial technical problems.

| Challenge | Engineering approach | In Free-Wave |
|---|---|---|
| Polyphonic pitch detection | Multi-pitch estimation and transcription models | Melody by pYIN; chords and bass by harmonic-template NMF on the melody-removed signal; grand-staff scores |
| Harmonic ambiguity | Fundamental frequency estimation and harmonic analysis | Melody is removed before chords are read (below) |
| Instrument overlap | Source separation | HPSS + band split; Demucs when installed |
| Real-time processing | Web Audio API, streaming and optimized DSP | Wave Lab and live spectra run in the browser |
| Audio synchronization | Shared timestamps and sample-based timing | One clock per player; stems start sample-locked |
| Large recordings | Chunked processing and caching | Every frame-local step in overlapping 60 s blocks; streamed decoding and separation; background jobs with progress. An hour analyses in about 6 min with a 1.5 GB peak; uploads up to 2 h and 1 GB by default, with free disk space checked first |
| Emotion ambiguity | Multi-feature classification and uncertainty | Evidence, confidence cap and disclaimer |
| Music notation accuracy | Quantization and musical context | Onset-lag compensation; short gaps held, not written as rests |
| Translation consistency | Versioned USR and explicit conversion rules | USR v1.4.0; deterministic mappings; round-trip tests |

How harmonic ambiguity is handled when a melody is louder than its chords:

```mermaid
flowchart LR
    A["Harmonic part<br/>(HPSS)"] --> B["Track melody f0<br/>(pYIN)"]
    B --> C{"Does f0 really sound?<br/>energy within 20 dB of peak"}
    C -- yes --> D["Notch f0 and its harmonics<br/>±40 cents"]
    C -- "no (virtual fundamental)" --> E["Leave the frame alone"]
    D --> F["Accompaniment chroma"]
    E --> F
    F --> G{"Accompaniment more than<br/>18 dB below the signal?"}
    G -- yes --> H["No chord: a single line"]
    G -- no --> I["Match chord templates<br/>per beat"]
```

### Scientific accuracy

Several distinctions must remain explicit:

- A spectrum is not the same as a spectrogram.
- A frequency peak is not necessarily a musical note.
- A complex audio recording may contain several simultaneous pitches.
- Instrument separation is not equivalent to instrument recognition.
- A waveform cannot uniquely identify its original musical source.
- Emotional interpretation cannot be reduced to a single frequency.

Free-Wave should communicate uncertainty rather than present estimated results as exact measurements.

How every measurement is computed, and where each method stops being trustworthy: [docs/signal-processing.md](docs/signal-processing.md).

## 13. Testing Strategy

Every engine should have independent tests.

Suggested validation:

- Generate known sine waves and verify their frequency estimates.
- Test frequency-to-note conversion against equal-tempered references.
- Compare detected pitches against labeled recordings.
- Validate MIDI timing and note duration.
- Compare source separation using appropriate audio metrics.
- Measure processing latency.
- Test synchronization between audio playback and visualization.
- Verify USR schema compatibility.

The project should maintain a small benchmark collection of known audio samples, including monophonic tones, chords, percussion, and multi-instrument recordings.

What runs today:

| Suite | Command | Covers |
|---|---|---|
| Backend | `python -m pytest` (in `backend/`) | 168 tests: spectrum peaks on synthesised tones, note conversion, pitch and transcription, accompaniment notes under a louder melody, tempo, key, chords, time signatures (3/4, 6/8, triplets in 4/4, pickup bars), the trained instrument model (level-independent features, the shipped model file, older recordings filled in without re-transcribing), MIDI and grand-staff MusicXML, saved corrections, blocked processing equal to whole-signal results, background jobs, a full disk refused cleanly, synthesis, translation round trips, formants, intonation and speaking rate on synthesised vowels, transcripts and subtitle exports, every API route, path-traversal attempts |
| Schema | `python scripts/export_schema.py --check` (in `backend/`) | The shared USR schema matches the Pydantic models |
| Frontend | `npm test`, `npm run typecheck`, `npm run lint`, `npm run build` | 45 tests (note maths, the piano-roll window, bar lines and bar numbers from the meter, word timing and joining in transcripts, the live pitch detector and the AudioWorklet itself on synthetic tones), types against the generated USR, React rules, production build |

Benchmark collection (`scripts/generate_examples.py`), each with known ground truth:

| Recording | What it checks | Result |
|---|---|---|
| `a440.wav` | Tuning reference | A4, no key, no chord |
| `c-major-scale.wav` | Monophonic transcription | C4 … C5 exact, C major, 100 BPM, no accompaniment notes invented |
| `chord-progression.wav` | Chords and accompaniment notes under a melody | C · Am · F · G, melody 16/16, 120 BPM; accompaniment notes precision 0.93, recall 0.98 |
| `beat-interference.wav` | Two close tones (440 / 444 Hz) beating | Pitch read as A4; no chords invented |
| `drum-groove.wav` | Percussion | No key or chords, percussion family; 4/4 from the kick drum alone (confidence 0.33) |
| `waltz.wav` | 3/4 with a pickup | 3/4 at 120 BPM, bar 1 at 0.53 s after a one-beat pickup |
| `six-eight.wav` | Compound time | 6/8 at 80 dotted quarters per minute (the beat tracker's 40 corrected) |
| `triplets.wav` | Triplets inside 4/4 | 4/4 at 100 BPM, triplet beats written as tuplets |
| `mixed-demo.wav` | Separation and polyphony in a full mix | Harmonic, percussive, bass and melodic stems; accompaniment notes precision 0.88, recall 0.86 |

## 14. Future Possibilities

Free-Wave can eventually expand into:

- Procedural music generation.
- Sound-to-image translation.
- Mathematical music composition.
- Interactive sound sculpture.
- Experimental generative art.
- Phoneme-level alignment and pronunciation practice.
- Custom musical symbol languages.
- Spatial audio visualization.
- AI-assisted music composition.
- Educational physics and music laboratories.

The long-term goal is to create an environment where users can explore sound not only as something they hear, but as something they can inspect, understand, and transform.

---

## 15. Project Roadmap

```mermaid
flowchart TD
    A["FREE-WAVE"] --> B["FOUNDATION ✓"]
    B --> C["SOUND ANALYSIS ✓"]
    C --> D["MUSICAL INTELLIGENCE ✓"]
    D --> E["WAVE LABORATORY ✓"]
    E --> F["INSTRUMENT INTELLIGENCE ✓"]
    F --> G["EMOTION ENGINE ✓"]
    G --> H["VISUAL UNIVERSE ✓"]
    H --> I["UNIVERSAL TRANSLATION ✓"]
    I --> V["VOICE AND SPEECH ✓"]
    V --> M["TIME SIGNATURES AND TRIPLETS ✓"]
    M --> L["LIVE MICROPHONE ANALYSIS ✓"]
    L --> N["LEARNED INSTRUMENT RECOGNITION ✓"]
    N --> J["COMPLETE SOUND ECOSYSTEM"]

    style A fill:#54258c,color:#fff
    style J fill:#54258c,color:#fff
```

Next step: train the instrument model on many more instruments (NSynth's full training split has 953). Polyphonic transcription, saved corrections, long recordings, time signatures, live microphone analysis and a first learned instrument model are done. Details and the reasoning behind each: [docs/roadmap.md](docs/roadmap.md).

## 16. The Vision

Music is not just sound.

It is vibration, mathematics, structure, frequency, rhythm, perception, and expression.

Free-Wave aims to connect these dimensions in one interactive environment.

A place where you can see a sound, understand a frequency, discover a note, isolate an instrument, manipulate a wave, translate a thought into music, and explore the invisible structure of sound.

---

## License

Free-Wave is licensed under the [PolyForm Noncommercial License 1.0.0](LICENSE).

**You may** use, study, modify and share it for noncommercial purposes: personal projects, learning, teaching, research, hobby and amateur music, and use by charities, schools, public research bodies and government institutions.

**You may not** use it for any commercial purpose: selling it or a product built on it, offering it as a paid service, or using it in a business to make money.

Anyone who shares a copy must include the license and this notice:

```text
Required Notice: Copyright (c) 2026 Rouaa Guesmi
```

For commercial use, contact the author for a separate license.

Free-Wave depends on open-source libraries (Next.js, React, three.js, FastAPI, librosa and others) that keep their own licenses.

The instrument model (`backend/app/engines/instruments/nsynth_family_model.npz`) was trained on the NSynth dataset by Google Inc., used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): Jesse Engel, Cinjon Resnick, Adam Roberts, Sander Dieleman, Douglas Eck, Karen Simonyan and Mohammad Norouzi, "Neural Audio Synthesis of Musical Notes with WaveNet Autoencoders", 2017. The dataset itself is not included.

---

<p align="center">
  <strong>FREE-WAVE</strong><br/>
  <em>Explore the invisible language of sound.</em>
</p>
