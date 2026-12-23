# Free-Wave — Build Plan

> This file holds **all planning**: scope, decisions, phase breakdown, task checklists and open questions.
> The step-by-step log of what was actually built lives in [blueprint.md](blueprint.md).
> Source of truth for the product vision: [README.md](README.md).

Last updated: 2026-12-22 (build complete; see §7)

---

## 1. Goal

Build Free-Wave as described in the README: a sound analysis, translation and experimentation studio with a
Next.js frontend and a FastAPI backend, connected through one shared data model, the **Universal Sound
Representation (USR)**.

We build it in the README's six phases. Each phase has to leave the app working before the next one starts.

---

## 2. Environment (detected 2026-12-22)

| Tool    | Version    | Notes                                                                                  |
|---------|------------|----------------------------------------------------------------------------------------|
| Node.js | 24.4.0     | OK (README requires 20+)                                                               |
| npm     | 10.7.0     | OK                                                                                     |
| Python  | 3.12.1     | OK (README requires 3.11+)                                                             |
| Git     | 2.39.1     | OK                                                                                     |
| FFmpeg  | not installed | Not required for WAV/FLAC/OGG/MP3: `soundfile` (libsndfile ≥1.1) decodes these. Other formats (m4a/aac) need FFmpeg; the API returns a clear error instead. |
| OS      | Windows 11 | The repo sits in OneDrive. `node_modules` and `.venv` are git-ignored, but OneDrive may still try to sync them. |

---

## 3. Key decisions (made without asking. Correct any of these and I will adapt)

