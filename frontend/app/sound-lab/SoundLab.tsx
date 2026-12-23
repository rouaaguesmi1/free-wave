"use client";

import { useEffect, useState } from "react";

import { Intake } from "@/components/audio/Intake";
import { LivePanel } from "@/components/audio/LivePanel";
import { Transport } from "@/components/audio/Transport";
import { JobProgress } from "@/components/interface/JobProgress";
import { RecordingPicker } from "@/components/interface/LabFrame";
import { Button, ButtonLink, Notice, PageHeader, Placeholder, Readout, Section, Toggle } from "@/components/interface/ui";
import { FeatureStrip, SpectrogramView, SpectrumView, WaveformView } from "@/components/visualizations/SignalViews";
import { useAudioPlayer } from "@/hooks/useAudioPlayer";
import { useLivePitch } from "@/hooks/useLivePitch";
import { forgetAudio, useSelectedAudio } from "@/hooks/useSelectedAudio";
import { hasStage, useUsr } from "@/hooks/useUsr";
import { api, type Spectrogram, type Spectrum, type Waveform } from "@/lib/api";
import { THEME } from "@/lib/colormap";
import { formatHz, formatTime } from "@/lib/format";
import { LABS } from "@/lib/labs";

const PURPOSE = LABS[0].purpose;
const WINDOW_S = 0.25;

