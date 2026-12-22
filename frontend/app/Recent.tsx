"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api, API_URL, type AudioSummary } from "@/lib/api";
import { formatDate, formatDuration } from "@/lib/format";

const ORIGIN: Record<string, string> = { upload: "Upload", recording: "Microphone", generated: "Wave Lab", text: "From text" };

/** Recent recordings + engine status. Fetched in the browser: the API runs on the user's machine. */
export function Recent() {
  const [items, setItems] = useState<AudioSummary[] | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    api
      .list()
      .then(setItems)
      .catch(() => setOffline(true));
  }, []);

  return (
    <section className="grid gap-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div>
        <h2 className="display text-4xl">Recent recordings</h2>
        <p className="mt-3 max-w-[40ch] text-sm text-muted">
          {offline ? (
            <>
              The engine isn&apos;t answering at <span className="tabular text-porcelain">{API_URL}</span>. Start it from
              the backend folder with <code className="text-porcelain">uvicorn app.main:app</code>, then reload.
            </>
          ) : (
            "Stored on your Free-Wave engine. Open one to continue where you left off."
          )}
        </p>
      </div>
      {items && items.length > 0 ? (
        <ul className="divide-y divide-grid border-y border-grid">
          {items.slice(0, 6).map((a) => (
            <li key={a.audio_id}>
              <Link href={`${voiceOnly(a.stages_completed) ? "/voice-lab" : "/sound-lab"}?id=${a.audio_id}`} className="group grid grid-cols-[1fr_auto] gap-x-6 py-3">
                <span className="truncate text-porcelain group-hover:text-phosphor">{a.source}</span>
                <span className="tabular text-right text-sm text-muted">{formatDuration(a.duration_s)}</span>
                <span className="text-xs text-faint">
                  {ORIGIN[a.origin] ?? a.origin}, {formatDate(a.created_at)}
                </span>
                <span className="text-right text-xs text-faint">{status(a.stages_completed)}</span>
              </Link>
            </li>
          ))}
        </ul>
      ) : items ? (
        <p className="self-end text-muted">
          Nothing here yet.{" "}
          <Link href="/sound-lab" className="text-phosphor underline-offset-4 hover:underline">
            Upload or record something
          </Link>{" "}
          to begin.
        </p>
      ) : null}
    </section>
  );
}

/** What has been done to a recording, in the words of the labs that did it. */
function status(stages: string[]): string {
  if (stages.includes("visual")) return stages.includes("speech") ? "Analysed and transcribed" : "Analysed";
  if (stages.includes("speech")) return "Transcribed";
  if (stages.includes("voice")) return "Voice measured";
  return stages.some((s) => s !== "signal") ? "Partly analysed" : "Not analysed yet";
}

/** Recordings only looked at in the Voice Lab reopen there. */
function voiceOnly(stages: string[]): boolean {
  return !stages.includes("visual") && (stages.includes("voice") || stages.includes("speech"));
}