| # | Decision | Why | Alternative |
|---|----------|-----|-------------|
| D1 | **Monorepo** with `frontend/`, `backend/`, `shared/`, `docs/`, as in README §08 | Follows the README | — |
| D2 | **USR is defined once in Pydantic** (backend). A script exports JSON Schema to `shared/schemas/usr.schema.json`, and TypeScript types are generated from it | One source of truth, so frontend and backend cannot drift | Hand-maintained TS types |
| D3 | **Large arrays (waveform, spectrogram) are stored as `.npy` artifacts** beside `usr.json` and served by dedicated endpoints, downsampled on request | README §05: "store as separate numerical artifacts" | Embed in JSON (too large) |
| D4 | **Storage = local filesystem** (`backend/storage/<audio_id>/`). No database | Simplest option that works for a single-user studio | SQLite/Postgres later if multi-user is needed |
| D5 | **Light DSP first, heavy ML optional.** Pitch = librosa pYIN. Transcription = pYIN note segmentation. Separation = HPSS + spectral band split, with a Demucs adapter detected at runtime. CREPE and Basic Pitch adapters are not built yet (docs/roadmap.md) | Demucs/CREPE need PyTorch/TensorFlow (several GB). The default install stays small and runs on any laptop. Optional engines are picked up automatically when installed | Make PyTorch mandatory |
| D6 | **Instrument & emotion results are labelled as estimates with confidence values.** No trained classifier ships by default: instrument family is a heuristic over timbre features, and mood is a valence/arousal model built from tempo, mode, energy and brightness | README §12 "communicate uncertainty". A trained model needs a dataset we don't have | Train a classifier (later, optional) |
| D7 | **Wave Lab synthesis runs in the browser** (Web Audio API) for zero-latency feedback. The backend `/api/wave/generate` gives identical math for WAV export and for tests | Real-time needs client-side audio | Server-side streaming (too much latency) |
| D8 | **Visualizations:** Canvas 2D for waveform, spectrum, spectrogram and piano roll (fast, simple). React Three Fiber for the 3D Visual Universe | Canvas handles large arrays better than SVG | — |
| D9 | **Sheet music:** backend exports **MusicXML**, and the frontend renders it with OpenSheetMusicDisplay | MusicXML is the standard interchange format. One export serves both display and download | VexFlow with hand layout |
| D10 | **MIDI:** `mido` on the backend | Small, pure-Python, reliable | pretty_midi (pulls more deps) |
| D11 | **Testing:** pytest for every engine (synthetic sines with known frequency), Vitest for frontend music math | README §13 | — |
| D12 | **No authentication** in v1 (local studio) | Not in README scope | Add when deploying publicly |
| D13 | ~~Dark "laboratory" UI, one accent per module, monospace for measurements~~ **Superseded by D16** after the design-refactor brief | — | — |
| D14 | **Dev ports 8010 / 3010 on this machine**, set through `frontend/.env.local` (`NEXT_PUBLIC_API_URL`) | Another program already holds 8000 and 3000 here. Defaults in the docs stay 8000 / 3000 | Stop the other program |
| D15 | **CORS allows any `localhost` / `127.0.0.1` port** (regex) plus `CORS_ORIGINS` | A local studio shouldn't break because a dev port changed | Exact origin list only |
| D16 | **Design system in `docs/design-system.md`**: ink / porcelain / phosphor palette, Instrument Serif italic display + Instrument Sans text, tabular figures instead of monospace, one bold element per page (the live trace), no shadows/glow/gradients | The design-refactor brief: designed, not decorated | — |
| D17 | **Fonts self-hosted** via `@fontsource` packages | Works offline, no third-party requests | Google Fonts CDN |
| D18 | **Sheet music on a porcelain "paper" panel** inside the dark UI | Notation is read black-on-light; inverting it hurts legibility | Dark-themed notation |
| D19 | **Visual QA with `playwright-core` driving the installed Edge** (no browser download) | Screenshots at 1440 / 820 / 390, console-error capture, keyboard and a11y checks | Full Playwright with bundled browsers |
| D20 | **Chords are read from the accompaniment**: the tracked melody (f0 and harmonics, only where the f0 really sounds) is notched out of the spectrum first | A melody louder than its chords otherwise hides them (found on the chord-progression example) | Bass-register chroma only |
| D21 | **Score quantisation removes onset lag and articulation gaps** (circular-mean grid phase; gaps ≤ a 16th are held) | Detected onsets trail by 30–50 ms, which flipped rounding and wrote spurious rests | Coarser grid |
| D22 | **Backend dev server runs without `--reload`** on this machine | File watching misses edits under OneDrive; restart after backend changes | Polling reloader |
| D23 | **License: PolyForm Noncommercial 1.0.0** | The owner wants no business or for-profit use. PolyForm is written for software (CC BY-NC is meant for media) | All rights reserved; a custom license |
| D24 | **Polyphony without a model**: melody from pYIN, everything under it from harmonic-template NMF (fixed 1/h templates, KL updates) on a semitone-centred CQT of the melody-removed signal; each note carries `voice` | Keeps the default install DSP-only (D-ML optional); measured 0.93 / 0.98 and 0.88 / 0.86 precision / recall on the examples | Basic Pitch as a required dependency |
| D25 | **Saved corrections live beside the transcription** (`musical_features.edited_notes`, USR 1.1.0), never over it | Exports use the corrections; Restore always gets the original back; re-analysis clears them | Overwrite `notes` |
| D26 | **Grand staff when there is accompaniment**: melody on the treble staff, the rest as chord slices on the bass staff, edges snapped to chord changes or barlines | A single staff of mixed voices was unreadable | One staff per voice per stem |
| D27 | **Long recordings: 60 s overlapping blocks for every frame-local step, streamed decode and separation** (`signal/blocks.py`) | Memory flat in length instead of linear; results equal to whole-signal ones (tested) | Downsample harder; refuse long files |
| D28 | **Analysis and separation run as background jobs** (one worker thread, per-recording lock, progress polled every 0.8 s, resumed after reload) | An hour of audio takes minutes; an HTTP request should not | Celery/Redis queue (needed only for a hosted deployment) |
| D29 | **Default caps raised** to 2 hours and 1 GB per upload, still env-configurable | Measured memory, time and disk (blueprint step 11.6) | Keep 10 min |
| D30 | **Stay on @react-three/fiber 9.8.2** and accept its `THREE.Clock` deprecation notice | The only release without it is a 10.0 beta | Ship the beta |
| D31 | **Speech-to-text with faster-whisper (CTranslate2), optional** (`requirements-speech.txt`), run on the CPU in int8 | Local: audio never leaves the machine; no PyTorch (about 400 MB installed instead of several GB); 0.12 s per second of speech with the base model | Browser Web Speech API (sends audio to Google or Microsoft); openai-whisper (needs PyTorch) |
| D32 | **Whisper model chosen per transcription** (tiny 75 MB, base 145 MB, small 484 MB), each downloaded once from Hugging Face on first use, after a free-space check | base is word-perfect on clear English but makes mistakes in French; small is better outside English. The user's disk is the constraint, so they choose | One fixed model |
| D33 | **Samples, not files, go to Whisper**: Free-Wave decodes and resamples to 16 kHz itself | faster-whisper's own decoder breaks with the PyAV release pip installs (`metadata_errors`); our decoder is already tested on every format | Pin PyAV |
| D34 | **Voice analysis is DSP and on demand** (stage `voice`, not part of "Analyse everything"): speaking-pitch statistics, phrase-final intonation, LPC formants and a vowel chart, syllable nuclei for speaking rate, pauses | Meaningless for music, so it runs only when the Voice Lab asks; no new dependency | A neural voice model |
| D35 | **No inference of sex, gender, age or identity from the voice** | Pitch and formants overlap widely between people; such labels would be guesses about a person, not measurements of a sound. Vowel references are averages across adult speakers | — |
| D36 | **A new Voice Lab page** (appended to the rack, so existing lab indices stay put), with its own recorder in the empty state | Speech is a different kind of recording from music: its own display (intonation trace), transcript and readings | Panels inside the Sound Lab |
| D37 | **Meter from per-beat evidence**: chord changes, accent (onset strength) and bass onsets at each tracked beat, grouped in 3 or 4; beats split in two (simple) or three (compound) from where the off-beat onsets fall | Chords change and basses strike on downbeats far more often than elsewhere, and all three are already measured. Candidates 3/4, 4/4, 6/8, 9/8: 2/4 is written as 4/4 and 12/8 as 6/8, because the audio alone rarely tells those apart | A learned downbeat tracker (madmom: needs a model and an old NumPy) |
| D38 | **Score grid of 12 divisions per quarter**, snapped beat by beat: 16ths, or 8th-note triplets in a beat whose onsets fit thirds clearly better; compound meters use 16ths of the dotted beat | 12 holds both 16ths (3) and triplet 8ths (4), so one score mixes them; deciding per beat keeps straight passages straight | A global triplet switch |
| D39 | **Barlines follow the detected downbeats**, with a pickup bar when the music starts before the first downbeat | A bar that begins at second 0 of the file puts every downbeat in the wrong place | Leading rests |
| D40 | **USR 1.3.0: `musical_features.meter`** (numerator, denominator, beats per bar, subdivision, first downbeat, confidence, evidence); every MusicXML and MIDI export and the render endpoint take it; 4/4 from the start of the file when there is none | Additive; edited notes, imported MIDI and translations keep working without it | — |
| D41 | **Live pitch runs in the browser**: YIN in an AudioWorklet built from the same `lib/yin.ts` the tests run, decimated to 24 kHz; readings steadied over 150 ms for the tuner | No upload, no latency from the engine, no main-thread jank; one source of truth for the detector | A server-side stream (WebSocket): rejected, it would send the microphone off the machine for no gain |
| D42 | **Learned instrument families beside the rules**: a 101-feature, one-hidden-layer network in plain numpy (56 KB `.npz`), trained on the NSynth test split (4,096 notes, 53 instruments, CC BY 4.0) with notes cut to 0.25–2 s and mixed into chords, accompaniment and noise; scored leave-one-instrument-out; probabilities calibrated by a temperature fitted on those held-out answers; "No clear answer" below 35 %. USR 1.4.0 adds `instruments_learned` | Training and the app share one feature function; no new dependency; the stated probability matches how often it is right on instruments it never heard | A random split of notes: rejected, it scores the same instruments it trained on and overstates accuracy. Replacing the rules: rejected, the model cannot explain itself and is weaker on synthesised tones. The validation split: no gain, it holds the same 53 instruments |

