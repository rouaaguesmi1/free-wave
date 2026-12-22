"use client";

import { Transport } from "@/components/audio/Transport";
import { LabFrame } from "@/components/interface/LabFrame";
import { Confidence, Section } from "@/components/interface/ui";
import { label, useCanvas } from "@/components/visualizations/canvas";
import { useAudioPlayer } from "@/hooks/useAudioPlayer";
import { api } from "@/lib/api";
import { THEME } from "@/lib/colormap";
import { LABS } from "@/lib/labs";
import type { EmotionalFeatures, MoodPoint, USR } from "@/lib/usr";

const DIMENSION_TEXT: Record<string, string> = {
  energy: "Loudness and force",
  tension: "Dissonance, noise and minor mode",
  calmness: "Low arousal",
  brightness: "Weight of high frequencies",
  melancholy: "Low valence, low arousal",
  excitement: "High valence, high arousal",
  complexity: "Chord changes, rhythmic density, spectral contrast",
  intensity: "Energy combined with rhythmic density",
};

export function EmotionLab() {
  return (
    <LabFrame title="Emotion Lab" purpose={LABS[4].purpose} needs={["emotion"]} needsLabel="the feature, music and mood analysis">
      {({ usr, id }) => <Lab usr={usr!} id={id} />}
    </LabFrame>
  );
}

function Lab({ usr, id }: { usr: USR; id: string }) {
  const em = usr.emotional_features!;
  const player = useAudioPlayer(api.fileUrl(id));
  const current = pointAt(em.timeline, player.time);
  return (
    <div className="space-y-14">
      <div className="grid gap-10 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <div>
          <MoodMap em={em} current={player.time > 0 || player.playing ? current : null} />
        </div>
        <div className="flex flex-col gap-8">
          <div>
            <p className="text-sm text-muted">Estimated mood</p>
            <p className="display mt-1 text-5xl">{em.mood_label}</p>
            <Confidence value={em.confidence} />
            <p className="tabular mt-4 text-sm text-muted">
              Valence {signed(em.valence)}, arousal {signed(em.arousal)}
            </p>
          </div>
          <Transport player={player} title="Follow the mood while it plays" />
          <div>
            <p className="mb-2 text-sm text-muted">Based on</p>
            <ul className="space-y-1 text-sm text-porcelain">
              {em.evidence.map((e) => (
                <li key={e}>{e}</li>
              ))}
            </ul>
          </div>
          <p className="max-w-[52ch] border-l-2 border-grid-strong pl-3 text-sm text-muted">{em.disclaimer}</p>
        </div>
      </div>

      <Section title="Character" aside="0 to 1, derived from acoustic features">
        <dl className="grid gap-x-10 gap-y-5 sm:grid-cols-2">
          {Object.entries(em.dimensions).map(([name, v]) => (
            <div key={name} className="grid grid-cols-[7.5rem_1fr_2.5rem] items-center gap-3">
              <dt className="text-sm capitalize text-porcelain" title={DIMENSION_TEXT[name]}>
                {name}
              </dt>
              <dd className="h-1.5 overflow-hidden rounded-full bg-grid" aria-hidden>
                <div className="h-full rounded-full bg-phosphor" style={{ width: `${v * 100}%` }} />
              </dd>
              <dd className="tabular text-right text-sm text-muted">{v.toFixed(2)}</dd>
            </div>
          ))}
        </dl>
      </Section>
    </div>
  );
}

const signed = (v: number) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(2)}`;

function pointAt(timeline: MoodPoint[], t: number): MoodPoint | null {
  if (!timeline.length) return null;
  let best = timeline[0];
  for (const p of timeline) if (p.time_s <= t) best = p;
  return best;
}

/** Valence (x) × arousal (y). The path is the mood timeline; the ring's size shows the uncertainty. */
function MoodMap({ em, current }: { em: EmotionalFeatures; current: MoodPoint | null }) {
  const ref = useCanvas(
    (ctx, w, h) => {
      const pad = 28;
      const size = Math.min(w, h);
      const ox = (w - size) / 2;
      const X = (v: number) => ox + pad + ((v + 1) / 2) * (size - 2 * pad);
      const Y = (a: number) => pad + ((1 - a) / 2) * (size - 2 * pad);
      // axes
      ctx.strokeStyle = THEME.grid;
      ctx.lineWidth = 1;
      for (let i = -1; i <= 1; i += 0.5) {
        ctx.beginPath();
        ctx.moveTo(X(i), Y(-1));
        ctx.lineTo(X(i), Y(1));
        ctx.moveTo(X(-1), Y(i));
        ctx.lineTo(X(1), Y(i));
        ctx.stroke();
      }
      ctx.strokeStyle = THEME.gridStrong;
      ctx.beginPath();
      ctx.moveTo(X(0), Y(-1));
      ctx.lineTo(X(0), Y(1));
      ctx.moveTo(X(-1), Y(0));
      ctx.lineTo(X(1), Y(0));
      ctx.stroke();
      label(ctx, "Tense", X(-0.95), Y(0.92), "left", THEME.muted);
      label(ctx, "Joyful", X(0.95), Y(0.92), "right", THEME.muted);
      label(ctx, "Melancholic", X(-0.95), Y(-0.92), "left", THEME.muted);
      label(ctx, "Calm", X(0.95), Y(-0.92), "right", THEME.muted);
      label(ctx, "more energy", X(0) + 6, Y(1) - 12, "left");
      label(ctx, "more positive", X(1), Y(0) - 10, "right");

      // timeline path, older segments fainter
      const tl = em.timeline;
      for (let i = 1; i < tl.length; i++) {
        ctx.strokeStyle = THEME.glass;
        ctx.globalAlpha = 0.15 + 0.6 * (i / tl.length);
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(X(tl[i - 1].valence), Y(tl[i - 1].arousal));
        ctx.lineTo(X(tl[i].valence), Y(tl[i].arousal));
        ctx.stroke();
      }
      ctx.globalAlpha = 1;

      // overall estimate with an uncertainty ring
      const r = 8 + (1 - em.confidence) * (size - 2 * pad) * 0.25;
      ctx.strokeStyle = THEME.phosphor;
      ctx.setLineDash([3, 4]);
      ctx.beginPath();
      ctx.arc(X(em.valence), Y(em.arousal), r, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = THEME.phosphor;
      ctx.beginPath();
      ctx.arc(X(em.valence), Y(em.arousal), 5, 0, Math.PI * 2);
      ctx.fill();

      if (current) {
        ctx.fillStyle = THEME.glass;
        ctx.beginPath();
        ctx.arc(X(current.valence), Y(current.arousal), 6, 0, Math.PI * 2);
        ctx.fill();
      }
    },
    [em, current],
  );
  return (
    <div className="scope overflow-hidden">
      <canvas
        ref={ref}
        className="block aspect-square w-full max-h-[560px]"
        role="img"
        aria-label={`Mood map: valence ${em.valence.toFixed(2)}, arousal ${em.arousal.toFixed(2)}, ${em.mood_label}. The cyan line traces the mood over time.`}
      />
    </div>
  );
}