export function SoundLab() {
  const [id, select] = useSelectedAudio();
  const { usr, error, busy, progress, analyze, loading } = useUsr(id);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const player = useAudioPlayer(id ? api.fileUrl(id) : null);
  const live = useLivePitch();
  const listening = live.state !== "off";
  // Fetched views are tagged with what they were fetched for, so a stale one is never shown.
  const [waveFor, setWave] = useState<{ key: string; data: Waveform } | null>(null);
  const [specFor, setSpec] = useState<{ key: string; data: Spectrogram } | null>(null);
  const [scale, setScale] = useState<"log" | "linear">("log");
  const [spectrum, setSpectrum] = useState<Spectrum | null>(null);
  const [mode, setMode] = useState<"whole" | "playhead">("whole");
  const [adding, setAdding] = useState(false);
  const [errorFor, setViewError] = useState<{ key: string; message: string } | null>(null);
  const wave = waveFor && waveFor.key === id ? waveFor.data : null;
  const spec = specFor && specFor.key === `${id}:${scale}` ? specFor.data : null;
  const viewError = errorFor && errorFor.key === id ? errorFor.message : null;

  useEffect(() => {
    if (!id) return;
    api
      .waveform(id)
      .then((data) => setWave({ key: id, data }))
      .catch((e) => setViewError({ key: id, message: e.message }));
  }, [id]);

  useEffect(() => {
    if (!id) return;
    api
      .spectrogram(id, scale)
      .then((data) => setSpec({ key: `${id}:${scale}`, data }))
      .catch((e) => setViewError({ key: id, message: e.message }));
  }, [id, scale]);

  // Spectrum of the whole file, or of a ±250 ms window around the playhead (refreshed ~4×/s while playing).
  const windowStart = mode === "playhead" ? Math.round(player.time * 4) / 4 : -1;
  useEffect(() => {
    if (!id) return;
    const ctrl = { cancelled: false };
    const req = windowStart < 0 ? api.spectrum(id) : api.spectrum(id, windowStart - WINDOW_S, windowStart + WINDOW_S);
    req.then((s) => !ctrl.cancelled && setSpectrum(s)).catch(() => {});
    return () => {
      ctrl.cancelled = true;
    };
  }, [id, windowStart]);

  const showIntake = !id || adding || (!!error && !usr && !loading);

  return (
    <>
      <PageHeader title="Sound Lab" purpose={PURPOSE}>
        <Button
          aria-pressed={listening}
          busy={live.state === "starting" ? "Starting…" : null}
          onClick={() => {
            if (listening) return live.stop();
            player.pause();
            void live.start();
          }}
        >
          {listening ? "Stop listening" : "Listen live"}
        </Button>
        {id && !adding && <Button onClick={() => setAdding(true)}>New recording</Button>}
        <RecordingPicker value={id} onChange={(v) => (setAdding(false), select(v))} />
      </PageHeader>

      {(listening || live.error) && (
        <Section title="Live input" aside="Pitch and level from the microphone, as you play." className="mb-12">
          <LivePanel live={live} />
        </Section>
      )}

      {showIntake && (
        <div className="mb-12">
          <Intake
            onReady={(u) => {
              setAdding(false);
              select(u.metadata.audio_id);
            }}
          />
          {adding && (
            <button className="mt-4 text-sm text-muted hover:text-porcelain" onClick={() => setAdding(false)}>
              Back to the current recording
            </button>
          )}
        </div>
      )}

      {error && !usr && id && !loading && <Notice tone="error">{error}</Notice>}

      {usr && id && !adding && (
        <div className="space-y-12">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <Transport player={player} title={usr.metadata.source} />
            <div className="flex flex-wrap gap-3">
              {hasStage(usr, "visual") ? (
                <ButtonLink href={`/music-studio?id=${id}`}>Open in Music Studio</ButtonLink>
              ) : (
                <Button variant="primary" busy={busy} onClick={() => analyze()}>
                  Analyse everything
                </Button>
              )}
              <ButtonLink href={api.bundleUrl(id)} download>
                Export bundle
              </ButtonLink>
              <Button
                variant="danger"
                onClick={async () => {
                  if (!window.confirm(`Delete "${usr.metadata.source}" and all of its analysis?`)) return;
                  try {
                    await api.remove(id);
                  } catch (e) {
                    setDeleteError(e instanceof Error ? e.message : String(e));
                    return;
                  }
                  setDeleteError(null);
                  forgetAudio(id);
                  select(null);
                }}
              >
                Delete
              </Button>
            </div>
          </div>
          {progress && <JobProgress progress={progress} />}
          {(error ?? deleteError) && <Notice tone="error">{error ?? deleteError}</Notice>}
          {viewError && <Notice tone="error">{viewError}</Notice>}

          <Section title="Waveform" aside="Amplitude over time. The bright core is RMS energy.">
            {wave ? <WaveformView wave={wave} time={player.time} duration={usr.metadata.duration_s} onSeek={player.seek} /> : <Placeholder h={200} />}
          </Section>

          <Section
            title="Spectrogram"
            aside={
              <span className="flex items-center gap-3">
                <span className="hidden sm:inline">Frequency over time; brighter is louder.</span>
                <Toggle
                  value={scale}
                  options={[
                    ["log", "Log"],
                    ["linear", "Linear"],
                  ]}
                  onChange={(v) => setScale(v as "log" | "linear")}
                  label="Frequency axis"
                />
              </span>
            }
          >
            {spec ? <SpectrogramView spec={spec} time={player.time} duration={usr.metadata.duration_s} onSeek={player.seek} /> : <Placeholder h={260} />}
          </Section>

          <div className="grid gap-10 lg:grid-cols-[minmax(0,8fr)_minmax(0,4fr)]">
            <Section
              title="Spectrum"
              aside={
                <Toggle
                  value={mode}
                  options={[
                    ["whole", "Whole file"],
                    ["playhead", "At playhead"],
                  ]}
                  onChange={(v) => setMode(v as "whole" | "playhead")}
                  label="Spectrum span"
                />
              }
            >
              <SpectrumView spectrum={spectrum} />
              <p className="mt-2 text-xs text-faint">
                {spectrum &&
                  (mode === "playhead"
                    ? `${formatTime(spectrum.start_s)} – ${formatTime(spectrum.end_s)}, resolution ${spectrum.resolution_hz.toFixed(1)} Hz.`
                    : `Averaged over the whole file (Welch). Resolution ${spectrum.resolution_hz.toFixed(1)} Hz.`)}{" "}
                A spectrum is one moment or an average; the spectrogram above is how it changes. A peak is not
                necessarily a note.
              </p>
            </Section>

            <Section title="Measurements">
              <dl className="grid grid-cols-2 gap-x-6 gap-y-5">
                <Readout label="Duration" value={formatTime(usr.metadata.duration_s)} />
                <Readout label="Sample rate" value={(usr.metadata.sample_rate_hz / 1000).toFixed(1)} unit="kHz" />
                <Readout label="Channels" value={usr.metadata.channels === 1 ? "Mono" : usr.metadata.channels === 2 ? "Stereo" : usr.metadata.channels} />
                <Readout
                  label="Strongest peak"
                  value={spectrum?.peaks.length ? formatHz([...spectrum.peaks].sort((a, b) => b.magnitude_db - a.magnitude_db)[0].frequency_hz) : "–"}
                />
                {usr.audio_features && (
                  <>
                    <Readout label="Level" value={usr.audio_features.integrated_rms_dbfs?.toFixed(1) ?? "–"} unit="dBFS" />
                    <Readout label="Dynamic range" value={usr.audio_features.dynamic_range_db?.toFixed(1) ?? "–"} unit="dB" />
                    <Readout label="Brightness" value={formatHz(usr.audio_features.spectral_centroid.mean)} hint="spectral centroid" />
                  </>
                )}
                {usr.frequency.fundamental_frequencies?.median_hz && (
                  <Readout
                    label="Median pitch"
                    value={formatHz(usr.frequency.fundamental_frequencies.median_hz)}
                    hint={`${Math.round(usr.frequency.fundamental_frequencies.voiced_fraction * 100)}% of frames pitched`}
                  />
                )}
              </dl>
            </Section>
          </div>

          {usr.audio_features && (
            <Section title="Features over time" aside="Each line is scaled to its own range.">
              <div className="scope divide-y divide-grid">
                {(
                  [
                    ["Energy (RMS)", usr.audio_features.rms_energy, THEME.phosphor],
                    ["Brightness (centroid)", usr.audio_features.spectral_centroid, THEME.glass],
                    ["Noisiness (flatness)", usr.audio_features.spectral_flatness, THEME.red],
                    ["Onset strength", usr.audio_features.onset_strength, THEME.green],
                  ] as const
                ).map(([name, series, color]) => (
                  <div key={name} className="grid grid-cols-[9rem_1fr] items-center gap-4 px-4 py-2 sm:grid-cols-[12rem_1fr]">
                    <span className="text-sm text-muted">{name}</span>
                    <FeatureStrip values={series.values} frameRate={series.frame_rate_hz} duration={usr.metadata.duration_s} time={player.time} color={color} ariaLabel={name} />
                  </div>
                ))}
              </div>
            </Section>
          )}
        </div>
      )}
    </>
  );
}
