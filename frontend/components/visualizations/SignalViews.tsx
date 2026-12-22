"use client";

import { useMemo } from "react";

import type { Spectrogram, Spectrum, Waveform } from "@/lib/api";
import { INFERNO, THEME } from "@/lib/colormap";
import { formatHz, formatTime } from "@/lib/format";

import { drawGraticule, drawPlayhead, FREQ_TICKS, label, labelledTicks, logX, seekFromEvent, useCanvas } from "./canvas";

type Seekable = { time: number; duration: number; onSeek?: (t: number) => void };

function seekKeys(e: React.KeyboardEvent, time: number, duration: number, onSeek?: (t: number) => void) {
  if (!onSeek) return;
  const step = e.shiftKey ? 5 : 1;
  if (e.key === "ArrowRight") onSeek(Math.min(duration, time + step));
  if (e.key === "ArrowLeft") onSeek(Math.max(0, time - step));
}

/** Min/max envelope (phosphor) with RMS core and a seekable playhead. */
export function WaveformView({ wave, time, duration, onSeek, height = 200 }: Seekable & { wave: Waveform; height?: number }) {
  const ref = useCanvas(
    (ctx, w, h) => {
      drawGraticule(ctx, w, h, 16, 4);
      const n = wave.points;
      const mid = h / 2;
      const amp = h / 2 - 6;
      ctx.fillStyle = "rgba(244,184,96,0.32)"; // peak envelope, dimmer than the RMS core
      for (let i = 0; i < n; i++) {
        const x = (i / n) * w;
        const y1 = mid - wave.max[i] * amp;
        const y2 = mid - wave.min[i] * amp;
        ctx.fillRect(x, y1, Math.max(1, w / n), Math.max(1, y2 - y1));
      }
      ctx.fillStyle = THEME.phosphor;
      for (let i = 0; i < n; i++) {
        const x = (i / n) * w;
        const r = wave.rms[i] * amp;
        ctx.fillRect(x, mid - r, Math.max(1, w / n), 2 * r);
      }
      if (duration > 0) drawPlayhead(ctx, (time / duration) * w, h);
    },
    [wave, time, duration],
  );
  return (
    <div className="scope overflow-hidden">
      <canvas
        ref={ref}
        role="slider"
        tabIndex={0}
        aria-label="Waveform. Click or use arrow keys to move the playhead."
        aria-valuemin={0}
        aria-valuemax={Math.round(duration)}
        aria-valuenow={Math.round(time)}
        aria-valuetext={formatTime(time)}
        onPointerDown={(e) => onSeek?.(seekFromEvent(e, duration))}
        onKeyDown={(e) => seekKeys(e, time, duration, onSeek)}
        className="block w-full cursor-pointer"
        style={{ height }}
      />
    </div>
  );
}

