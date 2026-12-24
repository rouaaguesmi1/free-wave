# Free-Wave — Build Blueprint

> A step-by-step record of **every build step**: what was done, the commands run, the files created, and how
> each step was verified. Someone can rebuild Free-Wave from scratch by following this file top to bottom.
> Planning and decisions live in [plan.md](plan.md).

---

## Step 0.1 — Inspect the starting point

**State:** the repo contained only `README.md` (full product spec) and two commits.

**Toolchain check:**

```bash
node --version      # v24.4.0
npm --version       # 10.7.0
python --version    # Python 3.12.1
git --version       # 2.39.1
ffmpeg -version     # not installed → see plan.md §2
```

## Step 0.2 — Planning documents

Created:
- `plan.md`: scope, decisions (D1–D13), phase checklists, risks, open questions
- `blueprint.md`: this file

## Step 0.3 — Backend virtual environment

```bash
mkdir backend && cd backend
python -m venv .venv
./.venv/Scripts/python -m pip install --upgrade pip        # Windows (Linux/macOS: .venv/bin/...)
./.venv/Scripts/pip install fastapi "uvicorn[standard]" numpy scipy librosa soundfile \
    pydantic python-multipart mido pytest httpx
```

> **Network note (2026-12-22):** the first two installs failed with DNS errors for
> `files.pythonhosted.org` (an intermittent connection). Retrying with
> `--resume-retries 10 --retries 10 --timeout 60` succeeded. Installed versions: fastapi 0.168,
> **librosa 1.0.1** (major version: all calls are keyword-only, checked with `inspect.signature`),
> numpy 2.5, scipy 1.18, pydantic 2.14, soundfile 0.14, mido 1.3, pytest 9.2.
> Pinned minimums live in `backend/requirements.txt`. Optional ML engines are in `backend/requirements-ml.txt`.

## Step 0.4 — Frontend scaffold

```bash
npx create-next-app@latest frontend --ts --tailwind --eslint --app --no-src-dir \
    --import-alias "@/*" --use-npm --turbopack --skip-git --yes
```

Result: **Next.js 16.5.3**, React 19.3, Tailwind 4.3, with `cacheComponents` and
`partialPrefetching` enabled. The scaffold ships `frontend/AGENTS.md`, which warns that this Next.js
differs from older versions. Its bundled docs (`frontend/node_modules/next/dist/docs/`) were read
before writing the frontend. Key facts:
- With Cache Components, client hooks that read the URL (`useSearchParams`) must sit under `<Suspense>`.
- Browser-only components use `use(browser())` (React 19.3) inside `<Suspense>`, or `next/dynamic({ ssr:false })`
  for modules that touch `window` on import (Three.js, OSMD).
- Routes are kept mounted as hidden `<Activity>` on navigation. `<audio>` keeps playing while hidden, so audio
  components pause in a `useLayoutEffect` cleanup.

## Step 0.5 — Repository layout

```bash
mkdir -p backend/app/{api,core,schemas,services} \
  backend/app/engines/{signal,pitch,transcription,separation,instruments,emotion,visualization,wave,translation} \
  backend/tests backend/scripts shared/schemas examples/{audio,midi} docs scripts
```

Root `.gitignore` excludes `.venv/`, `node_modules/`, `.next/`, `backend/storage/` (runtime uploads) and env files.

## Step 0.6 — Backend core (`backend/app/core`)

| File | Purpose |
|------|---------|
| `config.py` | `Settings` from env vars: `FREEWAVE_STORAGE_DIR`, `FREEWAVE_MAX_UPLOAD_MB` (50; 1024 since step 11.6), `FREEWAVE_MAX_DURATION_S` (600; 7200 since step 11.6), `FREEWAVE_ANALYSIS_SR` (22050), `FREEWAVE_CORS_ORIGINS` |
| `errors.py` | Typed domain errors (`NotFoundError` 404, `UnsupportedMediaError` 415, `PayloadTooLargeError` 413, `EngineUnavailableError` 501 …) → JSON `{"error": {"code", "message"}}`. Unknown errors are logged with a stack trace and return a generic 500 |
| `storage.py` | Filesystem store `storage/<id>/{original.*, samples.npy, usr.json, cache/, stems/}`. IDs are validated against `^[a-f0-9]{32}$` (path-traversal proof). `usr.json` is written atomically (tmp + replace) |

## Step 0.7 — Universal Sound Representation (`backend/app/schemas/usr.py`)

USR v1.0.0 as Pydantic models (`extra="forbid"`). Units are in field names (`_s`, `_hz`, `_db`), every
estimate has a `confidence`, and large arrays are referenced through `ArtifactRef` URLs rather than embedded.
Sections: `metadata`, `audio_features`, `frequency` (f0 track, peaks, harmonics), `musical_features`
(tuning, tempo, key, notes, chords, beats), `timbre`, `instruments`, `separation`, `emotional_features`,
`visual_parameters`, `artifacts`, and `stages_completed`.

Schema export (decision D2):

```bash
cd backend
./.venv/Scripts/python scripts/export_schema.py          # → shared/schemas/usr.schema.json
./.venv/Scripts/python scripts/export_schema.py --check  # CI guard: fails if stale
```

## Step 1.1 — Signal engine (`engines/signal`)

- `decode.py`: `soundfile` first (WAV/FLAC/OGG/MP3), then librosa/audioread (needs FFmpeg). Downmix to mono, then
  resample to 22 050 Hz with soxr.
- `analysis.py`:
  - `waveform_envelope`: min/max/RMS per bucket (the shape survives downsampling).
  - `spectrum`: Welch average in **dBFS** (full-scale sine = 0 dB), peaks refined by parabolic interpolation,
    max-pooled into log-spaced bins for transport. Optional `[start_s, end_s]` window.
  - `stft_db` + `spectrogram_image`: STFT (n_fft 2048, hop 512), log or linear frequency axis, max-pooled,
    quantised to **uint8 + base64** (~4× smaller than JSON floats).
  - `frame_features`: RMS, centroid, bandwidth, contrast, flatness, ZCR, onset strength (≤ 1000 points each)
    + integrated RMS dBFS + dynamic range.

## Step 1.2 — Notes math (`engines/pitch/notes.py`)

