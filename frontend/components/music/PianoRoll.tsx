"use client";

import type { ChordEvent, NoteEvent } from "@/lib/usr";
import { THEME } from "@/lib/colormap";
import { formatTime } from "@/lib/format";
import { ROLL_WINDOW_S as WINDOW_S, isBlackKey, midiToName, rollView as viewOf } from "@/lib/music";

import { drawPlayhead, label, useCanvas } from "../visualizations/canvas";

const GUTTER = 40;
const CHORD_LANE = 26;

export type NoteEdit = { type: "transpose"; semitones: number } | { type: "delete" };

/** Pitch range and row geometry shared by drawing and hit-testing. */
function grid(notes: NoteEvent[], hasChords: boolean, h: number) {
  const lo = notes.length ? Math.min(...notes.map((n) => n.midi)) - 2 : 57;
  const hi = notes.length ? Math.max(...notes.map((n) => n.midi)) + 2 : 72;
  const top = hasChords ? CHORD_LANE : 0;
  return { lo, hi, top, rowH: (h - top) / (hi - lo + 1) };
}

/** Notes as bars on a pitch × time grid, with a chord lane above and beat ticks (bar lines stronger).
 *  Melody bars are phosphor, accompaniment (chords, bass) muted; opacity encodes confidence;
 *  sounding notes light up in glass.
 *  With `onSelect`/`onEdit` it becomes an editor: click a note, then ↑/↓ or Delete. */
