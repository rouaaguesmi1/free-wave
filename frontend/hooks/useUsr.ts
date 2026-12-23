"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { api, ApiError, type Job, type JobKind, type WhisperModel } from "@/lib/api";
import type { USR } from "@/lib/usr";

/** What a running job is doing, for progress displays. */
export type Progress = {
  kind: JobKind;
  label: string;
  done: number;
  total: number;
  /** Rough total duration from the engine (seconds), when it can estimate one. */
  estimatedS: number | null;
  startedAt: number;
};

export type UsrState = {
  usr: USR | null;
  loading: boolean;
  error: string | null;
  busy: string | null;
  progress: Progress | null;
  setUsr: (usr: USR) => void;
  /** Run pipeline stages (with their prerequisites) as a background job and refresh the USR.
   *  `force` runs them again even when done (it replaces the transcription and its saved corrections). */
  analyze: (stages?: string[], label?: string, force?: boolean) => Promise<USR | null>;
  /** Separate the recording into stems as a background job. */
  separate: (method?: "spectral" | "demucs") => Promise<USR | null>;
  /** Write down the recording's speech (Whisper, on the engine) as a background job. */
  transcribe: (model: WhisperModel, language: string | null) => Promise<USR | null>;
  /** Run an arbitrary request that returns a fresh USR. */
  run: (label: string, task: () => Promise<USR>) => Promise<USR | null>;
};

type Loaded = { id: string; usr: USR | null; error: string | null };

const STAGE_NAMES: Record<string, string> = {
  signal: "signal features",
  frequency: "pitch tracking",
  musical: "notes, key and chords",
  timbre: "timbre",
  emotion: "mood",
  visual: "visual mapping",
  separation: "separating stems",
  voice: "voice measurements",
};
const POLL_MS = 800;
const VERBS: Record<JobKind, string> = { analysis: "Analysing", separation: "Separating", speech: "Transcribing" };

function describe(job: Job, verb: string): string {
  if (job.state === "queued") return `${verb}: waiting for the engine`;
  if (job.kind === "separation") return `${verb}…`;
  if (job.kind === "speech") {
    if (job.stage !== "speech") return `${verb}: loading the Whisper model (downloaded once, the first time)`;
    return `${verb}: ${Math.round((100 * job.stages_done) / Math.max(1, job.stages_total))} % of the recording`;
  }
  if (!job.stage || !job.stages_total) return `${verb}: starting…`;
  const stage = STAGE_NAMES[job.stage] ?? job.stage;
  return `${verb}: ${stage} (${Math.min(job.stages_done + 1, job.stages_total)} of ${job.stages_total})`;
}

export function useUsr(id: string | null): UsrState {
  // What was fetched, tagged with its id: a result for another id counts as "not loaded yet".
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const [progress, setProgress] = useState<(Progress & { id: string }) | null>(null);
  const [busyLabel, setBusyLabel] = useState<string | null>(null);
  // The recording on screen: a job that finishes after the user moved on must not overwrite it.
  const current = useRef<string | null>(id);
  useEffect(() => {
    current.current = id;
  }, [id]);

  const setUsr = useCallback((usr: USR) => setLoaded({ id: usr.metadata.audio_id, usr, error: null }), []);

  /** Poll a started job until it ends, then load the fresh USR. */
  const follow = useCallback(
    async (job: Job, verb: string): Promise<USR | null> => {
      const audioId = job.audio_id;
      const startedAt = Date.parse(job.started_at) || Date.now();
      let j = job;
      while (j.state === "queued" || j.state === "running") {
        if (current.current !== audioId) return null;
        setProgress({ id: audioId, kind: j.kind, label: describe(j, verb), done: j.stages_done, total: j.stages_total, estimatedS: j.estimated_s, startedAt });
        await new Promise((r) => setTimeout(r, POLL_MS));
        j = await api.job(audioId, j.kind);
      }
      setProgress((p) => (p?.id === audioId ? null : p));
      if (j.state === "error") throw new Error(j.error ?? "The engine could not finish this job.");
      const usr = await api.get(audioId);
      if (current.current === audioId) setUsr(usr);
      return usr;
    },
    [setUsr],
  );

  const startJob = useCallback(
    async (
      kind: JobKind,
      verb: string,
      body: { stages?: string[]; force?: boolean; method?: "spectral" | "demucs"; model?: WhisperModel; language?: string | null },
    ) => {
      if (!id) return null;
      setRunError(null);
      try {
        return await follow(await api.startJob({ audio_id: id, kind, ...body }), verb);
      } catch (e) {
        setProgress(null);
        setRunError(e instanceof Error ? e.message : String(e));
        return null;
      }
    },
    [id, follow],
  );

  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    api
      .get(id)
      .then((usr) => !cancelled && setLoaded({ id, usr, error: null }))
      .catch((e: ApiError) => !cancelled && setLoaded({ id, usr: null, error: e.message }));
    // A job started before a reload (or from another tab) is still running: pick it up again.
    api
      .jobs(id)
      .then((list) => {
        for (const job of list) {
          if (!cancelled && (job.state === "queued" || job.state === "running")) {
            follow(job, VERBS[job.kind]).catch((e: Error) => setRunError(e.message));
          }
        }
      })
      .catch(() => undefined); // the recording itself failed to load: shown by api.get above
    return () => {
      cancelled = true;
    };
  }, [id, follow]);

  const run = useCallback(
    async (label: string, task: () => Promise<USR>) => {
      setBusyLabel(label);
      setRunError(null);
      try {
        const next = await task();
        setUsr(next);
        return next;
      } catch (e) {
        setRunError(e instanceof Error ? e.message : String(e));
        return null;
      } finally {
        setBusyLabel(null);
      }
    },
    [setUsr],
  );

  const analyze = useCallback(
    (stages?: string[], label = "Analysing", force = false) =>
      startJob("analysis", label.replace(/…$/, ""), { stages, force }),
    [startJob],
  );
  const separate = useCallback(
    (method: "spectral" | "demucs" = "spectral") =>
      startJob("separation", method === "demucs" ? "Running Demucs" : "Separating", { method }),
    [startJob],
  );

  const transcribe = useCallback(
    (model: WhisperModel, language: string | null) => startJob("speech", "Transcribing", { model, language }),
    [startJob],
  );

  const shown = loaded && id && loaded.id === id ? loaded : null;
  const activeProgress = progress && progress.id === id ? progress : null;
  return {
    usr: shown?.usr ?? null,
    loading: !!id && !shown,
    error: runError ?? shown?.error ?? null,
    busy: activeProgress?.label ?? busyLabel,
    progress: activeProgress,
    setUsr,
    analyze,
    separate,
    transcribe,
    run,
  };
}

export function hasStage(usr: USR | null, stage: string): boolean {
  return !!usr?.stages_completed.includes(stage as never);
}
