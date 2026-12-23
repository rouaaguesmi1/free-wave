# Architecture

Free-Wave has three parts: a Python engine that analyses sound, a Next.js studio that shows and plays it, and a shared schema, the Universal Sound Representation (USR), that both sides agree on.

```
 browser (Next.js, :3000)                         engine (FastAPI, :8000)
 ┌──────────────────────────────┐   HTTP/JSON    ┌───────────────────────────────────┐
 │ labs ── hooks ── lib/api.ts  │ ─────────────▶ │ api/ routers                      │
 │   │                          │ ◀───────────── │   │                               │
 │   ├─ canvas scopes           │   USR, views,  │ services/ pipeline, audio_service │
 │   ├─ Web Audio synth         │   WAV, MIDI,   │   │                               │
 │   └─ three.js universe       │   MusicXML     │ engines/ signal, pitch, …         │
 └──────────────────────────────┘                │   │                               │
               ▲                                 │ core/ storage (filesystem)        │
               │ lib/usr.d.ts (generated)        └───────────────────────────────────┘
               └──────── shared/schemas/usr.schema.json ◀── app/schemas/usr.py
```

## The contract: USR

`backend/app/schemas/usr.py` is the single source of truth. `backend/scripts/export_schema.py` writes it to `shared/schemas/usr.schema.json`; `npm run types` in the frontend turns that into `frontend/lib/usr.d.ts`. CI-style check: `python scripts/export_schema.py --check` (run in `backend/`) fails if the committed schema is stale.

Every lab reads one USR per recording, so a recording analysed in the Sound Lab is already understood by the Music Studio, the Emotion Lab and the rest. See [universal-sound-representation.md](universal-sound-representation.md).

## Backend

| Layer | Folder | Responsibility |
|---|---|---|
| API | `app/api/` | Request validation, response shapes, HTTP errors. No DSP. |
| Services | `app/services/` | `pipeline.py` runs analysis stages; `audio_service.py` ingests uploads and serves views. |
| Engines | `app/engines/` | Pure functions on numpy arrays: no HTTP, no storage. Unit-tested directly. |
| Core | `app/core/` | Settings from the environment, typed errors, filesystem storage. |

### Analysis pipeline

Stages are registered with their prerequisites and resolved in dependency order:

```
signal → frequency → musical → timbre → emotion → visual        separation, voice, speech (on demand)
```

`POST /api/audio/analyze` runs every stage except the on-demand ones (separation, voice, speech) unless told otherwise; a stage already listed in `stages_completed` is skipped unless `force` is set. The USR is written to disk after each stage, so a failure part-way keeps the work already done. Expensive intermediates (the pYIN f0 track, the STFT) are cached per recording in `cache/`.

