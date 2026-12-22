"use client";

import { useEffect, useLayoutEffect, useRef, type DependencyList } from "react";

import { THEME } from "@/lib/colormap";

export type Draw = (ctx: CanvasRenderingContext2D, width: number, height: number) => void;

/** Canvas sized to its CSS box at device-pixel resolution; redraws on resize and when deps change. */
export function useCanvas(draw: Draw, deps: DependencyList) {
  const ref = useRef<HTMLCanvasElement | null>(null);
  const drawRef = useRef(draw);
  useLayoutEffect(() => {
    drawRef.current = draw;
  });

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const render = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(1, Math.round(rect.width * dpr));
      const h = Math.max(1, Math.round(rect.height * dpr));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, rect.width, rect.height);
      drawRef.current(ctx, rect.width, rect.height);
    };
    render();
    const ro = new ResizeObserver(render);
    ro.observe(canvas);
    return () => ro.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return ref;
}

/** Oscilloscope graticule: major divisions plus a centre line. */
export function drawGraticule(ctx: CanvasRenderingContext2D, w: number, h: number, divX = 10, divY = 8) {
  ctx.lineWidth = 1;
  ctx.strokeStyle = THEME.grid;
  ctx.beginPath();
  for (let i = 1; i < divX; i++) {
    const x = Math.round((i * w) / divX) + 0.5;
    ctx.moveTo(x, 0);
    ctx.lineTo(x, h);
  }
  for (let j = 1; j < divY; j++) {
    const y = Math.round((j * h) / divY) + 0.5;
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
  }
  ctx.stroke();
  ctx.strokeStyle = THEME.gridStrong;
  ctx.beginPath();
  ctx.moveTo(0, Math.round(h / 2) + 0.5);
  ctx.lineTo(w, Math.round(h / 2) + 0.5);
  ctx.stroke();
}

export function drawPlayhead(ctx: CanvasRenderingContext2D, x: number, h: number) {
  ctx.strokeStyle = THEME.glass;
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(x, 0);
  ctx.lineTo(x, h);
  ctx.stroke();
}

export function label(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, align: CanvasTextAlign = "left", color: string = THEME.faint) {
  ctx.font = "11px 'Instrument Sans Variable', system-ui, sans-serif";
  ctx.fillStyle = color;
  ctx.textAlign = align;
  ctx.textBaseline = "middle";
  ctx.fillText(text, x, y);
}

/** Map a frequency to x on a log axis between fMin and fMax. */
export function logX(f: number, w: number, fMin = 20, fMax = 11025): number {
  return (Math.log(Math.max(f, fMin) / fMin) / Math.log(fMax / fMin)) * w;
}

export const FREQ_TICKS = [50, 100, 200, 500, 1000, 2000, 5000, 10000];

/** The frequency ticks that can be labelled without colliding at this width (≥ 52 px apart). */
export function labelledTicks(w: number, fMax: number, fMin = 20): number[] {
  const out: number[] = [];
  let lastX = -Infinity;
  for (const f of FREQ_TICKS) {
    if (f > fMax || f < fMin) continue;
    const x = logX(f, w, fMin, fMax);
    if (x - lastX >= 52 && x <= w - 20) {
      out.push(f);
      lastX = x;
    }
  }
  return out;
}

export function seekFromEvent(e: React.PointerEvent | React.MouseEvent, duration: number): number {
  const rect = (e.currentTarget as HTMLElement).getBoundingClientRect();
  return ((e.clientX - rect.left) / rect.width) * duration;
}
