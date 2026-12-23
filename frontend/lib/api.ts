/** Typed client for the Free-Wave FastAPI backend. */

import type { EmotionalFeatures, Meter, MusicalFeatures, NoteEvent, USR, VisualParameters } from "./usr";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public code: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit & { raw?: boolean }): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError(
      `Can't reach the Free-Wave engine at ${API_URL}. Start it with "uvicorn app.main:app" in backend/.`,
      0,
      "network",
    );
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    let code = "http_error";
    try {
      const body = await res.json();
      message = body?.error?.message ?? message;
      code = body?.error?.code ?? code;
      const detail = body?.error?.details?.[0];
      if (detail) message = `${message}: ${detail.loc?.slice(1).join(".")} ${detail.message}`;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(message, res.status, code);
  }
  if (init?.raw) return res as unknown as T;
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export type AudioSummary = {
  audio_id: string;
  source: string;
  origin: string;
  duration_s: number;
  created_at: string;
  stages_completed: string[];
};

export type Waveform = { points: number; duration_s: number; min: number[]; max: number[]; rms: number[] };
export type Spectrum = {
  start_s: number;
  end_s: number;
  frequencies_hz: number[];
  magnitudes_db: number[];
  peaks: { frequency_hz: number; magnitude_db: number; note: string | null; cents_offset: number | null }[];
  resolution_hz: number;
};
export type Spectrogram = {
  n_freq: number;
  n_time: number;
  frequencies_hz: number[];
  db_min: number;
  db_max: number;
  duration_s: number;
  scale: "log" | "linear";
  data: string;
};
export type Translation = { notes: NoteEvent[]; mapping: MappingRow[]; bpm: number; duration_s: number };
export type MappingRow = { token: string; note: string | null; beats: number; start_s: number; degree?: number };
export type Converted = {
  input: string | number;
  frequency_hz: number | null;
  midi: number | null;
  note: string | null;
  cents: number | null;
  wavelength_m: number | null;
  period_ms: number | null;
  error: string | null;
};
export type Oscillator = {
  shape: "sine" | "square" | "sawtooth" | "triangle";
  frequency: number;
  amplitude: number;
  phase: number;
  harmonics?: [number, number][] | null;
};
export type ExportFormat = "midi" | "musicxml" | "wav";
export type JobKind = "analysis" | "separation" | "speech";
/** Engine seconds per second of audio on a laptop CPU (mirrors backend/app/api/jobs.py). */
export const ENGINE_SECONDS_PER_SECOND: Record<JobKind, number> = { analysis: 0.1, separation: 0.08, speech: 0.12 };
export type WhisperModel = "tiny" | "base" | "small";
export type SpeechEngines = {
  available: boolean;
  install_hint: string | null;
  default_model: WhisperModel;
  models: { name: WhisperModel; size_mb: number; downloaded: boolean }[];
};
export type TranscriptFormat = "txt" | "srt" | "vtt";
export type Job = {
  audio_id: string;
  kind: JobKind;
  state: "queued" | "running" | "done" | "error";
  stage: string | null;
  stages_done: number;
  stages_total: number;
  error: string | null;
  started_at: string;
  finished_at: string | null;
  estimated_s: number | null;
};

