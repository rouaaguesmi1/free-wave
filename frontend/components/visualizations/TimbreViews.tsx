"use client";

import type { Envelope } from "@/lib/usr";
import { THEME } from "@/lib/colormap";

import { label, useCanvas } from "./canvas";

/** Harmonic fingerprint: one bar per harmonic, height = level relative to the fundamental. */
export function HarmonicBars({ levels, height = 180 }: { levels: number[]; height?: number }) {
  const ref = useCanvas(
    (ctx, w, h) => {
      const floor = -60;
      const plotH = h - 20;
      ctx.strokeStyle = THEME.grid;
      ctx.lineWidth = 1;
      for (let db = 0; db >= floor; db -= 20) {
        const y = Math.round((db / floor) * plotH) + 0.5;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
        if (db < 0) label(ctx, `${db} dB`, w - 4, y - 7, "right");
      }
      const n = Math.max(levels.length, 1);
      const slot = w / n;
      levels.forEach((db, i) => {
        const v = Math.max(0, 1 - Math.max(db, floor) / floor);
        const bh = v * plotH;
        ctx.fillStyle = i === 0 ? THEME.phosphor : THEME.glass;
        ctx.fillRect(i * slot + slot * 0.25, plotH - bh, slot * 0.5, bh);
        label(ctx, String(i + 1), i * slot + slot / 2, h - 8, "center");
      });
    },
    [levels],
  );
  return <canvas ref={ref} className="block w-full" style={{ height }} role="img" aria-label={`Harmonic levels: ${levels.map((l, i) => `harmonic ${i + 1} ${l.toFixed(0)} dB`).join(", ")}`} />;
}

/** ADSR envelope drawn to time scale (release shown dashed when it could not be measured). */
export function EnvelopeShape({ env, height = 180 }: { env: Envelope; height?: number }) {
  const ref = useCanvas(
    (ctx, w, h) => {
      const hold = Math.max(0.15, env.attack_s + env.decay_s);
      const release = env.release_s ?? 0.3;
      const total = env.attack_s + env.decay_s + hold + release;
      const x = (t: number) => (t / total) * (w - 8) + 4;
      const y = (v: number) => h - 22 - v * (h - 36);
      const pts: [number, number][] = [
        [0, 0],
        [env.attack_s, 1],
        [env.attack_s + env.decay_s, env.sustain_level],
        [env.attack_s + env.decay_s + hold, env.sustain_level],
      ];
      ctx.strokeStyle = THEME.phosphor;
      ctx.lineWidth = 2;
      ctx.beginPath();
      pts.forEach(([t, v], i) => (i ? ctx.lineTo(x(t), y(v)) : ctx.moveTo(x(t), y(v))));
      ctx.stroke();
      ctx.beginPath();
      ctx.setLineDash(env.release_s == null ? [4, 4] : []);
      ctx.moveTo(x(pts[3][0]), y(env.sustain_level));
      ctx.lineTo(x(total), y(0));
      ctx.stroke();
      ctx.setLineDash([]);
      const marks: [string, number][] = [
        ["Attack", env.attack_s / 2],
        ["Decay", env.attack_s + env.decay_s / 2],
        ["Sustain", env.attack_s + env.decay_s + hold / 2],
        ["Release", total - release / 2],
      ];
      marks.forEach(([name, t]) => label(ctx, name, x(t), h - 8, "center"));
      ctx.fillStyle = THEME.grid;
      ctx.fillRect(0, h - 22, w, 1);
    },
    [env],
  );
  return (
    <canvas
      ref={ref}
      className="block w-full"
      style={{ height }}
      role="img"
      aria-label={`Envelope: attack ${(env.attack_s * 1000).toFixed(0)} ms, decay ${(env.decay_s * 1000).toFixed(0)} ms, sustain ${Math.round(env.sustain_level * 100)}%, release ${env.release_s == null ? "not measurable" : `${(env.release_s * 1000).toFixed(0)} ms`}`}
    />
  );
}
