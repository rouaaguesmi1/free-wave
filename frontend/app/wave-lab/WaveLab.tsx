"use client";

import { Plus, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";

import { Button, Notice, PageHeader, Section, Select, Slider } from "@/components/interface/ui";
import { drawGraticule, useCanvas } from "@/components/visualizations/canvas";
import { SpectrumView } from "@/components/visualizations/SignalViews";
import { api, download, type Oscillator } from "@/lib/api";
import { THEME, TRACE_COLORS } from "@/lib/colormap";
import { formatHz } from "@/lib/format";
import { LABS } from "@/lib/labs";
import { frequencyToNote, shapeCoefficient, wavelength } from "@/lib/music";
import { audioContext, periodicWave } from "@/lib/synth";

type Shape = Oscillator["shape"];
type Osc = { id: number; shape: Shape; frequency: number; amplitude: number; phase: number; harmonics: [number, number][] | null; muted: boolean };

const MAX_HARMONICS = 12;
let nextId = 1;
const osc = (o: Partial<Osc>): Osc => ({ id: nextId++, shape: "sine", frequency: 440, amplitude: 0.5, phase: 0, harmonics: null, muted: false, ...o });

const PRESETS: { name: string; explain: string; oscs: () => Osc[] }[] = [
  { name: "A single tone", explain: "A4 = 440 Hz. One sine wave: x(t) = A sin(2πft + φ).", oscs: () => [osc({})] },
  {
    name: "Beating",
    explain: "440 Hz and 444 Hz are too close to hear apart. Their sum swells and fades 4 times a second (|f₁ − f₂| = 4 Hz).",
    oscs: () => [osc({ frequency: 440 }), osc({ frequency: 444 })],
  },
  {
    name: "Cancellation",
    explain: "Two identical tones, the second shifted by half a cycle (φ = π). Peaks meet troughs and the sum is silence. Move one phase to hear it return.",
    oscs: () => [osc({ frequency: 330 }), osc({ frequency: 330, phase: Math.PI })],
  },
  {
    name: "Perfect fifth",
    explain: "Frequencies in a 3:2 ratio (220 and 330 Hz). The combined wave repeats every 2 cycles of the lower tone: consonance you can see.",
    oscs: () => [osc({ frequency: 220 }), osc({ frequency: 330 })],
  },
  {
    name: "Square from harmonics",
    explain: "A square wave is odd harmonics at amplitudes 1, 1/3, 1/5… Edit the harmonics to sculpt any timbre.",
    oscs: () => [osc({ frequency: 196, amplitude: 0.4, harmonics: Array.from({ length: MAX_HARMONICS }, (_, i) => [Math.abs(shapeCoefficient("square", i + 1)) / (4 / Math.PI), 0] as [number, number]) })],
  },
];

function harmonicsOf(o: Osc, nyquist: number): [number, number][] {
  const maxK = Math.max(1, Math.floor(nyquist / o.frequency));
  if (o.harmonics) return o.harmonics.slice(0, maxK).map(([a, p], i) => [a, p + (i + 1) * o.phase]);
  const n = o.shape === "sine" ? 1 : Math.min(maxK, 64);
  return Array.from({ length: n }, (_, i) => {
    const b = shapeCoefficient(o.shape, i + 1);
    return [Math.abs(b), (b < 0 ? Math.PI : 0) + (i + 1) * o.phase] as [number, number];
  });
}

function sample(o: Osc, t: number): number {
  const hs = harmonicsOf(o, 22050);
  let v = 0;
  for (let k = 0; k < hs.length; k++) v += hs[k][0] * Math.sin(2 * Math.PI * (k + 1) * o.frequency * t + hs[k][1]);
  return o.amplitude * v;
}

export function WaveLab() {
  const router = useRouter();
  const [oscs, setOscs] = useState<Osc[]>(() => PRESETS[1].oscs());
  const [preset, setPreset] = useState(1);
  const [playing, setPlaying] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [live, setLive] = useState<Float32Array | null>(null);
  const [rate, setRate] = useState(44100);
  const engine = useRef<{ master: GainNode; analyser: AnalyserNode; voices: Map<number, { o: OscillatorNode; g: GainNode }> } | null>(null);

  const active = oscs.filter((o) => !o.muted);
  const beats = useMemo(() => {
    const out: { a: number; b: number; hz: number }[] = [];
    active.forEach((a, i) => active.slice(i + 1).forEach((b) => {
      const hz = Math.abs(a.frequency - b.frequency);
      if (hz > 0 && hz < 20) out.push({ a: a.id, b: b.id, hz });
    }));
    return out;
  }, [active]);

  // ---- audio engine -------------------------------------------------------
  function start() {
    const ctx = audioContext();
    const master = ctx.createGain();
    master.gain.value = 0;
    master.gain.setTargetAtTime(0.35, ctx.currentTime, 0.02);
    const limiter = ctx.createDynamicsCompressor(); // constructive interference can exceed full scale
    limiter.threshold.value = -3;
    limiter.ratio.value = 12;
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 8192;
    master.connect(limiter).connect(analyser).connect(ctx.destination);
    engine.current = { master, analyser, voices: new Map() };
    setRate(ctx.sampleRate);
    sync(oscs, ctx.currentTime + 0.05);
    setPlaying(true);
  }

  function stop() {
    const e = engine.current;
    if (!e) return;
    const ctx = audioContext();
    e.master.gain.setTargetAtTime(0, ctx.currentTime, 0.02);
    const voices = [...e.voices.values()];
    setTimeout(() => {
      voices.forEach(({ o }) => o.stop());
      e.master.disconnect();
    }, 150);
    engine.current = null;
    setPlaying(false);
    setLive(null);
  }

  function sync(list: Osc[], startAt?: number) {
    const e = engine.current;
    if (!e) return;
    const ctx = audioContext();
    const now = ctx.currentTime;
    const t0 = startAt ?? now;
    for (const [id, v] of e.voices) {
      if (!list.some((o) => o.id === id)) {
        v.g.gain.setTargetAtTime(0, now, 0.01);
        v.o.stop(now + 0.1);
        e.voices.delete(id);
      }
    }
    for (const o of list) {
      let v = e.voices.get(o.id);
      if (!v) {
        const node = ctx.createOscillator();
        const g = ctx.createGain();
        g.gain.value = 0;
        node.connect(g).connect(e.master);
        node.start(t0); // common start time keeps the relative phases exact
        v = { o: node, g };
        e.voices.set(o.id, v);
      }
      v.o.setPeriodicWave(periodicWave(ctx, harmonicsOf(o, ctx.sampleRate / 2)));
      v.o.frequency.setTargetAtTime(o.frequency, now, 0.01);
      v.g.gain.setTargetAtTime(o.muted ? 0 : o.amplitude, now, 0.01);
    }
  }

  useEffect(() => {
    sync(oscs);
  }, [oscs]);

  // Stop sound when the page is hidden or left.
  useLayoutEffect(() => () => stop(), []);

  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    const tick = () => {
      const a = engine.current?.analyser;
      if (a) {
        const buf = new Float32Array(a.frequencyBinCount);
        a.getFloatFrequencyData(buf);
        setLive(buf);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing]);

  // ---- editing ------------------------------------------------------------
  const update = (id: number, patch: Partial<Osc>) => setOscs((list) => list.map((o) => (o.id === id ? { ...o, ...patch } : o)));

  async function exportWav() {
    setBusy("Rendering…");
    setError(null);
    try {
      download(await api.waveWav(active.map(toApi), 3), "free-wave-lab.wav");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }

  async function analyse() {
    setBusy("Analysing…");
    setError(null);
    try {
      const usr = await api.waveToAudio(active.map(toApi), 4);
      router.push(`/sound-lab?id=${usr.metadata.audio_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(null);
    }
  }

  return (
    <>
      <PageHeader title="Wave Lab" purpose={LABS[2].purpose}>
        <Button variant="primary" onClick={playing ? stop : start} aria-pressed={playing}>
          {playing ? "Stop sound" : "Play sound"}
        </Button>
      </PageHeader>

      <div className="space-y-10">
        <div>
          <div className="mb-4 flex flex-wrap gap-2" role="radiogroup" aria-label="Experiments">
            {PRESETS.map((p, i) => (
              <button
                key={p.name}
                role="radio"
                aria-checked={preset === i}
                onClick={() => {
                  setPreset(i);
                  setOscs(p.oscs());
                }}
                className={`rounded-full border px-3.5 py-1.5 text-sm transition-colors duration-[120ms] ${
                  preset === i ? "border-phosphor text-phosphor" : "border-grid text-muted hover:border-grid-strong hover:text-porcelain"
                }`}
              >
                {p.name}
              </button>
            ))}
          </div>
          {preset >= 0 && <p className="max-w-[70ch] text-muted">{PRESETS[preset].explain}</p>}
        </div>

        <WaveScope oscs={active} beats={beats} />

        <div className="grid gap-10 lg:grid-cols-[minmax(0,8fr)_minmax(0,4fr)]">
          <Section
            title="Oscillators"
            aside={
              oscs.length < 6 && (
                <button
                  onClick={() => {
                    setPreset(-1);
                    setOscs((l) => [...l, osc({ frequency: 554.37, amplitude: 0.4 })]);
                  }}
                  className="inline-flex items-center gap-1 text-phosphor hover:underline"
                >
                  <Plus size={14} /> Add a wave
                </button>
              )
            }
          >
            <ul className="divide-y divide-grid border-y border-grid">
              {oscs.map((o, i) => (
                <OscRow
                  key={o.id}
                  o={o}
                  color={TRACE_COLORS[i % TRACE_COLORS.length]}
                  onChange={(p) => {
                    setPreset(-1);
                    update(o.id, p);
                  }}
                  onRemove={oscs.length > 1 ? () => setOscs((l) => l.filter((x) => x.id !== o.id)) : undefined}
                />
              ))}
            </ul>
          </Section>

          <div className="space-y-10">
            <Section title="What you are hearing">
              <SpectrumView live={live} liveRate={rate} height={170} dbFloor={-100} />
              <p className="mt-2 text-xs text-faint">{playing ? "Live spectrum of the output." : "Press Play sound to see the live spectrum."}</p>
            </Section>
            <Section title="Interference">
              {beats.length ? (
                <ul className="space-y-1 text-sm">
                  {beats.map((b) => (
                    <li key={`${b.a}-${b.b}`} className="tabular text-porcelain">
                      Beating at {b.hz.toFixed(2)} Hz ({(1 / b.hz).toFixed(2)} s per swell)
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted">Bring two frequencies within 20 Hz of each other to hear beating.</p>
              )}
            </Section>
            <div className="flex flex-wrap gap-3">
              <Button onClick={exportWav} busy={busy === "Rendering…" ? busy : null} disabled={!active.length || !!busy}>
                Download 3 s WAV
              </Button>
              <Button onClick={analyse} busy={busy === "Analysing…" ? busy : null} disabled={!active.length || !!busy}>
                Analyse in Sound Lab
              </Button>
            </div>
            {error && <Notice tone="error">{error}</Notice>}
          </div>
        </div>
      </div>
    </>
  );
}

const toApi = (o: Osc): Oscillator => ({ shape: o.shape, frequency: o.frequency, amplitude: o.amplitude, phase: o.phase, harmonics: o.harmonics });

function OscRow({ o, color, onChange, onRemove }: { o: Osc; color: string; onChange: (p: Partial<Osc>) => void; onRemove?: () => void }) {
  const note = frequencyToNote(o.frequency);
  const [open, setOpen] = useState(!!o.harmonics);
  return (
    <li className="py-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="h-0.5 w-6 rounded-full" style={{ background: color }} aria-hidden />
          <span className="tabular text-porcelain">
            {note ? `${note.name}${Math.abs(note.cents) >= 1 ? ` ${note.cents > 0 ? "+" : ""}${note.cents.toFixed(0)}¢` : ""}` : "–"}
          </span>
          <span className="tabular text-sm text-muted">period {(1000 / o.frequency).toFixed(2)} ms</span>
          <span className="tabular hidden text-sm text-muted sm:inline">wavelength {wavelength(o.frequency).toFixed(2)} m</span>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <button onClick={() => onChange({ muted: !o.muted })} aria-pressed={o.muted} className={o.muted ? "text-phosphor" : "text-muted hover:text-porcelain"}>
            {o.muted ? "Muted" : "Mute"}
          </button>
          {onRemove && (
            <button onClick={onRemove} aria-label="Remove this wave" className="text-muted hover:text-signal-red">
              <X size={16} />
            </button>
          )}
        </div>
      </div>
      <div className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
        <Slider
          label="Frequency"
          value={Math.round(Math.log2(o.frequency / 20) * 1000) / 1000}
          min={0}
          max={Math.log2(4000 / 20)}
          step={0.001}
          onChange={(v) => onChange({ frequency: Math.round(20 * 2 ** v * 100) / 100 })}
          format={() => formatHz(o.frequency)}
        />
        <Slider label="Amplitude" value={o.amplitude} min={0} max={1} step={0.01} onChange={(v) => onChange({ amplitude: v })} format={(v) => v.toFixed(2)} />
        <Slider
          label="Phase"
          value={o.phase}
          min={0}
          max={2 * Math.PI}
          step={Math.PI / 36}
          onChange={(v) => onChange({ phase: v })}
          format={(v) => `${Math.round((v * 180) / Math.PI)}°`}
        />
        <div className="flex items-end gap-3">
          <div className="flex-1">
            <Select
              label="Shape"
              value={o.harmonics ? "custom" : o.shape}
              onChange={(v) => {
                if (v === "custom") {
                  onChange({ harmonics: Array.from({ length: MAX_HARMONICS }, (_, i) => [i === 0 ? 1 : 0, 0] as [number, number]) });
                  setOpen(true);
                } else onChange({ shape: v as Shape, harmonics: null });
              }}
              options={[
                { value: "sine", label: "Sine" },
                { value: "square", label: "Square" },
                { value: "triangle", label: "Triangle" },
                { value: "sawtooth", label: "Sawtooth" },
                { value: "custom", label: "Custom harmonics" },
              ]}
            />
          </div>
          <input
            type="number"
            aria-label="Exact frequency in hertz"
            min={20}
            max={4000}
            step={0.01}
            value={o.frequency}
            onChange={(e) => {
              const v = Number(e.target.value);
              if (v >= 20 && v <= 4000) onChange({ frequency: v });
            }}
            className="tabular w-28 rounded-[var(--radius-control)] border border-grid bg-panel px-2.5 py-2 text-porcelain"
          />
        </div>
      </div>
      {o.harmonics && open && (
        <fieldset className="mt-5">
          <legend className="mb-2 text-sm text-muted">Harmonic amplitudes (1 = fundamental)</legend>
          <div className="flex items-end gap-2">
            {o.harmonics.map(([a], k) => (
              <label key={k} className="flex flex-1 flex-col items-center gap-1 text-xs text-faint">
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.01}
                  value={a}
                  aria-label={`Harmonic ${k + 1}`}
                  onChange={(e) => {
                    const hs = o.harmonics!.map((h) => [...h] as [number, number]);
                    hs[k][0] = Number(e.target.value);
                    onChange({ harmonics: hs });
                  }}
                  className="h-24 w-full [writing-mode:vertical-lr] [direction:rtl]"
                />
                {k + 1}
              </label>
            ))}
          </div>
        </fieldset>
      )}
    </li>
  );
}

/** Each component wave in its own colour, their sum in porcelain. The window shows a few periods of the
 *  lowest frequency, or one full beat when waves are beating. */
function WaveScope({ oscs, beats }: { oscs: Osc[]; beats: { hz: number }[] }) {
  const span = useMemo(() => {
    if (beats.length) return Math.min(2, 1 / Math.min(...beats.map((b) => b.hz)));
    const fMin = Math.min(...oscs.map((o) => o.frequency), 440);
    return 4 / fMin;
  }, [oscs, beats]);

  const ref = useCanvas(
    (ctx, w, h) => {
      drawGraticule(ctx, w, h, 10, 8);
      const n = Math.min(2400, Math.round(w * 2));
      const sum = new Float32Array(n);
      const comps = oscs.map((o) => {
        const arr = new Float32Array(n);
        for (let i = 0; i < n; i++) {
          arr[i] = sample(o, (i / (n - 1)) * span);
          sum[i] += arr[i];
        }
        return arr;
      });
      const peak = Math.max(1, ...Array.from(sum, Math.abs));
      const scale = (h / 2 - 8) / peak;
      const plot = (arr: Float32Array, color: string, width: number) => {
        ctx.beginPath();
        for (let i = 0; i < n; i++) {
          const x = (i / (n - 1)) * w;
          const y = h / 2 - arr[i] * scale;
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = color;
        ctx.lineWidth = width;
        ctx.stroke();
      };
      if (oscs.length > 1) {
        ctx.globalAlpha = 0.6;
        comps.forEach((c, i) => plot(c, TRACE_COLORS[i % TRACE_COLORS.length], 1));
        ctx.globalAlpha = 1;
      }
      plot(sum, oscs.length > 1 ? THEME.porcelain : TRACE_COLORS[0], 2);
    },
    [oscs, span],
  );
  return (
    <figure>
      <div className="scope overflow-hidden">
        <canvas ref={ref} className="block h-[220px] w-full md:h-[300px]" role="img" aria-label={`Oscilloscope: ${oscs.length} waves and their sum`} />
      </div>
      <figcaption className="tabular mt-2 flex flex-wrap justify-between gap-x-4 gap-y-1 text-xs text-faint">
        <span>{(span * 100).toFixed(span < 0.1 ? 2 : 1)} ms per division</span>
        {oscs.length > 1 && <span>Each wave in its own colour, their sum in white</span>}
      </figcaption>
    </figure>
  );
}