---

## 4. Phase plan & checklists

Legend: `[ ]` todo · `[~]` in progress · `[x]` done

### Phase 0 — Scaffolding
- [x] Repo structure (README §08), `.gitignore`, `plan.md`, `blueprint.md`
- [x] Backend: FastAPI app, config, health endpoint, CORS
- [x] Frontend: Next.js + TypeScript + Tailwind, app shell, navigation between labs
- [x] USR Pydantic models v1 + schema export + TS type generation
- [x] Test runners working (pytest, vitest)

### Phase 1 — Foundation (Sound Intelligence basics)
- [x] `POST /api/audio/upload`: validate format and size, decode, store
- [x] `POST /api/audio/analyze`: build USR (metadata + basic features)
- [x] `GET /api/audio/{id}/waveform`: min/max envelope, downsampled to N points
- [x] `GET /api/audio/{id}/spectrum`: averaged magnitude spectrum (FFT)
- [x] `GET /api/audio/{id}/spectrogram`: STFT in dB, downsampled
- [x] `GET /api/audio/{id}/file`: stream the original for playback
- [x] Audio features: RMS, spectral centroid/bandwidth/contrast, ZCR
- [x] Frontend Sound Lab: drag-drop upload, mic recording, player, waveform with playhead, spectrum, spectrogram
- [x] Tests: known sine → spectrum peak at the right frequency