Frame-local work runs over 60-second overlapping blocks (`engines/signal/blocks.py`), so memory stays flat however long the recording is; see [signal-processing.md](signal-processing.md#long-recordings-signalblockspy).

### Background jobs

An hour of audio takes minutes to analyse, so the interface never waits on one long request. `POST /api/jobs` (`{audio_id, kind: "analysis" | "separation" | "speech", stages?, force?, method?, model?, language?}`) queues the work and returns `202` with a job; `GET /api/jobs/{audio_id}/{kind}` reports `state` (`queued`, `running`, `done`, `error`), the current `stage`, `stages_done` of `stages_total`, and a rough `estimated_s`. `useUsr` polls it, shows the progress, and picks a running job back up after a reload by listing `GET /api/jobs/{audio_id}` (an empty list when there is none).

- Jobs run one at a time in a worker thread (`services/jobs.py`): each is CPU- and memory-bound, so two at once would only compete.
- Starting a job that is already running returns the running one.
- Each recording has a lock (`pipeline.lock`). A request that needs a stage while a job is computing it waits and then finds it done, instead of computing it twice.
- A recording can't be deleted while one of its jobs runs.
- Jobs live in the engine's memory. If the engine restarts mid-job, the stages already saved are kept, and starting the job again carries on from there.

The synchronous `POST /api/audio/analyze` and `POST /api/instruments/separate` remain for scripts and tests.

### Storage

No database. Each recording is a folder named by a random 32-hex id:

```
backend/storage/<audio_id>/
  original.<ext>   the upload, untouched
  samples.npy      mono float32 at the analysis rate (22 050 Hz)
  usr.json         the USR, written atomically
  cache/           f0.npz, STFT
  stems/           separated stems as WAV
```

Ids are validated against `^[a-f0-9]{32}$` before touching the filesystem. Set `FREEWAVE_STORAGE_DIR` to move the store.

### Configuration

Environment variables (all optional): `FREEWAVE_STORAGE_DIR`, `FREEWAVE_MAX_UPLOAD_MB` (1024), `FREEWAVE_MAX_DURATION_S` (7200), `FREEWAVE_ANALYSIS_SR` (22050), `FREEWAVE_CORS_ORIGINS`. The caps guard disk space: a stored hour takes about 1.6 GB (the 22.05 kHz analysis copy and four 16-bit stems) plus the upload itself. Any `localhost` / `127.0.0.1` origin is allowed for development.

### Errors

Engine and service code raises typed errors (`NotFound`, `UnsupportedMedia`, `PayloadTooLarge`, `AnalysisRequired`, `InsufficientStorage`, `EngineUnavailable`); one handler turns them into `{"error": {"code", "message"}}` with the matching status. Anything unexpected is logged with its stack trace and returned as a generic 500. A background job reports a typed error's message the same way; for anything else it says only that processing stopped, and the log has the rest.

Ingest and separation check free disk space before writing (`storage.require_space`, with 256 MB kept free) and refuse with a 507 and a plain message, rather than failing halfway through a file.

### Optional heavy engines

Demucs (neural separation) is detected at runtime. If it is not installed, `GET /api/instruments/engines` says so and the Instrument Lab offers only spectral separation. Speech to text works the same way. faster-whisper (`requirements-speech.txt`, about 400 MB with CTranslate2 and onnxruntime, no PyTorch) is imported only when a transcription starts; `GET /api/speech/engines` reports whether it is installed and which models are already downloaded, and the Voice Lab shows the install command when it is not. A model is fetched from Hugging Face the first time it is used, into the Hugging Face cache, after a free-space check; it is loaded once per process and kept. Audio is decoded by Free-Wave and handed to Whisper as 16 kHz samples, so Whisper's own decoder (PyAV) is never used. Nothing else depends on machine-learning packages: the trained instrument model is a 56 KB `.npz` read with numpy, trained by `backend/scripts/train_instrument_model.py`.

## Frontend

| Folder | Contents |
|---|---|
| `app/<lab>/` | One route per lab. `page.tsx` is a server shell (title, Suspense); the lab itself is a client component. |
| `components/interface/` | Rack navigation, buttons, readouts, `LabFrame` (recording picker, loading, "analyse first" states). |
| `components/visualizations/` | Canvas scopes, the dashboard hero trace, the three.js universe. |
| `components/music/`, `components/audio/` | Piano roll, sheet music (OSMD), intake and microphone, transport, stem mixer. |
| `components/voice/` | Intonation trace, transcript that follows the playhead, vowel chart. |
| `hooks/` | `useSelectedAudio` (URL `?id=` or last opened), `useUsr` (fetch, background jobs with progress), `useAudioPlayer`, `useLivePitch` (microphone → AudioWorklet → frames for the Sound Lab tuner). |
| `lib/` | API client, note maths, Web Audio synth, formatting, colour maps, generated USR types. |

Things that matter when editing it:

- **Next 16 keeps visited routes mounted but hidden.** Anything that makes sound must stop in a `useLayoutEffect` cleanup, or audio keeps playing after you leave the page.
- **Browser-only libraries** (three.js, OSMD) load through `next/dynamic` with `ssr: false`.
- **The live pitch worklet is built from `lib/yin.ts`.** `workletSource()` writes `yin.toString()` into the module it loads from a Blob URL, so the browser and the vitest suite run the same detector. Keep `yin` self-contained: no imports and no module-level names inside it.
- **`useSearchParams` needs a Suspense boundary**; each page provides one.
- **React Compiler lint rules are on.** Don't set state synchronously in effects or read refs during render; the hooks show the patterns used instead (state tagged with the id it belongs to, `useSyncExternalStore` for `localStorage` and media queries).
- **Visual rules** live in [design-system.md](design-system.md).

## Testing

| Suite | Command | Covers |
|---|---|---|
| Backend | `python -m pytest` (in `backend/`) | DSP on synthesised signals with known answers, the pipeline, every API route |
| Frontend unit | `npm test` | Note maths and formatting |
| Frontend static | `npm run typecheck`, `npm run lint`, `npm run build` | Types against the generated USR, React rules, production build |

Engine tests synthesise their input (a 440 Hz tone, a C major scale, triads under a louder melody), so each assertion states the physically correct answer rather than a recorded snapshot.