export function PianoRoll({
  notes,
  chords = [],
  beats = [],
  downbeats = [],
  duration,
  time,
  onSeek,
  height = 320,
  selected = null,
  onSelect,
  onEdit,
}: {
  notes: NoteEvent[];
  chords?: ChordEvent[];
  beats?: number[];
  /** Beats that start a bar, drawn as bar lines. */
  downbeats?: number[];
  duration: number;
  time: number;
  onSeek?: (t: number) => void;
  height?: number;
  selected?: number | null;
  onSelect?: (index: number | null) => void;
  onEdit?: (edit: NoteEdit) => void;
}) {
  const view = viewOf(duration, time);
  const end = view.start + view.span;
  const inView = (a: number, b: number) => b > view.start && a < end;
  // Indices into `notes` of the notes on show (selection and edits keep using the full list).
  const shown = notes.flatMap((n, i) => (inView(n.start_s, n.end_s) ? [i] : []));
  const shownNotes = shown.map((i) => notes[i]);

  const ref = useCanvas(
    (ctx, w, h) => {
      const { lo, hi, top, rowH } = grid(shownNotes.length ? shownNotes : notes, chords.length > 0, h);
      const rows = hi - lo + 1;
      const plotW = w - GUTTER;
      const xOf = (t: number) => GUTTER + ((t - view.start) / view.span) * plotW;

      // key rows: darker stripes for black keys, labels at each C
      for (let m = lo; m <= hi; m++) {
        const y = top + (hi - m) * rowH;
        if (isBlackKey(m)) {
          ctx.fillStyle = "rgba(44,53,82,0.35)";
          ctx.fillRect(GUTTER, y, plotW, rowH);
        }
        if (m % 12 === 0 || rows <= 14) label(ctx, midiToName(m), 4, y + rowH / 2, "left", m % 12 === 0 ? THEME.muted : THEME.faint);
        if (m % 12 === 0) {
          ctx.fillStyle = THEME.grid;
          ctx.fillRect(GUTTER, y + rowH - 1, plotW, 1);
        }
      }
      // beats
      ctx.fillStyle = THEME.grid;
      beats.forEach((b) => b >= view.start && b <= end && ctx.fillRect(Math.round(xOf(b)), top, 1, h - top));
      ctx.fillStyle = THEME.faint;
      downbeats.forEach((b) => b >= view.start && b <= end && ctx.fillRect(Math.round(xOf(b)), top, 1, h - top));

      // chords lane
      if (chords.length) {
        for (const c of chords) {
          if (c.label === "N" || !inView(c.start_s, c.end_s)) continue;
          const x1 = Math.max(GUTTER, xOf(c.start_s));
          const x2 = Math.min(w, xOf(c.end_s));
          ctx.fillStyle = THEME.panel;
          ctx.fillRect(x1 + 1, 3, Math.max(1, x2 - x1 - 2), CHORD_LANE - 6);
          ctx.save();
          ctx.beginPath();
          ctx.rect(x1 + 1, 0, Math.max(1, x2 - x1 - 2), CHORD_LANE);
          ctx.clip();
          label(ctx, c.label, x1 + 6, CHORD_LANE / 2, "left", time >= c.start_s && time < c.end_s ? THEME.glass : THEME.porcelain);
          ctx.restore();
        }
      }

      // notes
      shown.forEach((i) => {
        const n = notes[i];
        const x1 = Math.max(GUTTER, xOf(n.start_s));
        const x2 = Math.min(w, xOf(n.end_s));
        const y = top + (hi - n.midi) * rowH;
        const sounding = time >= n.start_s && time < n.end_s;
        ctx.globalAlpha = 0.35 + 0.65 * n.confidence;
        ctx.fillStyle = sounding ? THEME.glass : n.voice === "accompaniment" ? THEME.muted : THEME.phosphor;
        ctx.beginPath();
        ctx.roundRect(x1, y + 1, Math.max(2, x2 - x1 - 1), Math.max(2, rowH - 2), 2);
        ctx.fill();
        ctx.globalAlpha = 1;
        if (i === selected) {
          ctx.strokeStyle = THEME.porcelain;
          ctx.lineWidth = 2;
          ctx.stroke();
        }
        if (x2 - x1 > 28 && rowH >= 11) label(ctx, n.name, x1 + 4, y + rowH / 2, "left", THEME.ink);
      });
      if (duration > 0) drawPlayhead(ctx, xOf(time), h);
    },
    [notes, chords, beats, downbeats, duration, time, selected, view.start, view.span],
  );

  const editable = !!onSelect;
  const current = selected !== null ? notes[selected] : undefined;

  function hit(e: React.PointerEvent<HTMLCanvasElement>): number | null {
    const rect = e.currentTarget.getBoundingClientRect();
    const { hi, top, rowH } = grid(shownNotes.length ? shownNotes : notes, chords.length > 0, rect.height);
    const t = timeAt(e);
    const midi = Math.round(hi - (e.clientY - rect.top - top - rowH / 2) / rowH);
    const i = shown.find((k) => notes[k].midi === midi && t >= notes[k].start_s && t <= notes[k].end_s);
    return i ?? null;
  }

  function timeAt(e: React.PointerEvent<HTMLCanvasElement>): number {
    const rect = e.currentTarget.getBoundingClientRect();
    return view.start + ((e.clientX - rect.left - GUTTER) / (rect.width - GUTTER)) * view.span;
  }

  return (
    <div>
      <div className="scope overflow-hidden">
        <canvas
          ref={ref}
          role={editable ? "application" : "slider"}
          aria-roledescription={editable ? "piano roll editor" : undefined}
          tabIndex={0}
          aria-label={
            editable
              ? `Piano roll with ${notes.length} notes. ${current ? `Selected ${current.name}${current.voice === "accompaniment" ? " (accompaniment)" : ""} at ${formatTime(current.start_s)}.` : "Click a note to select it."} Left and right arrows move the playhead.`
              : `Piano roll with ${notes.length} notes. Click to move the playhead.`
          }
          aria-valuemin={editable ? undefined : 0}
          aria-valuemax={editable ? undefined : Math.round(duration)}
          aria-valuenow={editable ? undefined : Math.round(time)}
          aria-valuetext={editable ? undefined : formatTime(time)}
          onPointerDown={(e) => {
            const index = editable ? hit(e) : null;
            if (editable) onSelect?.(index);
            if (onSeek) onSeek(Math.max(0, index !== null ? notes[index].start_s : timeAt(e)));
          }}
          onKeyDown={(e) => {
            if (editable && selected !== null && onEdit) {
              if (e.key === "ArrowUp" || e.key === "ArrowDown") {
                e.preventDefault();
                onEdit({ type: "transpose", semitones: (e.key === "ArrowUp" ? 1 : -1) * (e.shiftKey ? 12 : 1) });
                return;
              }
              if (e.key === "Delete" || e.key === "Backspace") {
                e.preventDefault();
                onEdit({ type: "delete" });
                return;
              }
              if (e.key === "Escape") {
                onSelect?.(null);
                return;
              }
            }
            if (!onSeek) return;
            if (e.key === "ArrowRight") onSeek(Math.min(duration, time + 1));
            if (e.key === "ArrowLeft") onSeek(Math.max(0, time - 1));
          }}
          className="block w-full cursor-pointer"
          style={{ height }}
        />
      </div>
      {view.span < duration && (
        <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-muted">
          <span className="tabular">
            Showing {formatTime(view.start)}–{formatTime(Math.min(duration, end))} of {formatTime(duration)}
          </span>
          {onSeek && (
            <>
              <button className="text-phosphor underline-offset-4 hover:underline disabled:text-faint disabled:no-underline" disabled={view.start <= 0} onClick={() => onSeek(Math.max(0, view.start - WINDOW_S))}>
                Earlier
              </button>
              <button className="text-phosphor underline-offset-4 hover:underline disabled:text-faint disabled:no-underline" disabled={end >= duration} onClick={() => onSeek(Math.min(duration, view.start + WINDOW_S))}>
                Later
              </button>
            </>
          )}
        </div>
      )}
      {editable && (
        <p className="mt-2 min-h-5 text-xs text-muted" aria-live="polite">
          {current
            ? `Selected ${current.name}${current.voice === "accompaniment" ? " (accompaniment)" : ""} at ${formatTime(current.start_s)}. Up and down arrows transpose it (hold Shift for an octave), Delete removes it, Esc deselects.`
            : "Click a note to correct it."}
        </p>
      )}
    </div>
  );
}
