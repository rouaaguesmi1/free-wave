"use client";

import { Pause, Play } from "lucide-react";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";

import { Notice } from "@/components/interface/ui";
import { api } from "@/lib/api";
import { THEME, TRACE_COLORS } from "@/lib/colormap";
import { formatTime } from "@/lib/format";
import { audioContext } from "@/lib/synth";
import type { Stem } from "@/lib/usr";

import { drawPlayhead, useCanvas } from "../visualizations/canvas";

type Channel = { gain: number; muted: boolean; solo: boolean };

/** Plays every stem from decoded buffers on one clock, so they stay sample-locked. */
export function StemMixer({ stems }: { stems: Stem[] }) {
  const [loaded, setBuffers] = useState<{ stems: Stem[]; buffers: AudioBuffer[] } | null>(null);
  const buffers = loaded?.stems === stems ? loaded.buffers : null;
  const [error, setError] = useState<string | null>(null);
  const [channels, setChannels] = useState<Channel[]>(() => stems.map(() => ({ gain: 0.8, muted: false, solo: false })));
  const [mixFor, setMixFor] = useState(stems);
  if (mixFor !== stems) {
    // New separation: fresh faders (adjusting state during render, not in an effect).
    setMixFor(stems);
    setChannels(stems.map(() => ({ gain: 0.8, muted: false, solo: false })));
  }
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const nodes = useRef<{ sources: AudioBufferSourceNode[]; gains: GainNode[]; startedAt: number; offset: number } | null>(null);

  useEffect(() => {
    let cancelled = false;
    // Decoding needs no running context; the live one is only created when someone presses play.
    const decoder = new OfflineAudioContext(1, 1, 44100);
    Promise.all(stems.map((s) => fetch(api.stemUrl(s.url)).then((r) => r.arrayBuffer()).then((b) => decoder.decodeAudioData(b))))
      .then((b) => !cancelled && setBuffers({ stems, buffers: b }))
      .catch(() => !cancelled && setError("The stems could not be loaded. Run the separation again."));
    return () => {
      cancelled = true;
    };
  }, [stems]);

  const effective = (i: number, ch: Channel[]) => {
    const anySolo = ch.some((c) => c.solo);
    const c = ch[i];
    return (anySolo ? c.solo : !c.muted) ? c.gain : 0;
  };

  useEffect(() => {
    const n = nodes.current;
    if (!n) return;
    const ctx = audioContext();
    n.gains.forEach((g, i) => g.gain.setTargetAtTime(effective(i, channels), ctx.currentTime, 0.02));
  }, [channels]);

  function stop(keepTime = true) {
    const n = nodes.current;
    if (!n) return;
    const ctx = audioContext();
    n.sources.forEach((s) => {
      try {
        s.stop();
      } catch {
        /* already ended */
      }
    });
    if (keepTime) setTime(n.offset + ctx.currentTime - n.startedAt);
    nodes.current = null;
    setPlaying(false);
  }

  function play(from = time) {
    if (!buffers) return;
    const ctx = audioContext();
    const t0 = ctx.currentTime + 0.05;
    const offset = from >= buffers[0].duration ? 0 : from;
    const gains = buffers.map((_, i) => {
      const g = ctx.createGain();
      g.gain.value = effective(i, channels);
      g.connect(ctx.destination);
      return g;
    });
    const sources = buffers.map((b, i) => {
      const s = ctx.createBufferSource();
      s.buffer = b;
      s.connect(gains[i]);
      s.start(t0, offset);
      return s;
    });
    sources[0].onended = () => {
      if (nodes.current?.sources === sources) {
        nodes.current = null;
        setPlaying(false);
        setTime(0);
      }
    };
    nodes.current = { sources, gains, startedAt: t0, offset };
    setPlaying(true);
  }

  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    const tick = () => {
      const n = nodes.current;
      if (n) setTime(Math.max(0, n.offset + audioContext().currentTime - n.startedAt));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing]);

  useLayoutEffect(() => () => stop(false), []);

  function seek(t: number) {
    const to = Math.max(0, Math.min(t, duration));
    if (nodes.current) {
      stop(false);
      play(to);
    }
    setTime(to);
  }

  const set = (i: number, patch: Partial<Channel>) => setChannels((ch) => ch.map((c, j) => (j === i ? { ...c, ...patch } : c)));
  const duration = buffers?.[0]?.duration ?? 0;

  if (error) return <Notice tone="error">{error}</Notice>;

  return (
    <div>
      <div className="mb-4 flex items-center gap-4">
        <button
          onClick={() => (playing ? stop() : play())}
          disabled={!buffers}
          aria-label={playing ? "Pause stems" : "Play stems"}
          className="flex h-11 w-11 items-center justify-center rounded-full bg-phosphor text-ink hover:bg-[#f7c97f] disabled:opacity-50"
        >
          {playing ? <Pause size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" className="translate-x-px" />}
        </button>
        <span className="tabular text-sm text-muted">{buffers ? `${formatTime(time)} / ${formatTime(duration)}` : "Loading stems…"}</span>
      </div>
      <ul className="divide-y divide-grid border-y border-grid">
        {stems.map((s, i) => {
          const c = channels[i] ?? { gain: 0.8, muted: false, solo: false };
          const audible = effective(i, channels) > 0;
          return (
            <li key={s.name} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-2 py-3 md:grid-cols-[14rem_1fr_7rem_auto]">
              <div className="col-start-1 row-start-1 min-w-0">
                <p className={`flex items-center gap-2 ${audible ? "text-porcelain" : "text-faint"}`}>
                  <span className="h-0.5 w-4 rounded-full" style={{ background: TRACE_COLORS[i % TRACE_COLORS.length] }} aria-hidden />
                  <span className="capitalize">{s.name}</span>
                  <span className="tabular text-xs text-faint">{s.rms_db.toFixed(0)} dB</span>
                </p>
                <p className="mt-0.5 text-xs text-muted">
                  {s.description}
                </p>
              </div>
              <StemTrack
                buffer={buffers?.[i] ?? null}
                color={TRACE_COLORS[i % TRACE_COLORS.length]}
                level={effective(i, channels)}
                time={time}
                onSeek={seek}
                name={s.name}
              />
              <input
                type="range"
                min={0}
                max={1}
                step={0.01}
                value={c.gain}
                aria-label={`${s.name} volume`}
                onChange={(e) => set(i, { gain: Number(e.target.value) })}
                className="col-span-2 md:col-span-1"
              />
              <div className="col-start-2 row-start-1 flex gap-1.5 self-start md:col-start-4 md:self-center">
                <button
                  onClick={() => set(i, { muted: !c.muted })}
                  aria-pressed={c.muted}
                  className={`rounded-full border px-2.5 py-0.5 text-xs ${c.muted ? "border-signal-red text-signal-red" : "border-grid text-muted hover:text-porcelain"}`}
                >
                  Mute
                </button>
                <button
                  onClick={() => set(i, { solo: !c.solo })}
                  aria-pressed={c.solo}
                  className={`rounded-full border px-2.5 py-0.5 text-xs ${c.solo ? "border-phosphor text-phosphor" : "border-grid text-muted hover:text-porcelain"}`}
                >
                  Solo
                </button>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** One stem's waveform, drawn at the level it is mixed at, so muting flattens it. Click to seek. */
function StemTrack({
  buffer,
  color,
  level,
  time,
  onSeek,
  name,
}: {
  buffer: AudioBuffer | null;
  color: string;
  level: number;
  time: number;
  onSeek: (t: number) => void;
  name: string;
}) {
  const envelope = useMemo(() => {
    if (!buffer) return null;
    const data = buffer.getChannelData(0);
    const buckets = 600;
    const step = Math.max(1, Math.floor(data.length / buckets));
    const peaks = new Float32Array(buckets);
    for (let b = 0; b < buckets; b++) {
      let m = 0;
      for (let j = b * step, end = Math.min(data.length, j + step); j < end; j++) m = Math.max(m, Math.abs(data[j]));
      peaks[b] = m;
    }
    return peaks;
  }, [buffer]);

  const duration = buffer?.duration ?? 0;
  const ref = useCanvas(
    (ctx, w, h) => {
      ctx.fillStyle = THEME.grid;
      ctx.fillRect(0, Math.round(h / 2), w, 1);
      if (!envelope) return;
      ctx.fillStyle = color;
      ctx.globalAlpha = level > 0 ? 0.85 : 0.25;
      const shown = Math.max(level, 0.04);
      for (let x = 0; x < w; x++) {
        const v = envelope[Math.floor((x / w) * envelope.length)] * shown;
        const half = Math.max(0.5, v * (h / 2 - 2));
        ctx.fillRect(x, h / 2 - half, 1, half * 2);
      }
      ctx.globalAlpha = 1;
      if (duration > 0) drawPlayhead(ctx, (time / duration) * w, h);
    },
    [envelope, color, level, time, duration],
  );

  return (
    <canvas
      ref={ref}
      role="img"
      aria-label={`${name} stem waveform at ${Math.round(level * 100)}% in the mix`}
      onPointerDown={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        onSeek(((e.clientX - rect.left) / rect.width) * duration);
      }}
      className="col-span-2 block h-10 w-full cursor-pointer md:col-span-1"
    />
  );
}
