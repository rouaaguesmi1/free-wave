"use client";

import { useEffect, useState } from "react";

import { StemMixer } from "@/components/audio/StemMixer";
import { LabFrame } from "@/components/interface/LabFrame";
import { JobProgress } from "@/components/interface/JobProgress";
import { Button, Confidence, Notice, Readout, Section } from "@/components/interface/ui";
import { EnvelopeShape, HarmonicBars } from "@/components/visualizations/TimbreViews";
import type { UsrState } from "@/hooks/useUsr";
import { api } from "@/lib/api";
import { formatHz, formatPercent } from "@/lib/format";
import { LABS } from "@/lib/labs";
import type { USR } from "@/lib/usr";

export function InstrumentLab() {
  return (
    <LabFrame title="Instrument Lab" purpose={LABS[3].purpose} needs={["timbre"]} needsLabel="timbre analysis and instrument-family estimation">
      {(state) => <Lab usr={state.usr!} state={state} />}
    </LabFrame>
  );
}

function Lab({ usr, state }: { usr: USR; state: UsrState }) {
  const t = usr.timbre!;
  const [engines, setEngines] = useState({ demucs: false, learned: true });
  const demucs = engines.demucs;
  useEffect(() => {
    api.instrumentEngines().then((e) => setEngines({ demucs: e.demucs, learned: e.learned })).catch(() => {});
  }, []);

  return (
    <div className="space-y-14">
      <section aria-labelledby="families">
        <h2 id="families" className="text-base font-semibold">What it might be</h2>
        <p className="mt-2 max-w-[68ch] text-sm text-muted">
          Two separate opinions. The rules reason from attack, sustain, harmonics and vibrato, and show their evidence.
          The trained model learned from recordings of real instruments but cannot say why it answers as it does. Where
          they disagree, neither name is settled.
        </p>
        <div className="mt-8 grid gap-12 md:grid-cols-2">
          <div>
            <h3 className="text-sm text-faint">By the rules</h3>
            {usr.instruments.length ? (
              <ol className="mt-3 space-y-6">
                {usr.instruments.map((est, i) => (
                  <li key={est.family} className={i === 0 ? "" : "opacity-80"}>
                    <p className={i === 0 ? "display text-3xl" : "text-lg text-porcelain"}>{est.family}</p>
                    <Confidence value={est.confidence} />
                    {est.evidence.length > 0 && (
                      <ul className="mt-2 space-y-0.5 text-sm text-muted">
                        {est.evidence.map((e) => (
                          <li key={e}>{e}</li>
                        ))}
                      </ul>
                    )}
                  </li>
                ))}
              </ol>
            ) : (
              <p className="mt-3 text-muted">No family stands out for this recording.</p>
            )}
          </div>
          <LearnedOpinion usr={usr} state={state} available={engines.learned} />
        </div>
      </section>

      <div className="grid gap-12 lg:grid-cols-2">
        <Section title="Harmonic fingerprint" aside="Median per note, relative to harmonic 1">
          {t.harmonic_fingerprint.length ? (
            <div className="scope px-3 pt-3">
              <HarmonicBars levels={t.harmonic_fingerprint} />
            </div>
          ) : (
            <Notice>No clear pitched notes, so there are no harmonics to measure.</Notice>
          )}
        </Section>
        <Section title="Envelope" aside="How a typical note starts, holds and ends">
          {t.envelope ? (
            <div className="scope px-3 pt-3">
              <EnvelopeShape env={t.envelope} />
            </div>
          ) : (
            <Notice>No notes or onsets to measure an envelope from.</Notice>
          )}
        </Section>
      </div>

      <dl className="grid grid-cols-2 gap-x-8 gap-y-6 md:grid-cols-4">
        <Readout label="Attack" value={t.envelope ? (t.envelope.attack_s * 1000).toFixed(0) : "–"} unit="ms" />
        <Readout label="Sustain level" value={t.envelope ? `${Math.round(t.envelope.sustain_level * 100)}%` : "–"} hint="of the peak" />
        <Readout label="Release" value={t.envelope?.release_s != null ? (t.envelope.release_s * 1000).toFixed(0) : "–"} unit={t.envelope?.release_s != null ? "ms" : undefined} hint={t.envelope?.release_s == null ? "no note rang out freely" : undefined} />
        <Readout label="Percussive energy" value={`${Math.round(t.percussive_ratio * 100)}%`} hint="share of transient energy (HPSS)" />
        <Readout label="Vibrato" value={t.vibrato_rate_hz ? `${t.vibrato_rate_hz.toFixed(1)} Hz` : "None"} hint={t.vibrato_depth_cents ? `±${t.vibrato_depth_cents.toFixed(0)} cents` : undefined} />
        <Readout label="Inharmonicity" value={t.inharmonicity != null ? t.inharmonicity.toFixed(1) : "–"} unit={t.inharmonicity != null ? "cents" : undefined} hint="partials vs exact multiples" />
        <Readout label="Brightness" value={formatHz(t.spectral_centroid_hz)} hint="spectral centroid" />
        <Readout label="Noisiness" value={t.spectral_flatness.toFixed(3)} hint="spectral flatness, 0 = pure tone" />
      </dl>

      <Section title="Separate into stems">
        <p className="mb-5 max-w-[70ch] text-sm text-muted">
          Recognising an instrument and isolating it are different jobs. The built-in separation splits tonal from
          percussive content and low from mid frequencies.
          {demucs ? " Demucs is installed, so you can also isolate vocals, drums, bass and the rest with a neural model." : " For true instrument isolation, install Demucs on the engine (backend/requirements-ml.txt)."}
        </p>
        <div className="mb-6 flex flex-wrap gap-3">
          <Button variant={usr.separation ? "quiet" : "primary"} busy={state.busy} onClick={() => state.separate("spectral")}>
            {usr.separation ? "Separate again" : "Separate tonal and percussive"}
          </Button>
          {demucs && (
            <Button busy={state.busy} onClick={() => state.separate("demucs")}>
              Separate with Demucs
            </Button>
          )}
        </div>
        {state.progress?.kind === "separation" && (
          <div className="mb-6">
            <JobProgress progress={state.progress} />
          </div>
        )}
        {usr.separation && (
          <>
            <StemMixer stems={usr.separation.stems} />
            <p className="mt-3 max-w-[80ch] text-xs text-faint">{usr.separation.note}</p>
          </>
        )}
      </Section>
    </div>
  );
}

