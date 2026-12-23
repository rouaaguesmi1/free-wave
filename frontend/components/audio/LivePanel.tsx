"use client";

import { useEffect, useRef, useState } from "react";

import { Notice } from "@/components/interface/ui";
import type { LivePitch } from "@/hooks/useLivePitch";
import { THEME } from "@/lib/colormap";
import { formatHz } from "@/lib/format";
import { frequencyToMidi, frequencyToNote, midiToFrequency, midiToName } from "@/lib/music";
import { MIN_DB, steadyPitch, type LiveFrame } from "@/lib/yin";

import { label } from "../visualizations/canvas";

const SPAN_S = 10; // seconds of trace on screen
const RANGE_ST = 12; // semitones above and below the trace's centre
const LEVEL_H = 44; // px of level strip under the pitch trace
const GUTTER = 44;
const IN_TUNE_CENTS = 5;

type Reading = { hz: number | null; db: number | null };

/** Live tuner and pitch trace from the microphone. */
export function LivePanel({ live }: { live: LivePitch }) {
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const [reading, setReading] = useState<Reading>({ hz: null, db: null });
  const centre = useRef<number | null>(null); // MIDI number the trace is centred on, eased

  useEffect(() => {
    if (live.state !== "on") return;
    let raf = 0;
    let lastUi = 0;
    const tick = (ms: number) => {
      const frames = live.frames.current;
      const now = live.now.current;
      const hz = steadyPitch(frames, now);
      if (ms - lastUi > 80) {
        lastUi = ms;
        const db = frames.length ? frames[frames.length - 1].db : null;
        setReading((r) => (r.hz === hz && r.db !== null && db !== null && Math.abs(r.db - db) < 0.5 ? r : { hz, db }));
      }
      draw(canvas.current, frames, now, centre);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [live.state, live.frames, live.now]);

  const note = reading.hz ? frequencyToNote(reading.hz) : null;
  const cents = note ? Math.round(note.cents) : null;
  const tuning =
    cents === null ? null : Math.abs(cents) <= IN_TUNE_CENTS ? "in tune" : cents > 0 ? `${cents} cents sharp` : `${-cents} cents flat`;

  return (
    <div className="space-y-4">
      {live.error && <Notice tone="error">{live.error}</Notice>}
      <div className="grid gap-8 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)]">
        <div className="flex flex-col gap-5">
          <div>
            <p className="text-sm text-muted">Note</p>
            <p className="display mt-1 text-[64px] text-porcelain" aria-hidden>
              {note ? note.name : "–"}
            </p>
            {/* Announced once per note, not at the frame rate. */}
            <p className="sr-only" aria-live="polite">
              {note ? `${note.name}, ${tuning}` : ""}
            </p>
            <p className="tabular mt-1 text-sm text-muted">
              {reading.hz ? `${reading.hz < 1000 ? `${reading.hz.toFixed(1)} Hz` : formatHz(reading.hz)}, ${tuning}` : live.state === "on" ? "Sing or play one steady note." : "\u00a0"}
            </p>
          </div>
          <CentsMeter cents={cents} />
          <div>
            <p className="text-sm text-muted">Level</p>
            <p className="tabular mt-1 text-[21px] font-medium text-porcelain">
              {reading.db !== null && reading.db > -119 ? reading.db.toFixed(0) : "–"}
              <span className="ml-1.5 text-sm font-normal text-muted">dBFS</span>
            </p>
            <LevelBar db={reading.db} />
          </div>
        </div>
        <div>
          <canvas
            ref={canvas}
            className="scope block h-[300px] w-full"
            role="img"
            aria-label="Pitch heard by the microphone over the last 10 seconds, with the input level underneath. Gaps are silence, noise or chords."
          />
          <p className="mt-2 text-xs text-faint">
            Pitch by YIN, measured in this browser 47 times a second; nothing is recorded or uploaded. One note at a
            time: chords, noise and very quiet sounds (under {MIN_DB} dBFS) leave gaps.
          </p>
        </div>
      </div>
    </div>
  );
}

/** −50 … +50 cents, with the in-tune band around zero. */
function CentsMeter({ cents }: { cents: number | null }) {
  const pos = (c: number) => `${50 + Math.max(-50, Math.min(50, c))}%`;
  const inTune = cents !== null && Math.abs(cents) <= IN_TUNE_CENTS;
  return (
    <div aria-hidden>
      <div className="relative h-10">
        <div className="absolute inset-x-0 top-1/2 h-px bg-grid" />
        <div
          className="absolute inset-y-1 bg-signal-green/20"
          style={{ left: pos(-IN_TUNE_CENTS), width: `${2 * IN_TUNE_CENTS}%` }}
        />
        {[-50, -25, -10, 0, 10, 25, 50].map((c) => (
          <div
            key={c}
            className={`absolute w-px -translate-x-1/2 ${c === 0 ? "inset-y-0 bg-grid-strong" : "inset-y-3 bg-grid"}`}
            style={{ left: pos(c) }}
          />
        ))}
        {cents !== null && (
          <div
            className={`absolute -inset-y-0.5 w-0.5 -translate-x-1/2 rounded-full ${inTune ? "bg-signal-green" : "bg-phosphor"}`}
            style={{ left: pos(cents) }}
          />
        )}
      </div>
      <div className="tabular relative mt-1 flex justify-between text-xs text-faint">
        <span>−50 cents</span>
        <span className="absolute left-1/2 -translate-x-1/2">0</span>
        <span>+50</span>
      </div>
    </div>
  );
}

function LevelBar({ db }: { db: number | null }) {
  const frac = db === null ? 0 : Math.max(0, Math.min(1, (db + 80) / 80));
  return (
    <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-grid" aria-hidden>
      <div className="h-full rounded-full bg-glass" style={{ width: `${frac * 100}%` }} />
    </div>
  );
}

function draw(el: HTMLCanvasElement | null, frames: LiveFrame[], now: number, centre: { current: number | null }) {
  if (!el) return;
  const rect = el.getBoundingClientRect();
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const W = Math.max(1, Math.round(rect.width * dpr));
  const H = Math.max(1, Math.round(rect.height * dpr));
  if (el.width !== W || el.height !== H) {
    el.width = W;
    el.height = H;
  }
  const ctx = el.getContext("2d");
  if (!ctx) return;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const w = rect.width;
  const h = rect.height;
  ctx.clearRect(0, 0, w, h);
  const plotH = h - LEVEL_H;
  const start = now - SPAN_S;
  const xOf = (t: number) => GUTTER + ((t - start) / SPAN_S) * (w - GUTTER);

  // Centre the trace on the last few seconds of singing, easing so it doesn't jump with every note.
  const recent = frames.filter((f) => f.hz !== null && f.t > now - 4).map((f) => frequencyToMidi(f.hz!));
  if (recent.length) {
    const sorted = [...recent].sort((a, b) => a - b);
    const target = sorted[Math.floor(sorted.length / 2)];
    centre.current = centre.current === null ? target : centre.current + (target - centre.current) * 0.05;
  }
  const mid = centre.current ?? 60;
  const yOf = (m: number) => plotH / 2 - ((m - mid) / RANGE_ST) * (plotH / 2 - 8);

  // Semitone lines; C and G labelled.
  ctx.lineWidth = 1;
  for (let m = Math.ceil(mid - RANGE_ST); m <= Math.floor(mid + RANGE_ST); m++) {
    const y = Math.round(yOf(m)) + 0.5;
    const pc = ((m % 12) + 12) % 12;
    ctx.strokeStyle = pc === 0 ? THEME.gridStrong : THEME.grid;
    ctx.globalAlpha = pc === 0 || pc === 7 ? 1 : 0.35;
    ctx.beginPath();
    ctx.moveTo(GUTTER, y);
    ctx.lineTo(w, y);
    ctx.stroke();
    ctx.globalAlpha = 1;
    if (pc === 0 || pc === 7) label(ctx, midiToName(m), 8, y + 4);
  }

  // The pitch trace: one segment per pair of neighbouring pitched frames, brighter when clearer.
  ctx.lineWidth = 2;
  ctx.lineCap = "round";
  ctx.strokeStyle = THEME.phosphor;
  for (let i = 1; i < frames.length; i++) {
    const a = frames[i - 1];
    const b = frames[i];
    if (a.hz === null || b.hz === null || b.t < start || b.t - a.t > 0.1) continue;
    const ma = frequencyToMidi(a.hz);
    const mb = frequencyToMidi(b.hz);
    if (Math.abs(mb - ma) > 1.5) continue; // a new note, not a glide
    ctx.globalAlpha = 0.35 + 0.65 * Math.max(0, (b.clarity - 0.8) / 0.2);
    ctx.beginPath();
    ctx.moveTo(xOf(a.t), yOf(ma));
    ctx.lineTo(xOf(b.t), yOf(mb));
    ctx.stroke();
  }
  ctx.globalAlpha = 1;

  // The note being held, named at the right edge.
  const steady = steadyPitch(frames, now);
  if (steady) {
    const m = frequencyToMidi(steady);
    const y = yOf(Math.round(m));
    if (y > 6 && y < plotH - 2) {
      ctx.strokeStyle = THEME.phosphor;
      ctx.globalAlpha = 0.4;
      ctx.setLineDash([3, 4]);
      ctx.beginPath();
      ctx.moveTo(GUTTER, Math.round(y) + 0.5);
      ctx.lineTo(w, Math.round(y) + 0.5);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.globalAlpha = 1;
      label(ctx, `${midiToName(Math.round(m))} ${Math.round(midiToFrequency(Math.round(m)))} Hz`, w - 8, y - 6, "right", THEME.phosphor);
    }
  }

  // Level strip: −80 … 0 dBFS.
  const top = plotH + 6;
  const lh = LEVEL_H - 10;
  ctx.strokeStyle = THEME.grid;
  ctx.beginPath();
  ctx.moveTo(GUTTER, Math.round(plotH) + 0.5);
  ctx.lineTo(w, Math.round(plotH) + 0.5);
  ctx.stroke();
  label(ctx, "level", 8, top + lh / 2 + 4);
  ctx.fillStyle = THEME.glass;
  ctx.globalAlpha = 0.55;
  ctx.beginPath();
  ctx.moveTo(xOf(Math.max(start, frames[0]?.t ?? now)), top + lh);
  for (const f of frames) {
    if (f.t < start) continue;
    ctx.lineTo(xOf(f.t), top + lh - Math.max(0, Math.min(1, (f.db + 80) / 80)) * lh);
  }
  ctx.lineTo(xOf(now), top + lh);
  ctx.closePath();
  ctx.fill();
  ctx.globalAlpha = 1;
  const yQuiet = top + lh - ((MIN_DB + 80) / 80) * lh;
  ctx.strokeStyle = THEME.faint;
  ctx.setLineDash([2, 3]);
  ctx.beginPath();
  ctx.moveTo(GUTTER, Math.round(yQuiet) + 0.5);
  ctx.lineTo(w, Math.round(yQuiet) + 0.5);
  ctx.stroke();
  ctx.setLineDash([]);
}
