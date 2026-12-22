"use client";

import type { Formants, VowelPoint } from "@/lib/usr";
import { THEME } from "@/lib/colormap";
import { VOWEL_REFERENCES } from "@/lib/voice";

import { label, useCanvas } from "../visualizations/canvas";

// The phonetician's layout: front vowels on the left (high F2), open vowels at the bottom (high F1).
const F2_MAX = 3000;
const F2_MIN = 600;
const F1_MIN = 200;
const F1_MAX = 1000;
const PAD = { l: 58, r: 16, t: 18, b: 34 };

/** F1 against F2 for the voice's clear vowel frames, over reference vowel positions. */
export function VowelChart({
  points,
  formants,
  current,
}: {
  points: VowelPoint[];
  formants: Formants | null;
  current: VowelPoint | null;
}) {
  const ref = useCanvas(
    (ctx, w, h) => {
      const pw = w - PAD.l - PAD.r;
      const ph = h - PAD.t - PAD.b;
      const xOf = (f2: number) =>
        PAD.l +
        ((F2_MAX - Math.max(F2_MIN, Math.min(F2_MAX, f2))) /
          (F2_MAX - F2_MIN)) *
          pw;
      const yOf = (f1: number) =>
        PAD.t +
        ((Math.max(F1_MIN, Math.min(F1_MAX, f1)) - F1_MIN) /
          (F1_MAX - F1_MIN)) *
          ph;

      ctx.lineWidth = 1;
      ctx.strokeStyle = THEME.grid;
      ctx.beginPath();
      for (let f2 = 1000; f2 <= 3000; f2 += 500) {
        ctx.moveTo(Math.round(xOf(f2)) + 0.5, PAD.t);
        ctx.lineTo(Math.round(xOf(f2)) + 0.5, PAD.t + ph);
      }
      for (let f1 = 200; f1 <= 1000; f1 += 200) {
        ctx.moveTo(PAD.l, Math.round(yOf(f1)) + 0.5);
        ctx.lineTo(PAD.l + pw, Math.round(yOf(f1)) + 0.5);
      }
      ctx.stroke();
      for (let f2 = 1000; f2 <= 3000; f2 += 500)
        label(ctx, `${f2}`, xOf(f2), PAD.t + ph + 12, "center");
      for (let f1 = 200; f1 <= 1000; f1 += 200)
        label(ctx, `${f1}`, PAD.l - 6, yOf(f1), "right");
      label(
        ctx,
        "F2 (Hz): front of the mouth ←  → back",
        PAD.l + pw / 2,
        h - 8,
        "center",
        THEME.muted,
      );
      ctx.save();
      ctx.translate(12, PAD.t + ph / 2);
      ctx.rotate(-Math.PI / 2);
      label(ctx, "F1 (Hz): close ↑  ↓ open", 0, 0, "center", THEME.muted);
      ctx.restore();

      // This voice: every sampled vowel frame, then the median.
      ctx.fillStyle = THEME.phosphor;
      ctx.globalAlpha = points.length > 200 ? 0.22 : 0.4;
      for (const p of points) {
        ctx.beginPath();
        ctx.arc(xOf(p.f2_hz), yOf(p.f1_hz), 2.2, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;

      for (const v of VOWEL_REFERENCES) {
        const x = xOf(v.f2);
        const y = yOf(v.f1);
        ctx.font = "italic 17px 'Instrument Serif', Georgia, serif";
        ctx.fillStyle = THEME.porcelain;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(v.ipa, x, y);
        label(ctx, v.word, x, y + 13, "center");
      }

      if (formants) {
        ctx.strokeStyle = THEME.phosphor;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(xOf(formants.f2_hz), yOf(formants.f1_hz), 7, 0, Math.PI * 2);
        ctx.stroke();
      }
      if (current) {
        ctx.fillStyle = THEME.glass;
        ctx.beginPath();
        ctx.arc(xOf(current.f2_hz), yOf(current.f1_hz), 5, 0, Math.PI * 2);
        ctx.fill();
      }
    },
    [points, formants, current],
  );
  return (
    <div className="scope overflow-hidden">
      <canvas
        ref={ref}
        role="img"
        aria-label={
          formants
            ? `Vowel chart: ${points.length} vowel frames; median F1 ${Math.round(formants.f1_hz)} Hz, F2 ${Math.round(formants.f2_hz)} Hz, shown over reference vowels.`
            : "Vowel chart: no clear vowels were measured in this recording."
        }
        className="block aspect-[4/3] w-full"
      />
    </div>
  );
}