export const api = {
  health: () =>
    request<{ status: string; usr_version: string; max_upload_mb: number; max_duration_s: number }>("/api/health"),
  list: () => request<AudioSummary[]>("/api/audio"),
  get: (id: string) => request<USR>(`/api/audio/${id}`),
  remove: (id: string) => request<void>(`/api/audio/${id}`, { method: "DELETE" }),
  upload: (file: File | Blob, filename: string, origin: "upload" | "recording" = "upload") => {
    const form = new FormData();
    form.append("file", file, filename);
    form.append("origin", origin);
    return request<USR>("/api/audio/upload", { method: "POST", body: form });
  },
  analyze: (id: string, stages?: string[]) => request<USR>("/api/audio/analyze", json({ audio_id: id, stages })),
  waveform: (id: string, points = 2000) => request<Waveform>(`/api/audio/${id}/waveform?points=${points}`),
  spectrum: (id: string, start?: number, end?: number) => {
    const q = new URLSearchParams({ points: "512" });
    if (start !== undefined) q.set("start_s", String(Math.max(0, start)));
    if (end !== undefined) q.set("end_s", String(end));
    return request<Spectrum>(`/api/audio/${id}/spectrum?${q}`);
  },
  spectrogram: (id: string, scale: "log" | "linear" = "log") =>
    request<Spectrogram>(`/api/audio/${id}/spectrogram?max_frames=1200&bins=256&scale=${scale}`),
  fileUrl: (id: string) => `${API_URL}/api/audio/${id}/file`,
  exportUrl: (id: string, fmt: ExportFormat) => `${API_URL}/api/music/${id}/export/${fmt}`,
  bundleUrl: (id: string) => `${API_URL}/api/projects/${id}/export`,
  stemUrl: (url: string) => `${API_URL}${url}`,

  detectNotes: (id: string) => request<MusicalFeatures>("/api/music/detect-notes", json({ audio_id: id })),
  saveNotes: (id: string, notes: NoteEvent[]) =>
    request<MusicalFeatures>(`/api/music/${id}/notes`, { ...json({ notes }), method: "PUT" }),
  discardNotes: (id: string) => request<MusicalFeatures>(`/api/music/${id}/notes`, { method: "DELETE" }),
  convert: (from: "frequency" | "note" | "midi", values: (string | number)[]) =>
    request<Converted[]>("/api/music/convert", json({ from, values })),
  render: async (body: {
    notes: NoteEvent[];
    format: ExportFormat;
    bpm?: number;
    title?: string;
    instrument?: string;
    key_tonic?: string | null;
    key_mode?: string | null;
    meter?: Meter | null;
  }) => (await request<Response>("/api/music/render", { ...json(body), raw: true })).blob(),

  waveWav: async (oscillators: Oscillator[], duration_s = 3) =>
    (await request<Response>("/api/wave/generate", { ...json({ oscillators, duration_s, format: "wav" }), raw: true })).blob(),
  waveToAudio: (oscillators: Oscillator[], duration_s = 3) =>
    request<USR>("/api/translate/wave-to-audio", json({ oscillators, duration_s, analyze: true })),

  instrumentEngines: () =>
    request<{ spectral: boolean; demucs: boolean; learned: boolean }>("/api/instruments/engines"),
  startJob: (body: {
    audio_id: string;
    kind: JobKind;
    stages?: string[];
    force?: boolean;
    method?: "spectral" | "demucs";
    model?: WhisperModel;
    language?: string | null;
  }) =>
    request<Job>("/api/jobs", json(body)),
  job: (id: string, kind: JobKind) => request<Job>(`/api/jobs/${id}/${kind}`),
  jobs: (id: string) => request<Job[]>(`/api/jobs/${id}`),
  speechEngines: () => request<SpeechEngines>("/api/speech/engines"),
  transcriptUrl: (id: string, fmt: TranscriptFormat) => `${API_URL}/api/speech/${id}/export/${fmt}`,
  recogniseInstruments: (id: string) =>
    request<USR>("/api/instruments/recognise", json({ audio_id: id })),
  separate: (id: string, method: "spectral" | "demucs" = "spectral") =>
    request<USR>("/api/instruments/separate", json({ audio_id: id, method })),
  emotion: (id: string) => request<EmotionalFeatures>("/api/emotion/analyze", json({ audio_id: id })),
  visual: (id: string) => request<VisualParameters>("/api/visual/parameters", json({ audio_id: id })),

  translateOptions: () =>
    request<{ schemes: string[]; scales: string[]; instruments: string[] }>("/api/translate/schemes"),
  translateText: (body: { text: string; scheme: string; scale: string; tonic: string; bpm: number; octaves?: number }) =>
    request<Translation>("/api/translate/text", json(body)),
  translateSymbols: (body: { sequence: string; mapping: Record<string, string | null>; bpm: number; beats: number; separator?: string | null }) =>
    request<Translation>("/api/translate/symbols", json(body)),
  notesToAudio: (notes: NoteEvent[], instrument: string, name: string) =>
    request<USR>("/api/translate/to-audio", json({ notes, instrument, name, origin: "text", analyze: true })),
};

export function download(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
