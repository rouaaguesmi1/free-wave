"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import { useSelectedAudio } from "@/hooks/useSelectedAudio";
import { useUsr, type UsrState } from "@/hooks/useUsr";
import { api, ENGINE_SECONDS_PER_SECOND, type AudioSummary } from "@/lib/api";
import { formatApprox, formatDuration } from "@/lib/format";

import { Intake } from "../audio/Intake";

import { JobProgress } from "./JobProgress";
import { Notice, PageHeader } from "./ui";

type Props = {
  title: string;
  purpose: string;
  /** Stages this lab needs; the frame offers to run them when missing. */
  needs?: string[];
  needsLabel?: string;
  children: (state: UsrState & { id: string }) => ReactNode;
  headerExtra?: ReactNode;
  /** Offer upload and microphone recording right here when no recording is chosen. */
  intake?: boolean;
};

/** Shared lab scaffolding: pick a recording, load its USR, run the stages this lab needs. */
export function LabFrame({ title, purpose, needs = [], needsLabel, children, headerExtra, intake = false }: Props) {
  const [id, select] = useSelectedAudio();
  const state = useUsr(id);
  const missing = needs.filter((s) => !state.usr?.stages_completed.includes(s as never));

  return (
    <>
      <PageHeader title={title} purpose={purpose}>
        {headerExtra}
        <RecordingPicker value={id} onChange={select} />
      </PageHeader>
      {!id ? (
        intake ? (
          <div className="space-y-12">
            <Intake onReady={(usr) => select(usr.metadata.audio_id)} />
            <EmptyRecording onPick={select} />
          </div>
        ) : (
          <EmptyRecording onPick={select} />
        )
      ) : state.loading && !state.usr ? (
        <p className="text-muted">Loading the analysis…</p>
      ) : state.error && !state.usr ? (
        <div className="space-y-4">
          <Notice tone="error">{state.error}</Notice>
          <EmptyRecording onPick={select} />
        </div>
      ) : state.usr && missing.length > 0 ? (
        <div className="max-w-[62ch] space-y-4 py-6">
          <p className="text-lg">
            <span className="text-porcelain">{state.usr.metadata.source}</span>{" "}
            <span className="text-muted">hasn&apos;t been analysed for this lab yet.</span>
          </p>
          <p className="text-sm text-muted">
            This runs {needsLabel ?? missing.join(", ")} on the engine
            {state.usr.metadata.duration_s > 90
              ? `. At ${formatDuration(state.usr.metadata.duration_s)} long it takes ${formatApprox(state.usr.metadata.duration_s * ENGINE_SECONDS_PER_SECOND.analysis)} on a typical laptop, in the background: you can use the other labs meanwhile.`
              : ", which takes a few seconds."}
          </p>
          {state.error && <Notice tone="error">{state.error}</Notice>}
          <button
            onClick={() => state.analyze(needs)}
            disabled={!!state.busy}
            className="rounded-[var(--radius-control)] bg-phosphor px-4 py-2.5 text-sm font-semibold text-ink hover:bg-[#f7c97f] disabled:opacity-60"
          >
            {state.progress ? "Analysing…" : (state.busy ?? "Analyse recording")}
          </button>
          {state.progress && <JobProgress progress={state.progress} />}
        </div>
      ) : state.usr ? (
        <>
          {state.error && (
            <div className="mb-6">
              <Notice tone="error">{state.error}</Notice>
            </div>
          )}
          {children({ ...state, id })}
        </>
      ) : null}
    </>
  );
}

export function RecordingPicker({ value, onChange }: { value: string | null; onChange: (id: string | null) => void }) {
  const [items, setItems] = useState<AudioSummary[] | null>(null);
  useEffect(() => {
    api.list().then(setItems).catch(() => setItems([]));
  }, [value]);
  if (!items || items.length === 0) return null;
  return (
    <label className="flex items-center gap-2 text-sm text-muted">
      <span className="sr-only md:not-sr-only">Recording</span>
      <select
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value || null)}
        className="max-w-64 rounded-[var(--radius-control)] border border-grid bg-panel px-2.5 py-2 text-porcelain hover:border-grid-strong"
      >
        {!value && <option value="">Choose a recording</option>}
        {items.map((a) => (
          <option key={a.audio_id} value={a.audio_id}>
            {a.source} ({formatDuration(a.duration_s)})
          </option>
        ))}
      </select>
    </label>
  );
}

function EmptyRecording({ onPick }: { onPick: (id: string) => void }) {
  const [items, setItems] = useState<AudioSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.list().then(setItems).catch((e) => setError(e.message));
  }, []);
  return (
    <div className="grid gap-10 py-6 md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div className="max-w-[46ch]">
        <p className="text-lg text-porcelain">Choose a recording to work on.</p>
        <p className="mt-2 text-muted">
          Upload a file or record from your microphone in the{" "}
          <Link href="/sound-lab" className="text-phosphor underline-offset-4 hover:underline">
            Sound Lab
          </Link>
          , or make one from text in the{" "}
          <Link href="/translation-studio" className="text-phosphor underline-offset-4 hover:underline">
            Translation Studio
          </Link>
          .
        </p>
      </div>
      {error ? (
        <Notice tone="error">{error}</Notice>
      ) : items && items.length > 0 ? (
        <ul className="divide-y divide-grid border-y border-grid">
          {items.slice(0, 8).map((a) => (
            <li key={a.audio_id}>
              <button
                onClick={() => onPick(a.audio_id)}
                className="flex w-full items-baseline justify-between gap-4 px-1 py-3 text-left hover:text-phosphor"
              >
                <span className="truncate">{a.source}</span>
                <span className="tabular shrink-0 text-sm text-muted">{formatDuration(a.duration_s)}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : items ? (
        <p className="text-muted">No recordings yet.</p>
      ) : null}
    </div>
  );
}
