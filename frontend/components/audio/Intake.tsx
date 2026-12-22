"use client";

import { useEffect, useRef, useState } from "react";

import { Button, Notice } from "@/components/interface/ui";
import { api } from "@/lib/api";
import { formatDuration } from "@/lib/format";
import type { USR } from "@/lib/usr";
import { blobToMonoWav } from "@/lib/wav";

const ACCEPT = ".wav,.flac,.ogg,.oga,.mp3,.aiff,.aif";

/** Upload a file or record from the microphone. Calls onReady with the new recording's USR. */
export function Intake({ onReady }: { onReady: (usr: USR) => void }) {
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [limits, setLimits] = useState<{ mb: number; s: number } | null>(null);
  useEffect(() => {
    api.health().then((h) => setLimits({ mb: h.max_upload_mb, s: h.max_duration_s })).catch(() => undefined);
  }, []);
  const input = useRef<HTMLInputElement>(null);

  async function send(file: Blob, name: string, origin: "upload" | "recording") {
    setBusy(origin === "upload" ? `Uploading ${name}…` : "Saving recording…");
    setError(null);
    try {
      onReady(await api.upload(file, name, origin));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="grid gap-8 md:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const f = e.dataTransfer.files[0];
          if (f) void send(f, f.name, "upload");
        }}
        className={`scope flex min-h-56 flex-col items-start justify-end gap-4 p-6 transition-colors duration-[120ms] ${
          dragging ? "border-phosphor" : ""
        }`}
      >
        <p className="display text-4xl">Drop a recording here</p>
        <p className="max-w-[48ch] text-sm text-muted">
          WAV, FLAC, OGG or MP3{limits ? `, up to ${limits.mb >= 1024 ? `${+(limits.mb / 1024).toFixed(1)} GB` : `${limits.mb} MB`} and ${limits.s >= 3600 ? `${+(limits.s / 3600).toFixed(1)} hours` : `${Math.round(limits.s / 60)} minutes`}` : ""}. The file is analysed on your own Free-Wave engine.
        </p>
        <div className="flex gap-3">
          <Button variant="primary" busy={busy} onClick={() => input.current?.click()}>
            Choose a file
          </Button>
        </div>
        <input
          ref={input}
          type="file"
          accept={ACCEPT}
          className="sr-only"
          aria-label="Choose an audio file"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void send(f, f.name, "upload");
            e.target.value = "";
          }}
        />
      </div>
      <Recorder disabled={!!busy} onDone={(wav) => send(wav, `recording-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-")}.wav`, "recording")} />
      {error && (
        <div className="md:col-span-2">
          <Notice tone="error">{error}</Notice>
        </div>
      )}
    </div>
  );
}

function Recorder({ onDone, disabled }: { onDone: (wav: Blob) => void; disabled: boolean }) {
  const [state, setState] = useState<"idle" | "recording" | "processing">("idle");
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const level = useRef<HTMLDivElement>(null);
  const cleanup = useRef<() => void>(() => {});

  useEffect(() => () => cleanup.current(), []);

  async function start() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks: Blob[] = [];
      const rec = new MediaRecorder(stream);
      const ctx = new AudioContext();
      const analyser = ctx.createAnalyser();
      ctx.createMediaStreamSource(stream).connect(analyser);
      const buf = new Float32Array(analyser.fftSize);
      const t0 = performance.now();
      let raf = 0;
      const tick = () => {
        analyser.getFloatTimeDomainData(buf);
        let peak = 0;
        for (const v of buf) peak = Math.max(peak, Math.abs(v));
        if (level.current) level.current.style.transform = `scaleX(${Math.min(1, peak * 1.4)})`;
        setElapsed((performance.now() - t0) / 1000);
        raf = requestAnimationFrame(tick);
      };
      tick();
      cleanup.current = () => {
        cancelAnimationFrame(raf);
        stream.getTracks().forEach((t) => t.stop());
        void ctx.close();
        if (rec.state === "recording") rec.stop();
      };
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = async () => {
        cleanup.current();
        setState("processing");
        try {
          onDone(await blobToMonoWav(new Blob(chunks, { type: rec.mimeType })));
        } catch {
          setError("The recording could not be decoded. Try again, or upload a file instead.");
        } finally {
          setState("idle");
        }
      };
      recorder.current = rec;
      rec.start();
      setState("recording");
    } catch {
      setError("Microphone access was blocked. Allow it in the browser's site settings to record.");
    }
  }

  return (
    <div className="flex flex-col justify-end gap-4 border-t border-grid pt-6 md:border-l md:border-t-0 md:pl-8 md:pt-0">
      <p className="text-lg text-porcelain">Or record from your microphone</p>
      <p className="text-sm text-muted">Sing a phrase, play an instrument, or whistle. Short and clean recordings transcribe best.</p>
      <div className="flex items-center gap-4">
        {state === "recording" ? (
          <Button variant="danger" onClick={() => recorder.current?.stop()}>
            Stop at {formatDuration(elapsed)}
          </Button>
        ) : (
          <Button onClick={start} disabled={disabled || state === "processing"} busy={state === "processing" ? "Processing…" : null}>
            Start recording
          </Button>
        )}
        <div className="h-1 flex-1 overflow-hidden rounded-full bg-grid" aria-hidden>
          <div ref={level} className="h-full origin-left bg-phosphor" style={{ transform: "scaleX(0)" }} />
        </div>
      </div>
      {error && <Notice tone="error">{error}</Notice>}
    </div>
  );
}
