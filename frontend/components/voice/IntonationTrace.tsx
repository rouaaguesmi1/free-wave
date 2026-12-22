"use client";

import type { F0Track, Pause, Phrase, SpokenWord } from "@/lib/usr";
import { THEME } from "@/lib/colormap";
import { formatTime } from "@/lib/format";
import { semitones } from "@/lib/voice";

import { drawPlayhead, label, useCanvas } from "../visualizations/canvas";

const GUTTER = 56;
const WORD_LANE = 30;
const RANGE_ST = 13; // semitones shown above and below the median
const CONTOUR_TEXT = {
  rising: "rises",
  falling: "falls",
  level: "level",
  unvoiced: "",
} as const;

type Props = {
  track: F0Track | null;
  medianHz: number | null;
  phrases: Phrase[];
  pauses: Pause[];
  words: SpokenWord[];
  activeWord: number;
  view: { start: number; span: number };
  time: number;
  duration: number;
  onSeek: (t: number) => void;
};

/** The melody of speech: pitch in semitones around the speaker's own median, phrase by phrase,
 *  with the transcribed words underneath. */
export function IntonationTrace({
  track,
  medianHz,
  phrases,
  pauses,
  words,
  activeWord,
  view,
  time,
  duration,
  onSeek,
}: Props) {
  const ref = useCanvas(
    (ctx, w, h) => {
      const plotW = w - GUTTER;
      const plotH = h - (words.length ? WORD_LANE : 0);
      const xOf = (t: number) =>
        GUTTER + ((t - view.start) / view.span) * plotW;
      const yOf = (st: number) =>
        plotH / 2 -
        (Math.max(-RANGE_ST, Math.min(RANGE_ST, st)) / RANGE_ST) *
          (plotH / 2 - 10);
      const end = view.start + view.span;

      // Phrases: a quiet band each, and where its last syllable goes.
      for (const p of phrases) {
        if (p.end_s < view.start || p.start_s > end) continue;
        const x1 = Math.max(GUTTER, xOf(p.start_s));
        const x2 = Math.min(w, xOf(p.end_s));
        ctx.fillStyle = THEME.panel;
        ctx.globalAlpha = 0.55;
        ctx.fillRect(x1, 0, Math.max(1, x2 - x1), plotH);
        ctx.globalAlpha = 1;
      }

      // Semitone grid, labelled in Hz around the median.
      ctx.lineWidth = 1;
      for (const st of [-12, -6, 0, 6, 12]) {
        const y = Math.round(yOf(st)) + 0.5;
        ctx.strokeStyle = st === 0 ? THEME.gridStrong : THEME.grid;
        ctx.beginPath();
        ctx.moveTo(GUTTER, y);
        ctx.lineTo(w, y);
        ctx.stroke();
        if (medianHz)
          label(
            ctx,
            `${Math.round(medianHz * 2 ** (st / 12))} Hz`,
            GUTTER - 6,
            y,
            "right",
            st === 0 ? THEME.muted : THEME.faint,
          );
      }
      if (medianHz)
        label(ctx, "median", GUTTER - 6, yOf(0) + 12, "right", THEME.faint);

      // Pauses: marked on the floor of the plot.
      ctx.fillStyle = THEME.grid;
      for (const p of pauses) {
        if (p.end_s < view.start || p.start_s > end) continue;
        ctx.fillRect(
          xOf(p.start_s),
          plotH - 3,
          Math.max(1, xOf(p.end_s) - xOf(p.start_s)),
          3,
        );
      }

      // The pitch trace, broken wherever the voice is unvoiced.
      if (track && medianHz) {
        const rate = track.frame_rate_hz;
        const first = Math.max(0, Math.floor(view.start * rate) - 1);
        const last = Math.min(
          track.values_hz.length - 1,
          Math.ceil(end * rate) + 1,
        );
        ctx.strokeStyle = THEME.phosphor;
        ctx.lineWidth = 2;
        ctx.lineJoin = "round";
        ctx.beginPath();
        let pen = false;
        for (let i = first; i <= last; i++) {
          const v = track.values_hz[i];
          if (v === null || v === undefined || v <= 0) {
            pen = false;
            continue;
          }
          const x = xOf(i / rate);
          const y = yOf(semitones(v, medianHz));
          if (pen) ctx.lineTo(x, y);
          else ctx.moveTo(x, y);
          pen = true;
        }
        ctx.stroke();
      }

      // Phrase endings: an arrow on the direction of the final pitch movement.
      for (const p of phrases) {
        if (
          p.end_s < view.start ||
          p.end_s > end ||
          p.contour === "unvoiced" ||
          p.contour === "level"
        )
          continue;
        const x = xOf(p.end_s) - 4;
        const up = p.contour === "rising";
        const y = up ? 16 : plotH - 16;
        ctx.strokeStyle = up ? THEME.glass : THEME.muted;
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(x - 10, y + (up ? 8 : -8));
        ctx.lineTo(x, y);
        ctx.moveTo(x, y);
        ctx.lineTo(x - 5, y + (up ? 1 : -1));
        ctx.moveTo(x, y);
        ctx.lineTo(x - 1, y + (up ? 5 : -5));
        ctx.stroke();
        label(
          ctx,
          CONTOUR_TEXT[p.contour],
          x - 14,
          y + (up ? 4 : -4),
          "right",
          up ? THEME.glass : THEME.muted,
        );
      }

      // Words, at the time they were said; skipped where they would overlap.
      if (words.length) {
        const y = h - WORD_LANE / 2;
        ctx.fillStyle = THEME.grid;
        ctx.fillRect(GUTTER, plotH, plotW, 1);
        ctx.font = "13px 'Instrument Sans Variable', system-ui, sans-serif";
        let lastRight = -Infinity;
        words.forEach((word, i) => {
          if (word.end_s < view.start || word.start_s > end) return;
          const x = Math.max(GUTTER + 2, xOf(word.start_s));
          const width = ctx.measureText(word.text).width;
          if (x < lastRight + 6 && i !== activeWord) return;
          ctx.globalAlpha =
            i === activeWord ? 1 : 0.35 + 0.55 * word.confidence;
          ctx.fillStyle = i === activeWord ? THEME.glass : THEME.porcelain;
          ctx.textAlign = "left";
          ctx.textBaseline = "middle";
          ctx.fillText(word.text, x, y);
          lastRight = x + width;
        });
        ctx.globalAlpha = 1;
      }

      if (duration > 0 && time >= view.start && time <= end)
        drawPlayhead(ctx, xOf(time), h);
    },
    [
      track,
      medianHz,
      phrases,
      pauses,
      words,
      activeWord,
      view.start,
      view.span,
      time,
      duration,
    ],
  );

  const timeAt = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const f = (e.clientX - r.left - GUTTER) / (r.width - GUTTER);
    return Math.max(0, Math.min(duration, view.start + f * view.span));
  };

  return (
    <div className="scope overflow-hidden">
      <canvas
        ref={ref}
        role="slider"
        tabIndex={0}
        aria-label="Intonation: pitch of the voice over time, around its median, with phrases and words. Click or use the arrow keys to move the playhead."
        aria-valuemin={0}
        aria-valuemax={Math.round(duration)}
        aria-valuenow={Math.round(time)}
        aria-valuetext={formatTime(time)}
        onPointerDown={(e) => onSeek(timeAt(e))}
        onKeyDown={(e) => {
          const step = e.shiftKey ? 5 : 1;
          if (e.key === "ArrowRight") onSeek(Math.min(duration, time + step));
          if (e.key === "ArrowLeft") onSeek(Math.max(0, time - step));
        }}
        className="block h-[300px] w-full cursor-pointer"
      />
    </div>
  );
}
