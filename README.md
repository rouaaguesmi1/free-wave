FREE-WAVE

The Universal Language of Sound

<p align="center">
  <strong>Where sound becomes mathematics, mathematics becomes music, and music becomes something you can see.</strong>
</p><p align="center">
  <em>Analyze · Translate · Compose · Visualize · Experiment</em>
</p>---

01. What is Free-Wave?

Free-Wave is an interactive, AI-powered musical intelligence and sound exploration environment.

It transforms sound into multiple interconnected representations: mathematical signals, frequencies, musical notes, sheet music, instruments, waveforms, and visual experiences.

The objective is to make sound understandable and manipulatable across different domains.

A user should be able to upload an audio recording, inspect its frequency composition, identify its musical notes, isolate instruments, generate sheet music, experiment with waveforms, and reconstruct the result into a new composition.

Free-Wave is not simply an audio visualizer.

It is a universal sound translation and experimentation studio.

02. Core Philosophy

Everything begins with a sound signal.

A musical recording can be interpreted through several different perspectives:

Perspective| Representation
Physical| Frequency, amplitude, phase, wavelength
Mathematical| Fourier transforms, harmonic series, signal functions
Musical| Notes, chords, scales, rhythm, tempo
Instrumental| Timbre, resonance, instrument signatures
Visual| Waveforms, spectrograms, particles, 3D geometry
Emotional| Perceived tension, energy, brightness, mood
Linguistic| Text, phonetics, syllables, symbolic mappings

The key engineering principle is to create a common representation that connects these perspectives.

03. System Overview

flowchart TD
    A["INPUT SOURCES"] --> B["UNIVERSAL SOUND REPRESENTATION"]

    A1["Audio Files"] --> A
    A2["Microphone"] --> A
    A3["Text and Words"] --> A
    A4["MIDI and Notes"] --> A
    A5["Instrument Recordings"] --> A

    B --> C["ANALYSIS ENGINE"]
    C --> D["TRANSLATION ENGINE"]

    D --> E["WAVE LAB"]
    D --> F["MUSIC STUDIO"]
    D --> G["INSTRUMENT LAB"]
    D --> H["EMOTION ENGINE"]
    D --> I["VISUAL ENGINE"]

    E --> J["INTERACTIVE SOUND EXPERIENCE"]
    F --> J
    G --> J
    H --> J
    I --> J

    J --> K["EXPORT: AUDIO / MIDI / SHEET MUSIC / VISUALS"]

04. Main Modules

4.1 Sound Intelligence

Audio → Mathematical and Musical Analysis

The sound intelligence module accepts audio recordings and extracts meaningful information.

Features:

- Audio upload and microphone recording.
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

4.2 Wave Laboratory

Explore the physics of sound.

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

"v = f × λ"

Sinusoidal wave:

"x(t) = A sin(2πft + φ)"

Where:

- "A": Amplitude.
- "f": Frequency in Hertz.
- "t": Time.
- "φ": Phase.
- "v": Wave propagation speed.
- "λ": Wavelength.

Users should be able to modify these parameters and immediately hear and visualize the result.

4.3 Musical Translation Studio

Sound ↔ Notes ↔ Sheet Music ↔ MIDI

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

Note| Frequency
C4| 261.63 Hz
D4| 293.66 Hz
E4| 329.63 Hz
F4| 349.23 Hz
G4| 392.00 Hz
A4| 440.00 Hz
B4| 493.88 Hz
C5| 523.25 Hz

Frequencies depend on the selected tuning system. The table uses standard equal temperament with A4 = 440 Hz.

4.4 Instrument Universe

Understand the individual identity of every instrument.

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

4.5 Emotion Intelligence

Translate musical characteristics into visual emotional interpretations.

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

Important: emotional interpretation is subjective. Frequency alone cannot establish a person's emotional state. Outputs must be presented as estimated musical mood, not objective psychological measurements.

4.6 Visual Universe

Make sound visible.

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

---

05. Universal Sound Representation (USR)

This is the most important architectural component.