### Phase 2 — Musical Intelligence
- [x] Pitch engine (pYIN, C2–C7) → f0 track with confidence
- [x] Frequency ↔ note conversion (equal temperament, configurable A4)
- [x] Note segmentation → note events (onset, offset, pitch, velocity, confidence)
- [x] Tempo + beats (librosa beat tracker)
- [x] Key estimation (Krumhansl-Schmuckler on chroma)
- [x] Chord recognition (chroma template matching on the accompaniment: melody notched out first)
- [x] MIDI export, MusicXML export
- [x] `POST /api/music/detect-notes`, `POST /api/music/transcribe`, `POST /api/music/convert`
- [x] Frontend Music Studio: piano roll, note timeline, chords, key/tempo cards, sheet music, downloads
- [x] Tests: synthetic A4 → "A4"; C-major scale → correct note sequence; MIDI round-trip

### Phase 3 — Wave Laboratory
- [x] Oscillators: sine/square/triangle/sawtooth with frequency, amplitude and phase
- [x] Harmonic builder (additive synthesis, per-harmonic amplitude and phase)
- [x] Interference: two or more waves, sum visualized, beat frequency shown
- [x] Live oscilloscope + spectrum of the synthesized output
- [x] Physics readout: v = fλ (wavelength in air), period, note name
- [x] `POST /api/wave/generate` (WAV download, same math)
- [x] Tests: generated wave equations match analytic values

### Phase 4 — Instrument Intelligence
- [x] Timbre features: ADSR envelope, harmonic fingerprint (relative harmonic amplitudes), spectral flatness, inharmonicity
- [x] Instrument-family estimation (heuristic, with confidence), clearly labelled
- [x] Separation: HPSS (harmonic/percussive) + band stems (bass < 250 Hz, melodic 250 Hz–6 kHz). Demucs adapter if installed
- [x] `POST /api/instruments/separate`, `GET /api/instruments/{id}/stems/{stem}`
- [x] Frontend Instrument Lab: stem mixer (mute/solo/volume), multi-track waveforms (drawn at mix level, click to seek), harmonic fingerprint chart, ADSR chart

### Phase 5 — Emotion & Visual Intelligence
- [x] Emotion engine: energy, tension, brightness, calmness, complexity → valence/arousal + mood label + uncertainty
- [x] Time-varying mood curve
- [x] Visual parameter mapping (USR.visual_parameters)
- [x] Frontend Emotion Lab: mood map (valence/arousal plane), dimension bars, mood timeline, disclaimer
- [x] Visual Universe: R3F particle field + harmonic geometry driven by a live AnalyserNode and USR features

### Phase 6 — Universal Translation Studio
- [x] Text → music (deterministic letter/syllable → pitch/rhythm mapping, several mapping schemes)
- [x] Symbol → sound mapping (custom symbol alphabet)
- [x] Wave → musical representation (frequency → note name, cents, MIDI number)
- [x] Note editing in piano roll → re-export MIDI/MusicXML/WAV (Music Studio: select, transpose, delete; saved to the USR as `edited_notes`, restorable; D25)
- [x] Project management: list analyses, delete, export bundle (zip: USR + MIDI + MusicXML + stems)
- [x] Dashboard page tying all modules together

### Phase 8 — Voice (requested after the first release)
- [x] Speech engine: faster-whisper wrapper, model download with a free-space check, segments and words with timestamps and confidence, language detection or choice
- [x] Voice engine: pitch statistics, phrases and pauses, phrase-final contour, LPC formants and vowel points, syllable rate
- [x] USR 1.2.0: `voice`, `speech`; stages `voice` and `speech` run on demand
- [x] API: speech job kind, `/api/speech/engines`, transcript export (TXT, SRT, VTT); voice via the analysis job
- [x] Voice Lab page: recorder, intonation trace with phrases and playhead, transcript that follows playback, vowel chart, readings
- [x] Tests on synthetic voices (known formants, rising and falling glides, syllable trains) and a faked Whisper model; a real run checked locally
- [x] Docs: README, architecture, signal-processing, USR, roadmap; blueprint steps 12.x

### Phase 9 — Roadmap: time signatures and triplets (requested after Phase 8)
- [x] Meter engine: beat-strength periodicity (3 or 4), simple or compound, first downbeat, confidence and evidence
- [x] Tempo octave fix for slow, bass-heavy music (found while testing the 6/8 example)
- [x] Score: 12-division grid, per-beat triplet snapping, tuplet notation, pickup bar, time signature, compound metronome mark
- [x] MIDI export with the time signature; MIDI import reads it back
- [x] USR 1.3.0 `musical_features.meter`; render endpoint takes a meter
- [x] Music Studio: time signature reading, downbeats in the piano roll, "Bars at the playhead" from the meter; **Read time signature** for recordings analysed before 1.3.0
- [x] Examples with known meter (a 3/4 waltz, a 6/8 piece, a 4/4 piece with triplets) and tests
- [x] Docs and blueprint 13.x