/** Below this probability for its first family, the model's answer is shown as a lean, not a name. */
const SURE = 0.35;

const shortName = (family: string) => family.replace(/ \(.*\)$/, "").toLowerCase();

function LearnedOpinion({ usr, state, available }: { usr: USR; state: UsrState; available: boolean }) {
  const learned = usr.instruments_learned;
  const id = usr.metadata.audio_id;
  return (
    <div>
      <h3 className="text-sm text-faint">By the trained model</h3>
      {learned == null ? (
        available ? (
          <div className="mt-3 space-y-4">
            <Notice>
              This recording was analysed before Free-Wave had a trained model. Running it reads the notes already found,
              takes a second or two, and leaves your score corrections as they are.
            </Notice>
            <Button busy={state.busy} onClick={() => state.run("Running the trained model", () => api.recogniseInstruments(id))}>
              Run the trained model
            </Button>
          </div>
        ) : (
          <p className="mt-3 text-muted">The engine has no model file, so there is no trained opinion here.</p>
        )
      ) : learned.families.length && learned.families[0].probability >= SURE ? (
        <>
          <ol className="mt-3 space-y-5">
            {learned.families.map((f, i) => (
              <li key={f.family} className={i === 0 ? "" : "opacity-80"}>
                <p className={i === 0 ? "display text-3xl" : "text-lg text-porcelain"}>{f.family}</p>
                <Confidence value={f.probability} label="probability" />
              </li>
            ))}
          </ol>
          <p className="mt-4 text-sm text-muted">
            {Math.round(learned.agreement * learned.notes_used)} of {learned.notes_used}{" "}
            {learned.notes_used === 1 ? "note" : "notes"} {learned.notes_used === 1 ? "points" : "point"} to{" "}
            {shortName(learned.families[0].family)} on their own.
          </p>
          <p className="mt-2 max-w-[60ch] text-xs text-faint">{learned.note}</p>
        </>
      ) : learned.families.length ? (
        <>
          <p className="display mt-3 text-3xl">No clear answer</p>
          <p className="mt-3 max-w-[60ch] text-sm text-muted">
            The model leans towards{" "}
            {learned.families.map((f, i) => (
              <span key={f.family}>
                {i > 0 && (i === learned.families.length - 1 ? " and " : ", ")}
                {shortName(f.family)} <span className="tabular">({formatPercent(f.probability)})</span>
              </span>
            ))}
            , but no family reaches {formatPercent(SURE)}, so read the rules instead.
          </p>
          <p className="mt-2 max-w-[60ch] text-xs text-faint">{learned.note}</p>
        </>
      ) : (
        <p className="mt-3 max-w-[60ch] text-muted">{learned.note}</p>
      )}
    </div>
  );
}
