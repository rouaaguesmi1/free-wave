"use client";

import dynamic from "next/dynamic";
import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";

import { Transport } from "@/components/audio/Transport";
import { LabFrame } from "@/components/interface/LabFrame";
import { Button, Notice, Toggle } from "@/components/interface/ui";
import type { Bands } from "@/components/visualizations/Universe";
import { useAudioPlayer } from "@/hooks/useAudioPlayer";
import { api } from "@/lib/api";
import { LABS } from "@/lib/labs";
import { audioContext } from "@/lib/synth";
import type { USR } from "@/lib/usr";

const Universe = dynamic(() => import("@/components/visualizations/Universe"), {
  ssr: false,
  loading: () => <div className="h-full w-full bg-screen" aria-busy />,
});

export function VisualUniverse() {
  return (
    <LabFrame title="Visual Universe" purpose={LABS[5].purpose} needs={["visual"]} needsLabel="the full analysis that sets this world's colours, shape and pulse">
      {({ usr, id }) => <World usr={usr!} id={id} />}
    </LabFrame>
  );
}

const REDUCED = "(prefers-reduced-motion: reduce)";
function subscribeReducedMotion(onChange: () => void) {
  const mq = window.matchMedia(REDUCED);
  mq.addEventListener("change", onChange);
  return () => mq.removeEventListener("change", onChange);
}

function World({ usr, id }: { usr: USR; id: string }) {
  const params = usr.visual_parameters!;
  const player = useAudioPlayer(api.fileUrl(id));
  const [source, setSource] = useState<"recording" | "microphone">("recording");
  const [micError, setMicError] = useState<string | null>(null);
  const prefersStill = useSyncExternalStore(subscribeReducedMotion, () => window.matchMedia(REDUCED).matches, () => false);
  const [animateAnyway, setAnimateAnyway] = useState(false);
  const still = prefersStill && !animateAnyway;
  const bands = useRef<Bands>({ bass: 0, mid: 0, treble: 0, level: 0 });
  const analyser = useRef<AnalyserNode | null>(null);
  const micStop = useRef<() => void>(() => {});

  // Read three bands from whichever analyser is active, every frame.
  useEffect(() => {
    let raf = 0;
    let buf = new Uint8Array(0);
    const tick = () => {
      const a = analyser.current;
      if (a) {
        if (buf.length !== a.frequencyBinCount) buf = new Uint8Array(a.frequencyBinCount);
        a.getByteFrequencyData(buf);
        const hz = a.context.sampleRate / 2 / buf.length;
        const band = (lo: number, hi: number) => {
          let s = 0,
            c = 0;
          for (let i = Math.floor(lo / hz); i < Math.min(buf.length, hi / hz); i++, c++) s += buf[i];
          return c ? s / c / 255 : 0;
        };
        const smooth = (prev: number, next: number) => prev * 0.7 + next * 0.3;
        const b = bands.current;
        bands.current = {
          bass: smooth(b.bass, band(20, 250)),
          mid: smooth(b.mid, band(250, 2000)),
          treble: smooth(b.treble, band(2000, 10000)),
          level: smooth(b.level, band(20, 10000)),
        };
      } else {
        bands.current = { bass: 0, mid: 0, treble: 0, level: 0 };
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  useEffect(() => {
    if (source === "recording" && player.playing) analyser.current = player.analyser();
    else if (source === "recording") analyser.current = null;
  }, [source, player.playing, player]);

  async function startMic() {
    setMicError(null);
    player.pause();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const ctx = audioContext();
      const node = ctx.createAnalyser();
      node.fftSize = 2048;
      const src = ctx.createMediaStreamSource(stream);
      src.connect(node); // not connected to the speakers: no feedback loop
      analyser.current = node;
      micStop.current = () => {
        src.disconnect();
        stream.getTracks().forEach((t) => t.stop());
        analyser.current = null;
      };
      setSource("microphone");
    } catch {
      setMicError("Microphone access was blocked. Allow it in the browser's site settings.");
    }
  }

  useLayoutEffect(() => () => micStop.current(), []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        {source === "recording" ? <Transport player={player} title={usr.metadata.source} /> : <p className="text-porcelain">Listening to the microphone</p>}
        <div className="flex items-center gap-3">
          <Toggle
            label="Sound source"
            value={source}
            onChange={(v) => {
              if (v === "microphone") void startMic();
              else {
                micStop.current();
                setSource("recording");
              }
            }}
            options={[
              ["recording", "Recording"],
              ["microphone", "Microphone"],
            ]}
          />
          {still && (
            <Button onClick={() => setAnimateAnyway(true)} title="Your system asks for reduced motion">
              Animate anyway
            </Button>
          )}
        </div>
      </div>
      {micError && <Notice tone="error">{micError}</Notice>}

      <div className="scope h-[62vh] min-h-[360px] overflow-hidden">
        <Universe params={params} bands={bands} still={still} />
      </div>

      <dl className="grid grid-cols-2 gap-x-8 gap-y-4 text-sm sm:grid-cols-4">
        <div>
          <dt className="text-muted">Shape</dt>
          <dd className="capitalize text-porcelain">{params.geometry}</dd>
        </div>
        <div>
          <dt className="text-muted">Palette</dt>
          <dd className="mt-1 flex gap-1">
            {params.palette.map((c) => (
              <span key={c} className="h-4 w-4 rounded-full" style={{ background: c }} title={c} />
            ))}
          </dd>
        </div>
        <div>
          <dt className="text-muted">Pulse</dt>
          <dd className="tabular text-porcelain">{Math.round(params.pulse_bpm)} BPM</dd>
        </div>
        <div>
          <dt className="text-muted">Particles</dt>
          <dd className="tabular text-porcelain">{params.particle_count.toLocaleString("en-GB")}</dd>
        </div>
      </dl>
      <p className="max-w-[72ch] text-sm text-muted">
        Colour comes from the key on the circle of fifths (minor keys sit opposite), saturation from energy and
        lightness from brightness. The shape reflects the music&apos;s character. While sound plays, bass swells the
        world, mids turn it and treble makes it shimmer.
      </p>
    </div>
  );
}