Instead of creating isolated modules that independently process audio, Free-Wave uses a common intermediate data representation.

Every input is converted into a structured representation that other modules can consume.

flowchart LR
    A["Raw Input"] --> B["Input Adapter"]
    B --> C["Audio / Musical Features"]
    C --> D["USR"]

    D --> E["Wave Engine"]
    D --> F["Pitch Engine"]
    D --> G["Instrument Engine"]
    D --> H["Emotion Engine"]
    D --> I["Visual Engine"]

    E --> J["Output Adapters"]
    F --> J
    G --> J
    H --> J
    I --> J

Proposed USR structure

{
  "metadata": {
    "source": "recording.wav",
    "duration": 120.5,
    "sample_rate": 44100,
    "channels": 2
  },
  "audio_features": {
    "rms_energy": [],
    "spectral_centroid": [],
    "spectral_bandwidth": [],
    "spectral_contrast": [],
    "zero_crossing_rate": []
  },
  "frequency": {
    "fundamental_frequencies": [],
    "harmonics": [],
    "spectrogram": []
  },
  "musical_features": {
    "tempo": null,
    "key": null,
    "notes": [],
    "chords": [],
    "beats": []
  },
  "instruments": [],
  "emotional_features": {},
  "visual_parameters": {}
}

This is an initial conceptual schema. The implementation should use typed models, explicit units, timestamps, confidence values, and versioning.

For large audio files, waveform and spectrogram arrays should be stored as separate numerical artifacts rather than embedded directly in JSON.

06. Technical Architecture

Technology Stack

Layer| Technology| Responsibility
Frontend| Next.js + TypeScript| Application interface
Styling| Tailwind CSS| Design system
3D Graphics| Three.js / React Three Fiber| Immersive visualization
Audio Playback| Web Audio API| Playback and synthesis
Audio Processing| Python + NumPy + SciPy| Signal processing
Feature Extraction| Librosa| Audio analysis
Pitch Detection| CREPE / pYIN| Pitch estimation
Transcription| Basic Pitch| Audio-to-MIDI
Source Separation| Demucs| Instrument separation
Backend| FastAPI| API and orchestration
Data Validation| Pydantic| USR schemas
Testing| Pytest + Vitest| Quality assurance

Architecture Diagram

flowchart TB
    subgraph FRONTEND["FRONTEND"]
        UI["Next.js Application"]
        VIS["Three.js Visualization"]
        PLAYER["Audio Player"]
        EDITOR["Musical Editor"]
    end

    subgraph BACKEND["BACKEND"]
        API["FastAPI"]
        SCHEMA["USR / Pydantic"]
        PROCESS["Processing Pipeline"]
    end

    subgraph ENGINES["ANALYSIS ENGINES"]
        DSP["Signal Processing"]
        PITCH["Pitch Detection"]
        MIDI["Music Transcription"]
        SEP["Source Separation"]
        EMOTION["Emotion Classification"]
    end

    subgraph OUTPUT["OUTPUT LAYER"]
        WAVE["Wave Data"]
        NOTES["Musical Notes"]
        SHEET["Sheet Music / MIDI"]
        FEATURES["Audio Features"]
    end

    UI --> API
    VIS --> PLAYER
    API --> SCHEMA
    SCHEMA --> PROCESS
    PROCESS --> DSP
    PROCESS --> PITCH
    PROCESS --> MIDI
    PROCESS --> SEP
    PROCESS --> EMOTION

    DSP --> WAVE
    PITCH --> NOTES
    MIDI --> SHEET
    SEP --> FEATURES
    EMOTION --> FEATURES

    OUTPUT --> API
    API --> UI

07. How to Build Free-Wave

The project should be developed incrementally. Each stage should produce a functional application before introducing more advanced AI capabilities.

Phase 1 — Foundation

Goal: Build the first functional sound laboratory.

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

Completion criteria: A user can upload an audio file and explore its waveform, spectrum, and spectrogram.

Phase 2 — Musical Intelligence

Goal: Convert audio into musical information.

Implement:

1. Pitch detection.
2. Frequency-to-note conversion.
3. Note timeline.
4. Tempo estimation.
5. Chord recognition.
6. MIDI generation.
7. Sheet music rendering.

flowchart TD
    A["Audio Samples"] --> B["Pitch Detection"]
    B --> C["Fundamental Frequency"]
    C --> D["Frequency-to-Note Mapping"]
    D --> E["Note Events"]
    E --> F["MIDI"]
    E --> G["Sheet Music"]
    E --> H["Piano Roll"]

Completion criteria: A user can inspect detected notes and export a musical representation.

Phase 3 — Wave Laboratory

Goal: Make mathematical sound manipulation interactive.

Implement:

1. Waveform generator.
2. Frequency controls.
3. Amplitude controls.
4. Phase controls.
5. Harmonic composition.
6. Wave interference.
7. Real-time audio synthesis.

Completion criteria: A user can construct a wave, manipulate its properties, hear the resulting sound, and observe the changes.

Phase 4 — Instrument Intelligence

Goal: Understand the composition of complex audio.

Implement:

1. Instrument classification.
2. Source separation.
3. Individual instrument playback.
4. Timbre analysis.
5. Harmonic fingerprints.
6. Multi-track visualization.

Completion criteria: A user can inspect a recording and explore its separated instrument tracks when separation is supported by the model.

Phase 5 — Emotion and Visual Intelligence

Goal: Connect audio characteristics with dynamic visual experiences.

Implement:

1. Audio feature extraction.
2. Mood classification.
3. Energy and tension estimation.
4. Visual parameter mapping.
5. Dynamic particle systems.
6. Frequency-reactive 3D environments.

Completion criteria: Visual environments react to actual audio characteristics and provide interpretable mood estimates.

Phase 6 — Universal Translation Studio

Goal: Connect all representations into one environment.

Implement:

1. Text-to-music experiments.
2. Symbol-to-sound mapping.
3. Music-to-visual translation.
4. Wave-to-musical representation.
5. Musical editing.
6. Bidirectional transformations.
7. Export and project management.

Completion criteria: Users can move between supported representations without losing their underlying musical data.

---

08. Repository Structure

Recommended initial organization:

free-wave/
│
├── frontend/
│   ├── app/
│   │   ├── dashboard/
│   │   ├── sound-lab/
│   │   ├── wave-lab/
│   │   ├── music-studio/
│   │   ├── instrument-lab/
│   │   └── emotion-lab/
│   │
│   ├── components/
│   │   ├── visualizations/
│   │   ├── audio/
│   │   ├── music/
│   │   └── interface/
│   │
│   ├── hooks/
│   ├── services/
│   └── public/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── engines/
│   │       ├── signal/
│   │       ├── pitch/
│   │       ├── transcription/
│   │       ├── separation/
│   │       ├── instruments/
│   │       ├── emotion/
│   │       └── visualization/
│   │
│   └── tests/
│
├── shared/
│   └── schemas/
│
├── examples/
│   ├── audio/
│   └── midi/
│
├── docs/
│   ├── architecture.md
│   ├── signal-processing.md
│   ├── universal-sound-representation.md
│   └── roadmap.md
│
├── scripts/
├── .gitignore
├── README.md
└── LICENSE

09. API Design

Initial API endpoints:

Method| Endpoint| Purpose
POST| "/api/audio/upload"| Upload audio
POST| "/api/audio/analyze"| Analyze recording
GET| "/api/audio/{id}/waveform"| Retrieve waveform
GET| "/api/audio/{id}/spectrum"| Retrieve spectrum
GET| "/api/audio/{id}/spectrogram"| Retrieve spectrogram
POST| "/api/music/transcribe"| Audio-to-MIDI
POST| "/api/music/detect-notes"| Detect notes
POST| "/api/instruments/separate"| Separate sources
POST| "/api/wave/generate"| Generate waveform
POST| "/api/music/convert"| Convert musical representations

10. Getting Started

Prerequisites

- Node.js 20+
- Python 3.11+
- Git
- FFmpeg

Clone the repository