`f = a4·2^((m−69)/12)`; name ↔ MIDI with sharps/flats/♯/♭/enharmonics (B#, Cb); cents deviation; `λ = v/f`.

## Step 1.3 — Audio service + pipeline + API

- `services/audio_service.py`: streams the upload to disk in 1 MB chunks, enforcing the size limit **while
  reading**, then validates extension and duration. On failure the half-written folder is deleted.
- `services/pipeline.py`: a registry of **stages with dependencies**
  (`signal → frequency → musical → timbre → emotion → visual`, plus on-demand `separation`). Each stage writes one
  USR section, and the USR is persisted after every stage. Expensive intermediates (raw pYIN f0, STFT) are cached
  in `cache/`.
- `api/audio.py`: `POST /upload`, `POST /analyze`, `GET /`, `GET|DELETE /{id}`, `GET /{id}/file|waveform|spectrum|spectrogram`.

## Step 2.1 — Pitch (`engines/pitch/pyin.py`)

pYIN (C2–C7, frame 2048, hop 512). The f0 track is downsampled to ≤ 4000 points with a NaN-aware median.
`harmonic_series` measures k·f0 within ±3 % in the averaged spectrum.

## Step 2.2 — Transcription (`engines/transcription`)

- `segment.py`: f0 → fractional MIDI → median filter → semitone rounding + mode filter → runs → notes.
  **Lesson learned (tests caught it):** onset detectors fire twice around one attack, and backtracked onsets land
  in the *previous* note's tail. The working rule: use un-backtracked onsets, merge onsets < 100 ms apart, split
  only ≥ 100 ms from a note's edges, and only where energy climbs > 2 dB *after* a dip (a real re-attack).
- `theory.py`: tempo/beats (librosa DP beat tracker; confidence from beat regularity), key (Krumhansl–Kessler,
  24 keys, needs ≥ 3 pitch classes), chords (8 templates × 12 roots on beat-synchronous chroma; "N" for flat or
  single-pitch chroma). Chroma is computed on the **HPSS harmonic part**. Recordings with ≥ 85 % percussive
  energy get no key or chords.
- `midi.py`: SMF type 1 (tempo track + notes), 480 PPQ; import applies the tempo map.
- `musicxml.py`: 16th-note quantisation, 4/4, rests, ties across barlines, dotted values, key signature from the
  estimated key (flats/sharps spelling), treble/bass clef from the median pitch.
- `api/music.py`: `detect-notes`, `transcribe` (midi|musicxml|wav), `render` (arbitrary notes), `import-midi`,
  `convert` (frequency ↔ note ↔ MIDI + wavelength + period), `GET /{id}/export/{fmt}`.

## Step 3.1 — Wave engine (`engines/wave/synth.py`) + `api/wave.py`

Band-limited Fourier series for square/saw/triangle (matches Web Audio, no aliasing), custom harmonics
`(amplitude, phase)`, mixing, beat frequency `|f1−f2|`, ADSR, instrument presets
(sine/organ/piano/strings/flute + Karplus–Strong pluck), WAV encoding. `POST /api/wave/generate` returns WAV,
or JSON (samples + beat frequencies + physics: period, λ, ω, note). It rejects frequencies above Nyquist.

## Step 4.1 — Timbre & instruments (`engines/instruments/timbre.py`)

Descriptors are measured **per note**, then summarised by the median. A first version measured over the whole
file and produced fake vibrato (melody pitch steps) and fake inharmonicity (other notes' partials).
- Envelope: attack = 10 %→90 % of peak. Release is measured only when nothing follows for 1.5 s, otherwise `null`.
- Vibrato: detrended cents inside single notes, a peak at 3.5–9 Hz, depth ≥ 8 cents, present in ≥ 1/3 of notes.
- Harmonic fingerprint + inharmonicity: per-note zero-padded FFT, parabolic peak interpolation, floored at −80 dB.
- Families: 8 transparent weighted rules with **gates** (pitched families need voiced material, and "voice"
  needs vibrato). Confidence ≤ 0.75, and every estimate lists its evidence.

## Step 4.2 — Separation (`engines/separation/separate.py`)

Default: HPSS soft masks → `harmonic`, `percussive`, and band-masked `bass` (< 250 Hz) / `melodic`
(250 Hz–6 kHz) stems. Processed in 20 s chunks with 1 s context padding (bounded memory). Optional **Demucs**
adapter (`pip install -r requirements-ml.txt`) for vocals/drums/bass/other. `api/instruments.py` serves
`separate`, `analyze`, `engines` and `/{id}/stems/{name}`.

## Step 5.1 — Emotion & visual mapping

- `engines/emotion/mood.py`: arousal (loudness, tempo, onset density, brightness) and valence (mode × key
  confidence, brightness, tempo, − tension) → 9 labels on Russell's circumplex. 8 named dimensions, a mood
  timeline in 3 s windows, evidence, confidence capped at 0.7, and a mandatory disclaimer.
- `engines/visualization/mapping.py`: hue from the key on the circle of fifths (minor +180°), saturation ←
  energy, lightness ← brightness, 5-colour palette, geometry (lattice/spiral/sphere/torus), particle count, pulse.

## Step 6.1 — Translation (`engines/translation/text.py`) + `api/translate.py` + `api/projects.py`

- Schemes `letters`, `syllables` (sentences cadence on the tonic) and `ascii`. 7 scales, tonic, tempo, octaves.
  Each returns notes **plus a mapping table** (token → note → beats). Custom symbol alphabets via `/symbols`.
- `/translate/to-audio` and `/translate/wave-to-audio` render notes or a Wave Lab patch into a real recording
  in the store and analyse it. **Text → notes → audio → notes is lossless** (tested).
- `/projects/{id}/export`: zip with usr.json, original audio, MIDI, MusicXML, stems and a README.

## Step 7.1 — Backend tests

```bash
cd backend && ./.venv/Scripts/python -m pytest
# 101 passed
```

`tests/conftest.py` points storage at a temp dir and synthesises signals with known ground truth.
Coverage: README note table, cents, enharmonics; spectrum peaks at 110/261.63/1000/3520 Hz within 0.2 %; 0 dBFS
calibration; spectrogram row of a 500 Hz tone; pYIN A4; harmonic levels −20·log10(k); C-major scale transcription
(exact notes and timing); repeated-note splitting; key C major; C→Am chords; 120 BPM click track; MIDI round-trip;
MusicXML full bars, ties and key signatures; band-limited synthesis; destructive interference; translation
determinism; the full API flow (upload → analyze → exports → separation → zip); error codes; path-traversal attempts.

## Step 7.2 — Example audio with known ground truth

```bash
backend/.venv/Scripts/python scripts/generate_examples.py
```

Writes `examples/audio/{a440, c-major-scale, chord-progression, beat-interference, drum-groove, mixed-demo}.wav`
and `examples/midi/*.mid`. Benchmark on this machine: full analysis of a 9 s mix in ~2.6 s, separation ~0.7 s.

| Example | Key | Chords | Notes | Top instrument estimate |
|---------|-----|--------|-------|-------------------------|
| chord-progression | C major | C · Gsus4* · C · Am · F · G | melody exact (16/16) | Wind (flute melody) ✓ |
| drum-groove | none (unpitched) | none | none | Percussion 0.75 ✓ |
| c-major-scale | C major (1.0) | N (single notes) | C4…C5 exact | Synthesizer (additive preset, exactly harmonic) ✓ |
| a440 | none | N | A4 | n/a |

\* passing melody notes over the C chord; chord labels are estimates.

> Superseded: after the stricter chord rules of Step 9.1 these chords regressed to `N`; Step 9.1 fixed that and the table there is current (C · Am · F · G, exact).

---

## Step 8.1 — Frontend dependencies and tooling

```bash
cd frontend
npm install three @react-three/fiber opensheetmusicdisplay lucide-react \
            @fontsource/instrument-serif @fontsource-variable/instrument-sans
npm install -D vitest @types/three json-schema-to-typescript playwright-core @types/node@^24
```

- **ERESOLVE**: vitest 5 needs `@types/node` ≥ 22; pinning `@types/node@^24` resolved it.
- `npm run types` generates `lib/usr.d.ts` from the shared schema. TS initially flagged optional USR fields as
  possibly missing; fixed at the source with `json_schema_serialization_defaults_required=True` (every field is
  present when serialised) and re-exported.
- Scripts: `test` (vitest), `typecheck`, `types`, plus Next's `dev`/`build`/`lint`.

## Step 8.2 — Design system first (`docs/design-system.md`)

Written before any page, in response to the design-refactor brief. Palette ink `#121729`, screen `#0e1322`,
panel, grid lines, porcelain text `#e9e4d6`, phosphor accent `#f4b860`, glass `#6fd3e0` for "now", signal
green/red; inferno ramp for spectrograms. Instrument Serif italic for display, Instrument Sans for everything
else, tabular figures instead of monospace, sentence case. 4 px spacing, 240 px rack, title → display →
controls → readings. Radius 14/8/999, **no shadows, glow, blur or gradients**. Motion only for data. The one bold
element: the live trace (dashboard hero). Tokens live in `app/globals.css` (`@theme`).

## Step 8.3 — Local ports and CORS

Ports 8000 and 3000 are taken on this machine by an unrelated program, so the backend runs on **8010** and the
frontend on **3010** (`frontend/.env.local`: `NEXT_PUBLIC_API_URL=http://localhost:8010`). The backend accepts
any `localhost`/`127.0.0.1` origin via `allow_origin_regex`. Defaults in the docs stay 8000/3000.

## Step 8.4 — Shell, hooks and shared components

- `app/layout.tsx`: skip link, `<Rack/>` (sidebar ≥ lg, scrolling top strip below), main column max 1180 px.
- Hooks: `useSelectedAudio` (URL `?id=` wins, else the last opened, through `useSyncExternalStore` over
  `localStorage`), `useUsr` (fetched USR tagged with its id), `useAudioPlayer` (one `<audio>`, rAF clock, pauses in
  a `useLayoutEffect` cleanup because Next 16 keeps hidden routes mounted).
- `components/interface`: Button, Readout (value + unit + confidence bar), Toggle, Slider, Section, Notice,
  `LabFrame` (recording picker, "analyse first" state, errors).
- `components/visualizations/canvas.ts`: DPR-aware `useCanvas`, graticule, playhead, log axis, collision-free
  frequency tick labels.

## Step 8.5 — The labs

| Page | What it does |
|---|---|
| Dashboard `/` | Pointer-driven oscilloscope hero (x = pitch, y = harmonic richness, click to hear, arrows + Enter from the keyboard, static under reduced motion); lab index; recent recordings with engine-offline guidance |
| Sound Lab | Upload, drop or record; waveform with seek; spectrogram (log/linear); spectrum of the whole file or ±250 ms around the playhead; measurements; features over time; bundle export; delete |
| Music Studio | Key/tempo/notes/tuning readouts with confidence; piano roll with chord lane and beats; **note editor** (Step 9.4); score on porcelain paper (OSMD); chord timeline; note ↔ Hz ↔ MIDI converter; MIDI/MusicXML/WAV export |
| Wave Lab | Presets (single tone, beating, cancellation, fifth, square from harmonics); per-oscillator frequency/amplitude/phase/shape and custom harmonics; scope of components and sum; live spectrum; beat readout; WAV download; send to Sound Lab |
| Instrument Lab | Family estimates with evidence; harmonic fingerprint; envelope; timbre readouts; spectral (or Demucs) separation; **stem mixer with per-stem waveform lanes** (Step 9.5) |
| Emotion Lab | Valence/arousal map with uncertainty ring and timeline; mood label; evidence; disclaimer; eight dimensions |
| Visual Universe | three.js particles shaped by the USR, moved by the recording or the microphone; honours reduced motion with an opt-in |
| Translation Studio | Text or symbols → melody with an interlinear lead sheet, piano roll, playback, exports, and a round trip through the analyser |

## Step 8.6 — Static checks

`npm run lint` initially reported 12 React Compiler errors (setState inside effects, refs read during render,
`Math.random` in render, mutating memoised arrays). Each was fixed structurally rather than suppressed:
state tagged with the id/key it belongs to, "adjust state while rendering" when a prop changes,
`useSyncExternalStore` for `localStorage` and `prefers-reduced-motion`, ref updates moved into layout effects,
a deterministic golden-ratio phase for particles, and the GPU buffer animated through its attribute.

## Step 9.1 — Chords were lost under a louder melody (found in visual QA)

The Music Studio showed one chord (`G7`) for the whole C–Am–F–G example. Per-beat chroma showed why: the melody,
twice as loud as the pads, made every beat look like one pitch class plus overtones, and the "lone note" gate
rejected it.

Fix (`theory.remove_melody`, used by the musical stage):
1. Notch the tracked melody's f0 and harmonics (±40 cents, ≥ ±2 bins) out of the STFT of the harmonic component.
2. Only where the f0 really sounds: energy at f0 within 20 dB of the frame's peak. Otherwise pYIN's *virtual
   fundamental* of a triad (C3+E3+G3 → C2 = 65.4 Hz) would notch out the chord itself; this happened in testing.
3. Carry f0 60 ms into unvoiced attack/release frames.
4. Chords score `accompaniment chroma + 0.35 × full chroma`; a beat whose accompaniment is > 18 dB below the
   signal is a single line → `N`. A final sliver segment < 0.25 s joins its neighbour.

| Example | Chords now |
|---|---|
| chord-progression | C (0 s) · Am (2 s) · F (4 s) · G (6 s), exact |
| mixed-demo | C · Am · F · G (+ G maj7 on the last beat) |
| triads only / triads + equal-loudness melody | C · Am · F · G |
| a440, c-major-scale (solo lines) | N |
| drum-groove | none (percussion gate in the pipeline) |

New tests: `test_chords_under_a_louder_melody`, `test_solo_line_leaves_no_chord`.

## Step 9.2 — Tempo read 123.05 instead of 120

At hop 512 and 22 050 Hz a 0.5 s beat is 21.5 frames; librosa's tempo is quantised to whole lags (21 → 123.05 BPM).
Beat times follow real onsets, so the BPM is now refined by a line fit through them (accepted within 6 % of the
raw value). Examples: 120.36, 119.87, 100.21 BPM. The click-track test is tightened to ±1 BPM.

## Step 9.3 — Score rhythm drifted after bar 1

Onsets trail the grid by 35–55 ms (a third of a 16th at 120 BPM), so some rounded late and 50 ms articulation gaps
became 16th rests. `musicxml.quantise` now removes the onsets' systematic grid phase (circular mean, applied
only when onsets agree) and holds gaps ≤ one 16th, including before the final barline. The example now notates as
four bars of plain quarter notes. New test: `test_musicxml_absorbs_onset_lag_and_articulation_gaps`.

## Step 9.4 — Note editing (plan Phase 6)

Music Studio's piano roll is an editor: click a note to select it (outlined in porcelain), ↑/↓ transposes
(Shift = octave), Delete removes, Esc deselects; a live line under the roll says what is selected. Corrections
are a working copy tagged with the recording; the readout counts them, "Reset to transcription" discards them,
and playback, the score (re-rendered via `/api/music/render`, debounced) and the MIDI/MusicXML/WAV exports all use
them. Driven in Edge: C5 → D5, delete E5 → 15 notes, score re-rendered with a rest, WAV downloaded, reset → 16.

## Step 9.5 — Stem waveform lanes (plan Phase 4)

Each stem row draws its waveform at the level it is mixed at (muted or un-soloed stems go flat), with a shared
playhead; clicking a lane seeks all stems together. Stems are decoded with an `OfflineAudioContext`, so opening
the page no longer starts an `AudioContext` before a user gesture (this removed a browser warning).

## Step 9.6 — Visual QA and fixes

Script: `playwright-core` + installed Edge, every page at 1440, 820 and 390 px, console errors captured.
Fixed from the screenshots: scope label drawn over the trace (now a caption), colliding frequency tick labels
(spacing-aware ticks), truncated stem descriptions, section asides squeezing titles on mobile (stack below
`sm`), converter input cut off on mobile, date and number formats following the browser locale in an English UI
(pinned to en-GB), a duplicated explanatory note in the rack, evidence citing "0 % tense chords".
Removed create-next-app leftovers (five SVGs, Next favicon) and added `app/icon.svg` (the trace glyph) and a
404 page. The keyboard/a11y script passes: skip link first with visible focus, hero playable from the keyboard,
one `h1` per page, every control named, no horizontal overflow, rack navigation, 404.

Remaining console output: a `THREE.Clock` deprecation warning raised inside @react-three/fiber (not our code).

## Step 9.7 — Docs

`docs/architecture.md`, `docs/signal-processing.md` (every method and its limits, checked against the code),
`docs/universal-sound-representation.md`, `docs/roadmap.md`, `frontend/README.md`. README "Getting Started"
corrected to the real commands (`requirements.txt`, optional `requirements-ml.txt`, `.env.local`, tests,
example generator; FFmpeg optional; removed the unused `@react-three/drei`).

## Step 9.8 — Final design QC (brief, phase 5)

| Question | Answer, with evidence |
|---|---|
| Designed rather than generated? | One identity throughout: instrument-panel ink with porcelain type and a single phosphor trace colour; serif italic titles like a lab notebook. No card grids, gradients, glows or shadows; lists are ruled, not boxed. |
| Clear purpose per page? | Every page opens with its name and one sentence of purpose, then its primary display, then controls. |
| Hierarchy? | Title → display (scope, roll, map) → controls → readings, on every lab; readouts pair a large value with a small unit and confidence. |
| Typography? | Two families with distinct jobs, scale 12/14/16/21/36/60/72, tabular figures for every number, measures capped in `ch`. |
| Spacing? | 4 px base; 48–96 px between sections; consistent control heights. |
| Effects add value? | Motion only for data (traces, playheads, particles responding to bands); 120 ms colour transitions on hover/state; reduced motion stills the hero and the universe. |
| Each section its own composition? | Dashboard 5/7 split with ruled index; Sound Lab stacked scopes; Music Studio readout row, roll, paper score; Wave Lab controls vs. readings; Emotion map + mood column; full-width universe; interlinear lead sheet. |
| Identity across sizes? | Rack becomes a top strip; grids stack; scopes keep their aspect; verified at 1440/820/390. |

Known, accepted: the mobile rack strip scrolls sideways with no scroll hint beyond the cut-off item; Next's dev
indicator appears in development screenshots only.

## Step 9.9 — Final verification

| Check | Result |
|---|---|
| `python -m pytest` | **104 passed** |
| `scripts/export_schema.py --check` | schema up to date |
| `npm test` | 14 passed |
| `npm run typecheck`, `npm run lint` | clean |
| `npm run build` | compiled; 9 routes + icon |

## Step 10.1 — README rebuilt to the original 16-section standard, with media

The README keeps its own structure (sections 01–16, in order, in its own words) and now renders as GitHub
markdown: real headings and a contents list, header rows on every table, Mermaid in fenced blocks, maths in
`math` blocks, a GitHub alert for the emotion disclaimer. Content that described the plan now describes the build:
module ↔ route table, real USR excerpt, stack table with what is actually in use, real repository tree, the full
API, setup commands, status columns, test and benchmark tables. "AI-powered" was dropped from section 01: the
default engine is DSP, not machine learning.

Media in `docs/media/` (3.5 MB), recorded from the running app with `playwright-core` + Edge:
- GIFs: `hero` (pointer sweeping the dashboard trace), `wave` (presets, then a phase sweep from cancellation to
  reinforcement), `roll` (playback over the piano roll), `edit` (transpose and delete notes), `universe`.
  Frames assembled with Pillow on one shared palette per GIF; the two heaviest cut to about 1 MB each.
- Screenshots: every lab at 1440 px (quantised PNG, 80–220 KB) and three phone screens side by side.
- Diagrams (Mermaid, rendered by GitHub): the original five, plus the real architecture, the stage pipeline,
  an upload-to-lab sequence, the translation loop and the melody-removal chord method. All ten were parsed and
  rendered with Mermaid 11 in Edge before publishing; all 24 file links and all anchors resolve.

## Step 10.2 — License

`LICENSE`: PolyForm Noncommercial License 1.0.0, the official text unchanged (downloaded from the PolyForm
repository and diffed), with `Required Notice: Copyright (c) 2026 Rouaa Guesmi`. Noncommercial use is allowed;
any commercial use is not. Declared in `frontend/package.json` and `backend/pyproject.toml`
(`PolyForm-Noncommercial-1.0.0`), with a License section in the README.


## Step 11.1 — Removing the remaining limits: what was on the list

Four limits were left after step 10: notes were monophonic, note corrections lived only in the browser session,
uploads were capped at 10 minutes, and the phone navigation strip gave no hint that it scrolls. Each one was
removed (steps 11.2–11.8), or the reason it stays is written down (step 11.9).

The phone navigation now shows fade-and-arrow buttons at whichever end of the strip has more labs, and they
scroll it by one screen width.

## Step 11.2 — Saved note corrections (USR 1.1.0)

- `schemas/usr.py`: `USR_VERSION = "1.1.0"`, `MusicalFeatures.edited_notes: list[NoteEvent] | None`, and
  `effective_notes()` (corrections if saved, else the transcription). `storage.save_usr` stamps the current version.
- `api/music.py`: `PUT /api/music/{id}/notes` validates and stores the corrections (sorted);
  `DELETE /api/music/{id}/notes` clears them. MIDI, MusicXML and the project bundle all read `effective_notes()`.
  A re-analysis of the musical stage resets `edited_notes` to `null`, because the old corrections no longer match.
- Music Studio: unsaved edits are a draft ("N unsaved corrections" with Save and Discard). Saved corrections are
  labelled, with **Restore transcription** (after a confirm). Leaving the page with unsaved edits gives a warning.
- Verified: `tests/test_api.py::test_saved_corrections_survive_and_reset` and `test_saving_corrections_validates_notes`,
  plus a browser script (edit, save, reload: 15 notes and the export contains the new D5; Restore: 16 again).

## Step 11.3 — Polyphonic transcription (`engines/transcription/polyphony.py`)

The melody stays pYIN (one line, `voice="melody"`). Everything under it is new:

1. Take the melody-removed signal from the chord step (step 9.1).
2. Compute a CQT at three bins per semitone from E1 (MIDI 28) to C7 (96). Start it a third of a semitone low so
   the middle bin of each triple sits on the semitone, then max-pool to one value per semitone. (Starting on the
   semitone put the +67-cent bin into the semitone below and produced neighbour ghosts: precision went from 0.46
   to 0.93 after the fix.)
3. NMF with fixed harmonic templates (10 harmonics, amplitude 1/h) and KL multiplicative updates (60 iterations),
   which gives one activation row per semitone. The work runs in blocks (step 11.5).
4. Gate out frames where the accompaniment is under 12.5 % of the full signal's RMS. Median-filter the activations.
   A note needs at least 25 % of a reference level (the 95th percentile of frame peaks) and a local maximum along
   the pitch axis, with on/off hysteresis (0.22 / 0.12). Re-attacks split at detected onsets.
5. Clean up in order: snap starts to the nearest onset (within 0.2 s); drop overtones (12, 19, 24 semitones over a
   stronger note); drop notes that copy the melody's pitch class within an octave, including its release tail;
   drop short blips at melody transitions.

`timeline.py` (`between`, `nearest`, `NoteIndex`) uses bisection for these "which notes overlap" queries. The
first version used nested loops, and a 60-minute recording stalled in the musical stage.

Melody attacks: in mixes, pYIN locks on 80–240 ms after the onset, so `segment._to_attacks` moves a note start
back to the onset just before it (within 0.2 s, never before the previous note's end). On mixed-demo, 15 of the
16 melody notes now land on the grid.

Measured against the generator's ground truth (accompaniment notes only):

| Example | Precision | Recall |
|---|---|---|
| chord-progression (strings + flute) | 0.93 | 0.98 |
| mixed-demo (+ bass and drums) | 0.88 | 0.86 |
| c-major-scale, a440 (solo) | no accompaniment notes, as expected | — |

Tests: `test_accompaniment_notes_under_a_louder_melody`, `test_solo_line_has_no_accompaniment_notes`. A test
made from pure-tone triads was dropped. pYIN followed the louder pads instead of the melody, which is a limit
of the melody tracker, not of this step, and is documented in signal-processing.md.

## Step 11.4 — Grand-staff scores (`engines/transcription/musicxml.py`)

When accompaniment notes exist, the score has two staves: the melody in treble clef, and the accompaniment in
bass clef as chord slices (`<chord/>`, ties across slice edges, `<backup>` between the staves). A slice edge
within one division of a chord change or a barline snaps to it, which removed most of the clutter on the lower
staff. A note end that rings up to an 8th past a later chord change or barline ends on it, so a chord's release tail
does not write a 16th of two chords at once (found in the re-captured README screenshot). Test:
`test_musicxml_ends_ringing_chords_on_the_next_chord_change`. `split_voices` keeps the highest note at any time on the top staff (skyline rule). Melody-only
recordings get exactly the same single-staff output as before. Tests: two staves with G/F clefs, ties across a
chord change, and `split_voices`.

## Step 11.5 — Long recordings: block processing and streaming

- `engines/signal/blocks.py`: `plan()` cuts a signal into 60 s blocks with 4 s of padding on each side.
  `map_frames` runs a frame-wise function per block and keeps only the frames that belong to it. `map_samples`
  does the same for sample-wise functions such as HPSS. `welch` averages per-block spectra, weighted by segment count.
- These now run in blocks: framewise features, the display STFT (max-pooled to 4096 columns), the average spectrum,
  pYIN, harmonic series, HPSS, RMS, chroma, the onset envelope (computed once and shared by tempo, melody,
  accompaniment and timbre), melody removal, the NMF, and the percussive ratio.
- `signal/decode.py`: files longer than about one block are decoded and resampled in 60 s pieces with 0.5 s
  overlap, seeking with SoundFile (with a whole-file fallback for formats it cannot seek).
- `separation/separate.py`: `spectral_separation_to_files` writes each stem block by block (PCM_16) instead of
  holding four stems in memory.
- `tests/test_blocks.py` checks that blocked results equal whole-signal ones: identical block plans, features
  (spectral contrast and onset strength within 1 % on average, because librosa's 80 dB floor is relative to the
  block's maximum), chroma, melody removal, pitch within 5 cents, the pooled spectrogram, streamed decoding,
  transcription, and Welch against scipy within 0.5 dB.

## Step 11.6 — Background jobs and progress

- `services/jobs.py`: one worker thread. `start()` is idempotent per (recording, kind). Each `Job` has a state,
  the current stage, done/total counts, an error and an estimate.
- `api/jobs.py`: `POST /api/jobs` (202, validates stages up front), `GET /api/jobs/{audio_id}/{kind}`, and
  `GET /api/jobs/{audio_id}` (all jobs of a recording, empty when none, so a page can resume one without 404s).
  The estimates are 0.10 s of analysis and 0.08 s of separation per second of audio (measured below).
- `pipeline.lock(audio_id)`: a per-recording re-entrant lock, held by analysis, `ensure` and separation.
  Deleting a recording is refused while a job runs.
- Frontend: `useUsr` starts jobs, polls them every 0.8 s, and picks up running jobs again after a reload.
  `JobProgress` shows a progress bar with "About N min left". The Intake panel shows the server's real limits
  from `/api/health`.
- Tests: `tests/test_jobs.py` (analysis 6/6 stages and idempotent, separation, 404 and 400/422 errors).

Measured on this laptop (8 logical CPUs, 24 GB) with mixed-demo tiled to length; one process per run:

| Recording | Analysis | Analysis peak memory | Spectral separation | Separation peak memory |
|---|---|---|---|---|
| 10 min, first release (one piece, in the request) | 92 s | 1.7 GB | — | — |
| 10 min, now | 58 s | 525 MB | 45 s | 344 MB |
| 60 min, now | 6 min 1 s | 1.5 GB | 4 min 27 s | 334 MB |

For the hour-long file, the MusicXML export (12,767 notes, 5.2 MB) takes 0.3 s and the spectrogram view 6.5 s.

How the hour got there: the first 60-minute run took 486 s with a 3.0 GB peak. Sampling memory stage by stage
found three causes:
1. the integrated loudness made two float64 copies of the whole signal (1.6 GB in the signal stage);
2. librosa's global tempo built the whole tempogram and its FFT (about 2 GB);
3. HPSS ran twice, once for the harmonic part and once for the percussive ratio.

The fixes: `blocks.mean_square` and a chunked envelope for the first; `theory.mean_tempogram` for the second,
averaged per block with padding wider than half its 8.9 s window and checked against librosa; and
`timbre.harmonic_and_percussive_ratio`, one pass checked against both old results, for the third. With them, the
hour takes 361 s with a 1.5 GB peak and gives the same 12,767 notes.

The same run filled this laptop's system disk, which then had 0 bytes free. The stems failed with libsndfile's
"System error", and the swapping made the musical stage six times slower. Since then:
- `storage.require_space` checks free space before ingest and separation, and refuses with a 507 and a plain
  message;
- an upload that hits a full disk says so;
- a job reports only typed error messages and keeps internal exception text in the log.

Test: `test_full_disk_is_refused_with_a_plain_message`.

Caps chosen from these numbers: 2 hours and 1 GB per upload (`FREEWAVE_MAX_DURATION_S`, `FREEWAVE_MAX_UPLOAD_MB`).

## Step 11.7 — Reading long transcriptions

- Score: OSMD parses the MusicXML once, then renders 16 bars at a time (`drawFromMeasureNumber` /
  `drawUpToMeasureNumber`), with Previous / Next and "Bars at the playhead".
- Piano roll: a 30 s window that follows the playhead (recordings under 45 s are shown whole), drawing only the
  notes, beats and chords in view, with Earlier / Later buttons. Accompaniment notes are drawn in the muted
  colour and labelled "(accompaniment)" in the text alternative.

## Step 11.8 — Docs

README (USR 1.1.0 sample, polyphony and saved corrections, jobs API, status, tests, benchmark), architecture.md
(blocks, background jobs, config), signal-processing.md (long recordings, accompaniment notes, grand staff),
universal-sound-representation.md (v1.1.0, `voice`, `edited_notes`), roadmap.md ("Limits removed", "Known and
accepted"), plan.md D24–D30.

## Step 11.9 — What stays, and why

- **The `THREE.Clock` deprecation notice** on the Visual Universe comes from @react-three/fiber 9.8.2, the latest
  stable release. It was confirmed by unpacking 10.0.0-beta.1, which no longer creates the clock. It changes
  nothing on screen, so the project stays on the stable release (D30).
- **Analysis time grows with length.** Memory no longer does, but every second of audio still has to be
  analysed, so long files run as background jobs.
- **Transcription without a model** has limits that only training removes: very dense mixes, and pYIN following
  an accompaniment that is louder than the melody.
- **The upload caps** are a guard for disk space and can be changed in the environment.

## Step 11.10 — Final verification

| Check | Result |
|---|---|
| `python -m pytest` | **127 passed** |
| `scripts/export_schema.py --check` | schema up to date |
| `npm test` | 17 passed (adds the piano-roll window) |
| `npm run typecheck`, `npm run lint` | clean |
| `npm run build` | compiled; 9 routes + icon |
| Browser, Edge (`qa.mjs`) | every page: one h1, active nav, labelled canvases, no overflow, keyboard path; the only 404 is the 404 page's own check |
| Browser, corrections | edit 24 → 23 notes, save, reload ("with your saved corrections"), export contains the raised D5, Restore gives 24 again; no console errors |
| Browser, jobs | 2-minute upload ("up to 1 GB and 2 hours"); progress bar, the job resumed after a reload mid-analysis, separation progress, 4 stems; no console errors |
| Browser, mixer | mute and seek on the stem lanes; no console errors |
| 60-minute recording | analysis 6 min 1 s, peak 1.5 GB; separation 4 min 27 s, peak 334 MB; MusicXML export 0.3 s |

Pages now find a running job with `GET /api/jobs/{audio_id}` (a list, empty when there is none). The first
version asked for each job kind and got a 404 when there was none, which put errors in the browser console.
README media re-captured: `roll.gif`, `edit.gif` (now ends on **Save corrections**) and `music-studio.png` (the
grand staff).

## Step 12.1 — Request: decode a normal voice from the microphone

The microphone recorder already existed (Sound Lab intake), but a voice was analysed as music: no words, no
speech measurements. Asked for both: local Whisper and a voice-analysis panel. Plan and decisions D31–D36 in
plan.md (Phase 8). The one rule that shapes everything: measure the sound, never infer sex, gender, age,
identity or health from it (D35).

## Step 12.2 — Installing Whisper locally

- `faster-whisper` 1.2.1 (CTranslate2 4.9.4, int8 on the CPU) instead of OpenAI's `whisper` package: same
  models, no PyTorch, about 400 MB installed with onnxruntime, PyAV, tokenizers and huggingface_hub. Kept
  optional in `backend/requirements-speech.txt`.
- The C: drive had about 4 GB free, so only the `base` model (139 MB) was downloaded for testing; it took
  5.5 minutes. `tiny` (75 MB) and `small` (484 MB) download the first time someone picks them, after a
  free-space check (`storage.require_space`).
- **Bug found:** faster-whisper's own decoder fails with PyAV 19 (`open() got an unexpected keyword argument
  'metadata_errors'`). Free-Wave already decodes every format, so Whisper now gets 16 kHz float32 samples and
  PyAV is never used (D33).
- Test voices made with Windows' built-in speech synthesiser (English and French), for checking only; they are
  not shipped. The first English clip came out with a French voice and Whisper rightly detected French, so the
  clips were regenerated with explicit voices.
- Speed with base: 1.5 s for 12.6 s of English, word-perfect; French intelligible with a few misheard words.

## Step 12.3 — Speech engine (`engines/speech/whisper.py`)

`available()`, `engines()` (installed? which models downloaded?), a locked model loader that keeps one model
per process, `transcribe(samples, sr, model, language, progress)` with voice-activity filtering, beam 5 and word
timestamps, and `to_text` / `to_srt` / `to_vtt`. Every failure to load becomes a plain `EngineUnavailableError`
with the install command.

## Step 12.4 — Voice engine (`engines/voice/analysis.py`)

Intensity envelope (10 ms), phrases and pauses, phrase-final contour, pitch statistics, syllable nuclei and
speaking rate, LPC formants and up to 600 vowel points. Methods in docs/signal-processing.md. Two bugs found on
the test clips:

- **A question read as falling.** A fixed 0.5 s end window reached back into the high stressed syllable before
  the final rise. Now the fit uses the last voiced stretch only (0.15 to 0.5 s): the English question measures
  +14.9 st/s (rising), the French one +7.6 st/s.
- **Silence counted as a phrase.** The silence threshold was purely relative, so a near-silent file had
  "speech". An absolute floor of -70 dBFS fixed it.

English clip: median 176 Hz, 42 syllables (42 counted by hand), 3 pauses, F1 346 / F2 1857 Hz. French clip:
27 syllables against about 29.

## Step 12.5 — USR 1.2.0, pipeline, jobs and API

- USR gains `voice` and `speech` (additive; 1.1.0 documents still validate). Schema exported, TypeScript types
  regenerated.
- Stages `voice` (after `frequency`) and `speech` are on demand, like `separation`: "Analyse everything"
  never runs them, so music recordings don't pay for them.
- `POST /api/jobs` takes `kind: "speech"` with `model` (tiny, base, small) and `language` (two- or three-letter
  code, checked against Whisper's list; unknown → 400). Progress reports the model load, then seconds of audio
  transcribed.
- `GET /api/speech/engines`, `GET /api/speech/{id}/export/{txt|srt|vtt}`; the project bundle includes the
  transcript.
- **Pre-existing bug fixed:** download names built from a non-ASCII recording name (for example "Bonjour à
  tous") could break the `Content-Disposition` header. `storage.download_name` makes a safe ASCII name, used
  by every export.
- 13 new tests (`tests/test_voice.py`): formants of synthetic /ɑ/ and /i/, steady, rising and falling phrases,
  a pause, syllable trains at 4/s, silence, no speaker labels in the output, and the whole speech API with a
  fake Whisper model (no download in tests).

## Step 12.6 — Voice Lab page (`/voice-lab`)

Display first: an intonation trace (pitch in semitones around the speaker's median, phrase bands, pause marks,
rise and fall arrows, the words in a lane underneath, playhead; click or arrow keys to seek). Then transport,
then two columns: **What was said** (model and language, Transcribe, progress, a transcript that follows the
playhead and seeks on click, TXT/SRT/VTT export) and **Voice** (speaking pitch, range, variation, speaking rate,
pauses, phrases, formants, with confidence as bar length). Then the vowel chart (F2 against F1, reference
vowels from Hillenbrand et al., 1995) and how each value is measured. The empty state now offers the recorder
and upload directly (`LabFrame intake`).

Found in the browser and fixed:

- Whisper splits "l'heure" and "est-ce" into pieces; adding a space after every word printed "l 'heure".
  Pieces starting with an apostrophe, hyphen or punctuation now join the previous word.
- Clicking a word sometimes highlighted the word before it: seeking lands a hair before the requested time.
  The lookup allows 20 ms.
- 47 px of horizontal scroll at 390 px: the page grid's implicit column grew to the model menu's longest
  option. `grid-cols-1` (and `max-w-full` on every Select) fixed it.
- The "median" label sat on the pitch trace; "near F3" (a note) read like the formant F3. Both reworded or moved.
- The dashboard said "seven ways in", and a voice-only recording was listed as "Not analysed yet". It now says
  what was done ("Transcribed", "Voice measured", "Partly analysed") and reopens in the Voice Lab.

## Step 12.7 — Verification

| Check | Result |
|---|---|
| `python -m pytest` | **140 passed** |
| `scripts/export_schema.py --check` | schema up to date |
| `npm test` | 26 passed (adds word lookup, word joining, phrase summaries) |
| `npm run typecheck`, `npm run lint` | clean |
| `npm run build` | compiled; 10 routes |
| Browser, Edge (`qa.mjs`) | every page including `/voice-lab`: one h1, active nav, labelled canvases, no overflow |
| Browser, Voice Lab English | voice analysed in 2.9 s; base transcription word-perfect; click "the" → highlighted; exports 200 with ASCII names; no console errors |
| Browser, Voice Lab French (language set) | transcribed in 1.7 s; "l'heur", "Est-ce", "d'une" joined; click "que" → "que"; no overflow at 390 px; no console errors |

Test recordings deleted afterwards. README media: `voice-lab.png` added, `dashboard.png` re-captured (eight labs).

## Step 13.1 — Request: continue the roadmap

The user committed everything (6bd2112) and asked to continue the roadmap. Order chosen: time signatures and
triplets first, then live microphone analysis, then learned instrument recognition last, because its training
data (NSynth, several hundred MB) does not fit comfortably on a drive with about 3 GB free. Decisions D37–D40 and
Phases 9–11 in plan.md.

## Step 13.2 — Meter engine (`engines/transcription/meter.py`)

Per beat: chord change (weight 1.0), a bass-register note start (0.7), the jump in energy under 150 Hz across the
beat (0.7) and the onset accent (0.5). Bars of 3 and 4 beats are scored at every phase, each feature normalised by
its spread; confidence is the grouping score times `0.5 + 0.5 × placement` (the margin of the best phase). Simple
or compound comes from how each beat divides, judged per onset source with the shift-invariant test
`R_k = |mean(exp(2πi·k·fraction))|`. Every reading carries its evidence in words.

Bugs found on the examples, and the fixes:

- **6/8 read at 40 BPM, triplets at 50.** librosa's tracker locked on to the bass. `theory._faster_beat` re-tracks
  at ×2 or ×3 when the tempo is under 66 BPM and the onsets are at least twice as dense as the beats; melody note
  starts count, since soft attacks barely show in the onset envelope. The musical stage now segments the melody
  before estimating tempo.
- **Drum groove read in 3/4 with the downbeat on beat 2.** The window before each kick was near silence, so the
  dB jump was enormous and noisy. The energy is now floored at 1 % of the mean and the jump clipped at 30 dB, and
  confidence includes the placement margin (the groove now reads 4/4 at 0.33).
- **Bass register too wide.** The 30th percentile of pitches counted chord tones as bass; now the 10th + 7
  semitones.
- **6/8 read as 4/4, then triplets read as 6/8.** Per-onset votes depended on each source's lag and mixing
  sources blurred the thirds. Replaced with the per-source `split_of` test, and at least 6 judged beats before a
  piece is called compound.
- "1 of 1 beats split in two" appeared as evidence when almost nothing could be judged; that line is now only
  written when at least 6 beats were judged or some split in three.

## Step 13.3 — Score grid (`musicxml.py`, `midi.py`)

12 divisions per quarter (16th = 3, triplet 8th = 4). Barlines on the meter's downbeats; a pickup bar (number 0,
`implicit="yes"`) holds only the beats before bar 1, and whole bars before it stay whole. Each beat is snapped to
16ths or to triplet 8ths by the summed distance of its onsets to each grid (margin 0.03 of a beat, and one onset
within 0.05 of a third). Tuplets carry `time-modification` 3:2 and bracket marks; compound time gets a
dotted-quarter metronome. MIDI writes the time signature (clocks per click 36 in compound time) and the tempo in
quarter notes; MIDI import returns the time signature.

Found while checking the rendered scores:

- **One late onset broke a triplet beat.** Per-onset votes became a summed error per beat.
- **Lower staff in the treble clef** with bass ledger lines. The bass clef is used unless the lower notes sit
  mostly at or above C4.
- **6/8 melody transcribed an octave low.** The example's arpeggio overlapped the flute; it now sits an octave
  under the tune.
- **A squashed pickup bar in 6/8.** The lead-in was computed in bars, not beats. It is now `divmod(beats before bar 1,
  beats per bar)`, mirrored by `barAt` in `lib/music.ts`.

## Step 13.4 — USR 1.3.0, API and Music Studio

`musical_features.meter` (additive). The render endpoint and project bundle take the meter. Music Studio shows a
Time signature readout (with "dotted quarters per minute" on the tempo in compound time), bar lines in the piano
roll, bar numbers at the playhead from the meter, and says in the score's caption which signature and grid it used.
The caption used to claim "16ths and 8th-note triplets" for every simple-time score; it now describes the rule.
Recordings analysed before 1.3.0 have no meter: the readout says "not read yet", and a **Read time signature**
button re-runs the musical stage (warning first when that would replace saved corrections). Tested on a copy of
chord-progression with its meter removed on disk: "not read yet" became 4/4 at 90 %.

## Step 13.5 — Examples and tests

`scripts/generate_examples.py` adds `waltz.wav` (3/4, one-beat pickup), `six-eight.wav` (dotted quarter = 80) and
`triplets.wav` (4/4 at 100), with melody MIDI files; the existing examples regenerate byte-identical.
`tests/test_meter.py`: grouping from chords and from bass, compound from thirds, too few beats, lag invariance, a
few triplets staying 4/4, all four example recordings end to end, tuplets, straight 8ths, pickup bars, 6/8 bars and
tempo, two staves aligned, onset lag, MIDI time signature and tempo, the render endpoint with a meter.

| Recording | Meter | Confidence | First downbeat |
|---|---|---|---|
| waltz | 3/4 at 120 | 0.88 | 0.53 s (after a one-beat pickup) |
| six-eight | 6/8 at 80 | 0.90 | 1.53 s |
| triplets | 4/4 at 100, triplets written | 0.90 | 2.44 s |
| chord-progression | 4/4 at 120 | 0.90 | 0.07 s |
| mixed-demo | 4/4 at 120 | 0.90 | 2.04 s |
| drum-groove | 4/4 at 100 | 0.33 | 2.41 s |

## Step 13.6 — Verification

| Check | Result |
|---|---|
| `python -m pytest` | **159 passed** |
| `scripts/export_schema.py --check` | schema up to date |
| `npm test` | 29 passed (adds downbeats, bar numbers with a pickup, time-signature labels) |
| `npm run typecheck`, `npm run lint` | clean |
| `npm run build` | compiled; 10 routes |
| Browser, Edge (`qa.mjs`) | every page: one h1, active nav, labelled canvases, no overflow |
| Browser, Music Studio | waltz: 3/4, pickup G4, bar lines every 3 beats; 6/8: full first bar, bass clef, dotted-quarter mark; triplets: bracketed 3s; no console errors |

Limits that remain: one meter per file (no changes mid-piece), no odd meters, and pYIN's late onsets on soft
attacks can still put a spurious triplet in a bar. Test uploads deleted. README media: `music-studio.png`
re-captured from the waltz.

## Step 14.1 — Live microphone analysis (roadmap item 2)

Before: the microphone could record a take, and drove the Visual Universe and the Wave Lab spectrum live, but
nothing measured pitch while someone played. Decision D41 in plan.md: measure it in the browser.

- `lib/yin.ts`: `yin()` (difference function, cumulative-mean normalisation, first dip under 0.15, parabolic
  interpolation), `workletSource()` and the steadying rules (`toFrame`, `steadyPitch`). `yin` is self-contained
  because the worklet is built from its source text (a Blob URL module), so the tests and the browser run the
  same code.
- The worklet averages pairs of samples above 32 kHz and analyses 1024 samples every 512: about 47 readings a
  second at 48 kHz, 50 Hz to 2 kHz.
- `hooks/useLivePitch.ts`: asks for the microphone without echo cancellation, noise suppression or automatic
  gain (they bend pitch and level), loads the module once per AudioContext, keeps 12 s of frames in a ref, and
  connects through a muted gain so the browser keeps the node running without anything being heard. The
  microphone is released in a layout-effect cleanup, since hidden pages stay mounted.
- `components/audio/LivePanel.tsx`: the note in display type, "440.0 Hz, in tune" (or "12 cents sharp"), a cents
  meter with a ±5-cent band, the level, and a canvas trace drawn every animation frame from the ref. The trace
  centres itself on the last 4 s of pitch, eased, and labels C and G; semitone steps are drawn joined, bigger
  jumps as separate notes. A screen-reader line announces the note when it changes, not at the frame rate.
- Sound Lab header: **Listen live** / **Stop listening** (`aria-pressed`), available with or without a recording.

## Step 14.2 — Verification

| Check | Result |
|---|---|
| `npm test` | **45 passed** (16 new: sines from 82 to 1760 Hz within 2 cents, a 12-harmonic tone and a weak fundamental read at the fundamental, noise and silence, steadying, the worklet source at 48 and 44.1 kHz) |
| `npm run typecheck`, `npm run lint`, `npm run build` | clean; 10 routes |
| Edge, fake microphone playing `a440.wav` | "A4, 440.0 Hz, in tune" within 0.5 s; no console errors |
| Edge, fake microphone playing `c-major-scale.wav` | D4, E4, F4, G4, A4, B4, C5 followed in turn; trace climbs in steps |
| 390 px | no horizontal overflow |
| Leaving the page | the microphone track ends; coming back shows **Listen live** |
| Production build (`next start`) | works: the minified `yin` still runs inside the worklet |

The first cents meter was an SVG that kept its aspect ratio and came out 170 px wide with unreadable labels; it is
now built from HTML at the column's full width. README: `live.gif` added (the scale through the fake microphone).

## Step 14.3 — What's left on the roadmap

Learned instrument recognition (Phase 11) needs a training set. NSynth's smallest split is several hundred MB and
this machine has about 3 GB free, so it waits for a decision on the dataset and the disk.

The user chose to download NSynth's test split and train (Step 15).

## Step 15.1 — Data

- `download.magenta.tensorflow.org` serves a certificate for another name over HTTPS. Rather than fall back to plain
  HTTP, the same bucket was fetched from `storage.googleapis.com` (349.5 MB), piped straight into `tar` so the
  archive was never stored, with an MD5 of the stream matching Google's published hash.
- Extracted to the session scratchpad, outside OneDrive so it is not synced: 517 MB, 4,096 four-second notes at
  16 kHz, 53 instruments in 10 families (no synth lead; two flutes and two voices only).
- The first 30 MB of the validation split list the same 53 instruments, so it would add notes but no new
  instruments; it was not downloaded.

## Step 15.2 — Model

- `app/engines/instruments/learned.py`: `note_features` (101 numbers per note, level-independent: 40-band mel mean
  and spread, spectral shape relative to the fundamental, flux, zero crossings, attack, peak time, end level,
  decay slope, temporal centroid, harmonics 2–8 relative to the first, pitch, crop length), `note_crop` (from 10 ms
  before the onset, at most 2 s, resampled to 16 kHz), `Model` (numpy forward pass) and `recognise` (averages the
  probabilities over up to 24 clear notes; declines drums above 60 % percussive energy).
- `scripts/train_instrument_model.py`: every note cut at 0.25, 0.5, 1 and 2 s, plus one chord (one or two other
  notes of the same instrument), one with another family 10–20 dB under it, and one with noise 20–40 dB down:
  28,672 rows in 77 s.
- Evaluation holds out one instrument at a time (53 models), so each score is on an instrument the model never
  heard. Families and the instruments inside each family weigh the same.

| Setting (hidden, weight decay, dropout, epochs, input noise) | Per note | Balanced | Per instrument | Temperature |
|---|---|---|---|---|
| 64, 1e-4, 0.2, 40, 0.05 (first) | 39.3 % | 30.1 % | 44.6 % | 6.3 |
| 32, 1e-2, 0.5, 20, 0.05 | 37.5 % | 31.7 % | 44.3 % | 1.9 |
| 64, 3e-3, 0.5, 15, 0.3 | 38.7 % | 32.0 % | 44.1 % | 2.6 |
| **128, 1e-3, 0.5, 10, 0.5 (chosen)** | **39.3 %** | **32.8 %** | **46.8 %** | **2.8** |
| 16, 3e-2, 0.3, 20, 0.3 | 34.5 % | 30.5 % | 42.7 % | 1.4 |
| 64, 1e-4, 0.2, 5, 0.05 | 39.5 % | 31.4 % | 46.3 % | 3.0 |

Chance is 10 %. Every setting lands in the same place, so the limit is the 53 instruments, not the network.
Recall by family (chosen): organ 66 %, guitar 54 %, bass 48 %, strings 40 %, brass 37 %, reed 25 %, keyboard 24 %,
mallet 17 %, flute 11 %, voice 7 %. The main confusions are guitar, keyboard and bass with each other, brass
with reed, and flute and voice read as organ. Short crops score as well as long ones; mixes and noise cost 8–10 points.

## Step 15.3 — Product

- USR 1.4.0: `instruments_learned` (`model`, up to three `families` with `probability`, `notes_used`, `agreement`,
  `note`); the timbre stage fills it. `POST /api/instruments/recognise` fills it in for older recordings from the
  stored notes, without running the timbre stage again (which would re-transcribe and drop score corrections).
  `/api/instruments/engines` reports `learned`.
- Instrument Lab: "By the rules" and "By the trained model" side by side. Below 35 % for its first family the model
  shows "No clear answer" and what it leans towards. Its note states the training set and the held-out scores.

## Step 15.4 — Verification

| Check | Result |
|---|---|
| `python -m pytest` | **168 passed** (9 new: feature length and level independence, silence and short crops, harmonics, the shipped model, drums and empty recordings, averaging, a low line read as bass, the API, older recordings filled in with the notes unchanged) |
| `export_schema.py --check`; `npm test`; typecheck, lint, build | up to date; 45 passed; clean; 10 routes |
| Edge, bass line and waltz uploads | both opinions shown; older-recording button fills in the answer; 390 px without overflow; no console errors |

On the bundled examples (additive synth tones) the model has no clear answer (top 0.18–0.35) where the rules
often do: they were tuned on these sounds, and the model has heard 52 real instruments at most. The first intro
text said the model "is often sharper"; with these scores it is not, so the text was changed.

## Step 15.5 — What's left

More instruments is the fix. NSynth's training split has 953 (289,205 notes, 22 GB). Streamed through feature
extraction it needs no disk space, but it is a long download, so it waits for the user.

## Step 15.6 — Deferred, and the caches cleared (2026-12-23)

The user deferred the larger training set, so it moved from Next to Later in docs/roadmap.md and is marked
deferred in plan.md. Caches deleted, all regenerated on demand: the NSynth test split and its feature cache
(527 MB, outside the repo), `frontend/.next` (281 MB), `tsconfig.tsbuildinfo`, `backend/.pytest_cache` and the
`__pycache__` folders. Retraining now needs the test split downloaded again (`train_instrument_model.py
features`); the shipped model is unaffected. C: went from 2.3 GB to 3.1 GB free.