/** STFT magnitude through the inferno ramp; frequency axis on the left. */
export function SpectrogramView({ spec, time, duration, onSeek, height = 260 }: Seekable & { spec: Spectrogram; height?: number }) {
  const image = useMemo(() => {
    const bytes = Uint8Array.from(atob(spec.data), (c) => c.charCodeAt(0));
    const canvas = document.createElement("canvas");
    canvas.width = spec.n_time;
    canvas.height = spec.n_freq;
    const ctx = canvas.getContext("2d")!;
    const img = ctx.createImageData(spec.n_time, spec.n_freq);
    for (let f = 0; f < spec.n_freq; f++) {
      const row = spec.n_freq - 1 - f; // low frequencies at the bottom
      for (let t = 0; t < spec.n_time; t++) {
        const v = bytes[f * spec.n_time + t];
        const o = (row * spec.n_time + t) * 4;
        img.data[o] = INFERNO[v * 3];
        img.data[o + 1] = INFERNO[v * 3 + 1];
        img.data[o + 2] = INFERNO[v * 3 + 2];
        img.data[o + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    return canvas;
  }, [spec]);

  const ref = useCanvas(
    (ctx, w, h) => {
      ctx.imageSmoothingEnabled = true;
      ctx.drawImage(image, 0, 0, w, h);
      const fr = spec.frequencies_hz;
      for (const f of FREQ_TICKS) {
        if (f < fr[0] || f > fr[fr.length - 1]) continue;
        const pos =
          spec.scale === "log"
            ? Math.log(f / fr[0]) / Math.log(fr[fr.length - 1] / fr[0])
            : (f - fr[0]) / (fr[fr.length - 1] - fr[0]);
        const y = h - pos * h;
        ctx.fillStyle = "rgba(14,19,34,0.7)";
        ctx.fillRect(0, y - 8, 52, 16);
        label(ctx, formatHz(f), 6, y, "left", THEME.muted);
      }
      if (duration > 0) drawPlayhead(ctx, (time / duration) * w, h);
    },
    [image, time, duration],
  );
  return (
    <div className="scope overflow-hidden">
      <canvas
        ref={ref}
        role="slider"
        tabIndex={0}
        aria-label="Spectrogram: frequency over time. Click or use arrow keys to move the playhead."
        aria-valuemin={0}
        aria-valuemax={Math.round(duration)}
        aria-valuenow={Math.round(time)}
        aria-valuetext={formatTime(time)}
        onPointerDown={(e) => onSeek?.(seekFromEvent(e, duration))}
        onKeyDown={(e) => seekKeys(e, time, duration, onSeek)}
        className="block w-full cursor-pointer"
        style={{ height }}
      />
    </div>
  );
}

/** Magnitude spectrum on a log-frequency axis. Optional live trace (Float32 dB from an AnalyserNode). */
export function SpectrumView({
  spectrum,
  live,
  liveRate,
  height = 220,
  dbFloor = -90,
}: {
  spectrum?: Spectrum | null;
  live?: Float32Array | null;
  liveRate?: number;
  height?: number;
  dbFloor?: number;
}) {
  const ref = useCanvas(
    (ctx, w, h) => {
      const fMax = spectrum ? spectrum.frequencies_hz[spectrum.frequencies_hz.length - 1] : (liveRate ?? 44100) / 2;
      // grid: decades vertical, 10 dB horizontal
      ctx.strokeStyle = THEME.grid;
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (const f of FREQ_TICKS) {
        if (f > fMax) continue;
        const x = Math.round(logX(f, w, 20, fMax)) + 0.5;
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h - 18);
      }
      for (let db = 0; db >= dbFloor; db -= 10) {
        const y = Math.round(((db / dbFloor) * (h - 18))) + 0.5;
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
      }
      ctx.stroke();
      for (const f of labelledTicks(w, fMax)) label(ctx, formatHz(f), logX(f, w, 20, fMax), h - 8, "center");
      for (let db = -20; db > dbFloor; db -= 20) label(ctx, `${db} dB`, 4, (db / dbFloor) * (h - 18) - 7);
      const yOf = (db: number) => Math.min(h - 18, (Math.max(db, dbFloor) / dbFloor) * (h - 18));

      if (spectrum) {
        ctx.beginPath();
        spectrum.frequencies_hz.forEach((f, i) => {
          const x = logX(f, w, 20, fMax);
          const y = yOf(spectrum.magnitudes_db[i]);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.strokeStyle = THEME.phosphor;
        ctx.lineWidth = 1.5;
        ctx.stroke();
        // Label the strongest peaks with their note; skip a label that would collide with a stronger one.
        const placed: number[] = [];
        const top = [...spectrum.peaks].sort((a, b) => b.magnitude_db - a.magnitude_db).slice(0, 8);
        for (const p of top) {
          const x = logX(p.frequency_hz, w, 20, fMax);
          const y = yOf(p.magnitude_db);
          ctx.fillStyle = THEME.phosphor;
          ctx.beginPath();
          ctx.arc(x, y, 2.5, 0, Math.PI * 2);
          ctx.fill();
          if (placed.length >= 4 || placed.some((px) => Math.abs(px - x) < 74)) continue;
          placed.push(x);
          label(ctx, p.note ?? formatHz(p.frequency_hz), x, Math.max(10, y - 12), "center", THEME.porcelain);
        }
      }
      if (live && liveRate) {
        ctx.beginPath();
        const binHz = liveRate / 2 / live.length;
        let started = false;
        for (let i = 1; i < live.length; i++) {
          const f = i * binHz;
          if (f < 20) continue;
          const x = logX(f, w, 20, fMax);
          const y = yOf(live[i]);
          if (!started) {
            ctx.moveTo(x, y);
            started = true;
          } else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = THEME.glass;
        ctx.lineWidth = 1.25;
        ctx.stroke();
      }
    },
    [spectrum, live, liveRate, dbFloor],
  );
  return (
    <div className="scope overflow-hidden">
      <canvas ref={ref} className="block w-full" style={{ height }} role="img" aria-label="Frequency spectrum" />
    </div>
  );
}

/** Compact line for a feature time series, with the playhead. */
export function FeatureStrip({
  values,
  frameRate,
  duration,
  time,
  color = THEME.glass,
  height = 48,
  ariaLabel,
}: {
  values: number[];
  frameRate: number;
  duration: number;
  time: number;
  color?: string;
  height?: number;
  ariaLabel: string;
}) {
  const ref = useCanvas(
    (ctx, w, h) => {
      if (!values.length) return;
      const max = Math.max(...values) || 1;
      const min = Math.min(...values);
      ctx.beginPath();
      values.forEach((v, i) => {
        const x = ((i / frameRate) / duration) * w;
        const y = h - 2 - ((v - min) / (max - min || 1)) * (h - 4);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.strokeStyle = color;
      ctx.lineWidth = 1.25;
      ctx.stroke();
      if (duration > 0) {
        ctx.fillStyle = THEME.glass;
        ctx.fillRect((time / duration) * w, 0, 1, h);
      }
    },
    [values, frameRate, duration, time, color],
  );
  return <canvas ref={ref} className="block w-full" style={{ height }} role="img" aria-label={ariaLabel} />;
}