git clone https://github.com/YOUR_USERNAME/free-wave.git
cd free-wave

Backend setup

cd backend

python -m venv .venv

Activate the environment:

Windows:

.venv\Scripts\activate

Linux / macOS:

source .venv/bin/activate

Install dependencies:

pip install fastapi uvicorn numpy scipy librosa soundfile pydantic python-multipart

Start the backend:

uvicorn app.main:app --reload

Frontend setup

cd frontend

npm install
npm install three @react-three/fiber @react-three/drei lucide-react

Start the frontend:

npm run dev

Open:

http://localhost:3000

The initial setup covers the foundation. Advanced modules such as source separation and transcription require their additional model dependencies.

11. Development Priorities

The recommended implementation order:

Priority| Component| Complexity
P0| Audio upload and playback| Low
P0| Waveform visualization| Low
P0| FFT frequency analysis| Medium
P0| Interactive Wave Lab| Medium
P1| Pitch detection| Medium
P1| Spectrogram| Medium
P1| Note visualization| Medium
P1| MIDI export| Medium
P2| Instrument separation| High
P2| Emotion classification| High
P2| Advanced 3D visualization| High
P3| Text-to-music| High
P3| Universal translation system| High

Do not attempt to implement all modules simultaneously.

The first objective is to establish the shared representation and a reliable audio-analysis pipeline.

12. Engineering Challenges

Free-Wave involves several non-trivial technical problems.

Challenge| Engineering approach
Polyphonic pitch detection| Multi-pitch estimation and transcription models
Harmonic ambiguity| Fundamental frequency estimation and harmonic analysis
Instrument overlap| Source separation
Real-time processing| Web Audio API, streaming and optimized DSP
Audio synchronization| Shared timestamps and sample-based timing
Large recordings| Chunked processing and caching
Emotion ambiguity| Multi-feature classification and uncertainty
Music notation accuracy| Quantization and musical context
Translation consistency| Versioned USR and explicit conversion rules

Scientific accuracy

Several distinctions must remain explicit:

- A spectrum is not the same as a spectrogram.
- A frequency peak is not necessarily a musical note.
- A complex audio recording may contain several simultaneous pitches.
- Instrument separation is not equivalent to instrument recognition.
- A waveform cannot uniquely identify its original musical source.
- Emotional interpretation cannot be reduced to a single frequency.

Free-Wave should communicate uncertainty rather than present estimated results as exact measurements.

13. Testing Strategy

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

14. Future Possibilities

Free-Wave can eventually expand into:

- Procedural music generation.
- Sound-to-image translation.
- Mathematical music composition.
- Interactive sound sculpture.
- Experimental generative art.
- Voice and phonetic analysis.
- Custom musical symbol languages.
- Spatial audio visualization.
- AI-assisted music composition.
- Educational physics and music laboratories.

The long-term goal is to create an environment where users can explore sound not only as something they hear, but as something they can inspect, understand, and transform.

---

15. Project Roadmap

flowchart TD
    A["FREE-WAVE"] --> B["FOUNDATION"]
    B --> C["SOUND ANALYSIS"]
    C --> D["MUSICAL INTELLIGENCE"]
    D --> E["WAVE LABORATORY"]
    E --> F["INSTRUMENT INTELLIGENCE"]
    F --> G["EMOTION ENGINE"]
    G --> H["VISUAL UNIVERSE"]
    H --> I["UNIVERSAL TRANSLATION"]
    I --> J["COMPLETE SOUND ECOSYSTEM"]

    style A fill:#54258c,color:#fff
    style J fill:#54258c,color:#fff

16. The Vision

Music is not just sound.

It is vibration, mathematics, structure, frequency, rhythm, perception, and expression.

Free-Wave aims to connect these dimensions in one interactive environment.

A place where you can see a sound, understand a frequency, discover a note, isolate an instrument, manipulate a wave, translate a thought into music, and explore the invisible structure of sound.

---

<p align="center">
  <strong>FREE-WAVE</strong><br/>
  <em>Explore the invisible language of sound.</em>
</p>