### Phase 10 — Roadmap: streaming live analysis
- [x] YIN detector (`lib/yin.ts`) with tests on synthetic tones, including the worklet's own source
- [x] AudioWorklet from that source, microphone without echo cancellation or noise suppression, released on leaving the page
- [x] Sound Lab **Listen live**: tuner (note, cents, Hz, level) and a ten-second pitch and level trace
- [x] Verified in Edge through a fake microphone (A440, C major scale), at 390 px, and on the production build
- [x] Docs, README GIF, blueprint 14.x

### Phase 11 — Roadmap: learned instrument recognition
- [x] NSynth test split streamed into extraction over verified HTTPS (MD5 checked), kept outside OneDrive: 517 MB
- [x] `learned.note_features` shared by training and the app; `scripts/train_instrument_model.py` (features, evaluate, train)
- [x] Leave-one-instrument-out evaluation, instrument-balanced weights, a six-setting sweep, calibration (D42)
- [x] Timbre stage writes `instruments_learned`; `/api/instruments/recognise` fills in older recordings without re-transcribing
- [x] Instrument Lab: both opinions side by side, "No clear answer" below 35 %, run button for older recordings
- [x] Tests (9 new), docs, README screenshot, blueprint 15.x
- [ ] More instruments: NSynth's training split (953 instruments, 22 GB) streamed through feature extraction, which needs no disk space but a long download; waits for the user's go-ahead

### Phase 7 — Hardening & docs
- [x] docs/architecture.md, signal-processing.md, universal-sound-representation.md, roadmap.md
- [x] Example audio generated by script (examples/audio)
- [x] README "Getting Started" verified against the real commands
- [x] Full test pass, lint and type-check clean

---

## 5. Risks

| Risk | Mitigation |
|------|------------|
| librosa/numba install problems on Windows | Python 3.12 wheels exist. Fall back to scipy-only implementations if needed |
| Long recordings → slow analysis / big arrays | Block processing keeps memory flat (D27), background jobs with progress (D28), caps 2 hours and 1 GB per upload (D29), downsampled endpoints, results cached on disk |
| Polyphonic transcription without a model misses notes in dense mixes | Melody (pYIN) + accompaniment (NMF, D24), each note labelled by voice, precision/recall published per example; corrections can be saved (D25). Basic Pitch stays the optional upgrade |
| Heuristic instrument/emotion results look authoritative | Always show confidence and a short "estimate" explanation in the UI |
| OneDrive syncing node_modules | Documented; the user may exclude the folder |

---

## 6. Open questions for the user

1. Install the heavy ML engines? This needs PyTorch, several GB. **Default: no.** Demucs works if installed (`requirements-ml.txt`); Basic Pitch / CREPE adapters are on the roadmap.
2. Deploy target (local only vs. hosted)? **Default: local only.**
3. Commit after each phase? **Default: I leave changes uncommitted and you commit; tell me if you want me to commit per phase.**

---

## 7. Status (2026-12-22)

All phases 0–8 are complete: the four limits left after the first release are removed (D24–D29; blueprint step 11), and the Voice Lab adds local speech to text and voice measurements (D31–D36; blueprint step 12). Verified at the end:

| Check | Result |
|---|---|
| Backend tests (`python -m pytest`) | 140 passed |
| Schema in sync (`backend/scripts/export_schema.py --check`) | up to date |
| Frontend unit tests (`npm test`) | 26 passed |
| Long recordings | 60 min analysed in 6 min 1 s, peak 1.5 GB; separation 4 min 27 s, peak 334 MB |
| Browser flows (Edge) | save, reload and restore corrections; analysis and separation jobs with progress, resumed after a reload; stem mixer; Voice Lab: upload, voice analysis, Whisper transcription in English and French, word highlight and seek, TXT/SRT/VTT export |
| Types / lint (`npm run typecheck`, `npm run lint`) | clean |
| Production build (`npm run build`) | 10 routes, all static shells |
| Visual QA (Edge, 1440 / 820 / 390 px) | every page; no console errors except a three.js deprecation warning from inside @react-three/fiber |
| Keyboard & a11y pass | skip link first, visible focus, one h1 per page, every control named, no horizontal overflow, 404 page |

Follow-up work is tracked in [docs/roadmap.md](docs/roadmap.md).
