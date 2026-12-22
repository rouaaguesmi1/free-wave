"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";

import { THEME } from "@/lib/colormap";
import { frequencyToNote } from "@/lib/music";
import { audioContext, periodicWave } from "@/lib/synth";

import { drawGraticule } from "./canvas";

const F_MIN = 55;
const F_MAX = 880;

/** The dashboard's one bold element: a live trace you play with the pointer.
 *  x → frequency (log), y → harmonic richness (sine at the bottom, sawtooth-like at the top). */
export function HeroScope() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [freq, setFreq] = useState(220);
  const [rich, setRich] = useState(0.35);
  const [sounding, setSounding] = useState(false);
  const voice = useRef<{ osc: OscillatorNode; gain: GainNode } | null>(null);
  const state = useRef({ freq, rich });
  useLayoutEffect(() => {
    state.current = { freq, rich };
  });

  const harmonics = (r: number): [number, number][] =>
    Array.from({ length: 16 }, (_, i) => [i === 0 ? 1 : (r ** 1.5 / (i + 1)) * 1.2, 0] as [number, number]);

  useEffect(() => {
    const el = canvas.current!;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    let phase = 0;
    const draw = () => {
      const rect = el.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      if (el.width !== Math.round(rect.width * dpr)) {
        el.width = Math.round(rect.width * dpr);
        el.height = Math.round(rect.height * dpr);
      }
      const ctx = el.getContext("2d")!;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const w = rect.width;
      const h = rect.height;
      ctx.clearRect(0, 0, w, h);
      drawGraticule(ctx, w, h, 12, 6);
      const { freq: f, rich: r } = state.current;
      const hs = harmonics(r);
      const norm = hs.reduce((a, [x]) => a + x, 0);
      const cycles = 2 + (f - F_MIN) / 80; // more cycles on screen for higher pitches
      ctx.beginPath();
      for (let x = 0; x <= w; x += 1) {
        const t = (x / w) * cycles * 2 * Math.PI + phase;
        let v = 0;
        for (let k = 0; k < hs.length; k++) v += hs[k][0] * Math.sin((k + 1) * t);
        const y = h / 2 - (v / norm) * (h * 0.36) * 1.6;
        if (x === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = THEME.phosphor;
      ctx.lineWidth = 2;
      ctx.stroke();
      if (!reduced) {
        phase += 0.02 + f / 9000;
        raf = requestAnimationFrame(draw);
      }
    };
    draw();
    const ro = new ResizeObserver(() => reduced && draw());
    ro.observe(el);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
    };
  }, []);

  useEffect(() => {
    const v = voice.current;
    if (!v) return;
    const ctx = audioContext();
    v.osc.frequency.setTargetAtTime(freq, ctx.currentTime, 0.03);
    v.osc.setPeriodicWave(periodicWave(ctx, harmonics(rich).map(([a, p]) => [a / 3, p])));
  }, [freq, rich]);

  function stopVoice() {
    const v = voice.current;
    if (!v) return;
    const ctx = audioContext();
    v.gain.gain.setTargetAtTime(0, ctx.currentTime, 0.03);
    v.osc.stop(ctx.currentTime + 0.2);
    voice.current = null;
    setSounding(false);
  }

  function toggle() {
    if (voice.current) return stopVoice();
    const ctx = audioContext();
    const osc = ctx.createOscillator();
    osc.setPeriodicWave(periodicWave(ctx, harmonics(rich).map(([a, p]) => [a / 3, p])));
    osc.frequency.value = freq;
    const gain = ctx.createGain();
    gain.gain.value = 0;
    gain.gain.setTargetAtTime(0.25, ctx.currentTime, 0.03);
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    voice.current = { osc, gain };
    setSounding(true);
  }

  useLayoutEffect(() => () => stopVoice(), []);

  function move(clientX: number, clientY: number) {
    const rect = canvas.current!.getBoundingClientRect();
    const x = Math.min(1, Math.max(0, (clientX - rect.left) / rect.width));
    const y = Math.min(1, Math.max(0, (clientY - rect.top) / rect.height));
    setFreq(Math.round(F_MIN * (F_MAX / F_MIN) ** x * 10) / 10);
    setRich(1 - y);
  }

  const note = frequencyToNote(freq);
  return (
    <figure>
      <div className="scope overflow-hidden">
        <canvas
          ref={canvas}
          className="block h-[260px] w-full cursor-crosshair touch-none md:h-[340px]"
          onPointerMove={(e) => move(e.clientX, e.clientY)}
          onPointerDown={(e) => {
            move(e.clientX, e.clientY);
            toggle();
          }}
          role="button"
          tabIndex={0}
          aria-pressed={sounding}
          aria-label={`Playable wave at ${freq} hertz. Press Enter to ${sounding ? "stop" : "hear"} it; arrow keys change pitch and timbre.`}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              toggle();
            }
            if (e.key === "ArrowRight") setFreq((f) => Math.min(F_MAX, Math.round(f * 2 ** (1 / 12) * 10) / 10));
            if (e.key === "ArrowLeft") setFreq((f) => Math.max(F_MIN, Math.round(f / 2 ** (1 / 12) * 10) / 10));
            if (e.key === "ArrowUp") setRich((r) => Math.min(1, r + 0.1));
            if (e.key === "ArrowDown") setRich((r) => Math.max(0, r - 0.1));
          }}
        />
      </div>
      <figcaption className="tabular mt-3 flex flex-wrap justify-between gap-x-6 gap-y-1 text-sm text-muted">
        <span>
          <span className="text-porcelain">{freq.toFixed(1)} Hz</span>, {note?.name}
          {note && Math.abs(note.cents) >= 1 ? ` ${note.cents > 0 ? "+" : ""}${note.cents.toFixed(0)} cents` : ""}, harmonics {Math.round(rich * 100)}%
        </span>
        <span>{sounding ? "Click again to stop." : "Move across the screen, click to listen."}</span>
      </figcaption>
    </figure>
  );
}
