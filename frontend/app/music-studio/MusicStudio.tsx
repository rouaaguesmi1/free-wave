"use client";

import dynamic from "next/dynamic";
import { useEffect, useLayoutEffect, useRef, useState } from "react";

import { Transport } from "@/components/audio/Transport";
import { JobProgress } from "@/components/interface/JobProgress";
import { LabFrame } from "@/components/interface/LabFrame";
import { Button, ButtonLink, Notice, Readout, Section, Toggle } from "@/components/interface/ui";
import { PianoRoll, type NoteEdit } from "@/components/music/PianoRoll";
import { useAudioPlayer } from "@/hooks/useAudioPlayer";
import type { UsrState } from "@/hooks/useUsr";
import { api, download, type Converted } from "@/lib/api";
import { formatTime } from "@/lib/format";
import { LABS } from "@/lib/labs";
import { barAt, downbeats, midiToFrequency, midiToName, timeSignature } from "@/lib/music";
import { playNotes, type Playback } from "@/lib/synth";
import type { NoteEvent, USR } from "@/lib/usr";

const BARS_PER_PAGE = 16;

const SheetMusic = dynamic(() => import("@/components/music/SheetMusic"), {
  ssr: false,
  loading: () => <div className="h-40 rounded-[var(--radius-control)] bg-porcelain/90" aria-busy />,
});

export function MusicStudio() {
  return (
    <LabFrame title="Music Studio" purpose={LABS[1].purpose} needs={["musical"]} needsLabel="pitch tracking, note segmentation, key, chords and tempo">
      {(state) => <Studio state={state} />}
    </LabFrame>
  );
}

function Studio({ state }: { state: UsrState & { id: string } }) {
  const { id, setUsr } = state;
  const usr = state.usr!;
  const player = useAudioPlayer(api.fileUrl(id));
  const mf = usr.musical_features;
  const [listen, setListen] = useState<"recording" | "notes">("recording");
  const synth = useRef<Playback | null>(null);
  const [synthTime, setSynthTime] = useState<number | null>(null);
  // Saved corrections live in the USR beside the transcription, which is never overwritten.
  const saved = mf.edited_notes ?? null;
  const base = saved ?? mf.notes;
  // Unsaved corrections are a working copy tagged with the recording they belong to.
  const [draft, setDraft] = useState<{ id: string; notes: NoteEvent[]; edits: number } | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [saving, setSaving] = useState<{ busy: boolean; error?: string }>({ busy: false });
  const editing = draft?.id === id ? draft : null;
  const notes = editing?.notes ?? base;
  const edits = editing?.edits ?? 0;
  const [score, setScore] = useState<{ key: string; xml?: string; error?: string } | null>(null);
  const savedSig = saved ? `s${saved.length}-${saved.reduce((a, n, i) => a + n.midi * (i + 1), 0)}` : "t";
  const scoreKey = `${id}:${savedSig}:${edits}`;
  const renderBody = (format: "midi" | "musicxml" | "wav") => ({
    notes,
    format,
    bpm: mf.tempo?.bpm ?? 120,
    title: usr.metadata.source.replace(/\.[^.]+$/, "").slice(0, 100),
    instrument: "piano",
    key_tonic: mf.key?.tonic ?? null,
    key_mode: mf.key?.mode ?? null,
    meter: mf.meter ?? null,
  });

  // The score follows the corrections (debounced so a run of arrow presses renders once).
  useEffect(() => {
    if (!notes.length) return;
    let cancelled = false;
    const load = () =>
      (edits
        ? api.render(renderBody("musicxml")).then((b) => b.text())
        : fetch(api.exportUrl(id, "musicxml")).then((r) => (r.ok ? r.text() : Promise.reject(new Error(`HTTP ${r.status}`)))))
        .then((xml) => !cancelled && setScore({ key: scoreKey, xml }))
        .catch((e: Error) => !cancelled && setScore({ key: scoreKey, error: e.message }));
    const t = setTimeout(load, edits ? 300 : 0);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [scoreKey]); // eslint-disable-line react-hooks/exhaustive-deps -- notes change exactly when scoreKey does

  function applyEdit(e: NoteEdit) {
    if (selected === null) return;
    const next = [...notes];
    if (e.type === "delete") {
      next.splice(selected, 1);
      setSelected(next.length ? Math.min(selected, next.length - 1) : null);
    } else {
      const n = next[selected];
      const midi = Math.min(127, Math.max(0, n.midi + e.semitones));
      next[selected] = { ...n, midi, name: midiToName(midi), frequency_hz: +midiToFrequency(midi).toFixed(3), confidence: 1, cents_offset: 0 };
    }
    setDraft({ id, notes: next, edits: edits + 1 });
  }

  async function exportNotes(format: "midi" | "musicxml" | "wav") {
    const blob = await api.render(renderBody(format));
    download(blob, `${renderBody(format).title}${edits || saved ? "-edited" : ""}.${format === "midi" ? "mid" : format}`);
  }

  async function persist(action: () => Promise<USR["musical_features"]>) {
    setSaving({ busy: true });
    try {
      const next = await action();
      setUsr({ ...usr, musical_features: next });
      setDraft(null);
      setSelected(null);
      setSaving({ busy: false });
    } catch (e) {
      setSaving({ busy: false, error: e instanceof Error ? e.message : String(e) });
    }
  }
  const saveCorrections = () => persist(() => api.saveNotes(id, notes));
  const restoreTranscription = () => {
    if (window.confirm("Delete your saved corrections and go back to the transcription?")) persist(() => api.discardNotes(id));
  };

  // Unsaved corrections are lost on reload: ask before the tab closes.
  useEffect(() => {
    if (!edits) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [edits > 0]); // eslint-disable-line react-hooks/exhaustive-deps
  // Long scores are drawn a page of bars at a time (layout of 1000+ bars would stall the page).
  const [barCount, setBarCount] = useState(0);
  const [pageFor, setPage] = useState<{ id: string; page: number }>({ id, page: 0 });
  const pages = Math.max(1, Math.ceil(barCount / BARS_PER_PAGE));
  const page = pageFor.id === id ? Math.min(pageFor.page, pages - 1) : 0;
  const paged = barCount > BARS_PER_PAGE;
  const firstNote = notes.length ? Math.min(...notes.map((n) => n.start_s)) : 0;
  const playheadPage = Math.floor(barAt(player.time, mf.tempo?.bpm ?? 120, mf.meter, firstNote) / BARS_PER_PAGE);

  // Last rendered score, kept on screen while a newer one renders.
  const xml = score?.xml ?? null;
  const xmlError = score?.key === scoreKey ? score.error : undefined;

  // Clock for the synthesized transcription.
  useEffect(() => {
    if (synthTime === null) return;
    let raf = 0;
    const tick = () => {
      const s = synth.current;
      if (s) setSynthTime(s.offset + s.ctx.currentTime - s.startedAt);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [synthTime === null]); // eslint-disable-line react-hooks/exhaustive-deps

  // Pages stay mounted while hidden: stop the synth when this one is hidden or left.
  useLayoutEffect(() => () => synth.current?.stop(), []);

  function toggleNotes() {
    if (synth.current) {
      synth.current.stop();
      synth.current = null;
      setSynthTime(null);
      return;
    }
    player.pause();
    synth.current = playNotes(notes, "piano", player.time, () => {
      synth.current = null;
      setSynthTime(null);
    });
    setSynthTime(player.time);
  }

  const time = synthTime ?? player.time;
  const lowConfidence = notes.filter((n) => n.confidence < 0.5).length;
  // Analysed before Free-Wave read time signatures: it has a steady beat but no meter.
  const meterMissing = !mf.meter && !!mf.tempo && mf.beats_s.length >= 8;
  function readMeter() {
    if (saved && !window.confirm("Reading the time signature transcribes the notes again and replaces your saved corrections. Continue?")) return;
    setDraft(null);
    setSelected(null);
    state.analyze(["musical"], "Reading the time signature", true);
  }

  return (
    <div className="space-y-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-6">
          {listen === "recording" ? (
            <Transport player={player} title={usr.metadata.source} />
          ) : (
            <div className="flex items-center gap-4">
              <Button variant="primary" onClick={toggleNotes} disabled={!notes.length}>
                {synthTime !== null ? "Stop" : "Play the notes"}
              </Button>
              <span className="tabular text-sm text-muted">{formatTime(time)}</span>
            </div>
          )}
          <Toggle
            label="What to hear"
            value={listen}
            onChange={(v) => {
              synth.current?.stop();
              synth.current = null;
              setSynthTime(null);
              player.pause();
              setListen(v as "recording" | "notes");
            }}
            options={[
              ["recording", "Recording"],
              ["notes", edits || saved ? "Edited notes" : "Transcribed notes"],
            ]}
          />
        </div>
        <div className="flex flex-wrap gap-3">
          {edits ? (
            <>
              <Button onClick={() => exportNotes("midi")} disabled={!notes.length}>Export MIDI</Button>
              <Button onClick={() => exportNotes("musicxml")} disabled={!notes.length}>Export MusicXML</Button>
            </>
          ) : (
            <>
              <ButtonLink href={api.exportUrl(id, "midi")} download>
                Export MIDI
              </ButtonLink>
              <ButtonLink href={api.exportUrl(id, "musicxml")} download>
                Export MusicXML
              </ButtonLink>
            </>
          )}
          <Button onClick={() => exportNotes("wav")} disabled={!notes.length}>
            Export WAV
          </Button>
        </div>
      </div>

      <dl className="grid grid-cols-2 gap-x-8 gap-y-6 sm:grid-cols-3 lg:grid-cols-5">
        <Readout label="Key" value={mf.key?.label ?? "None"} confidence={mf.key?.confidence} hint={mf.key ? undefined : "not enough tonal material"} />
        <Readout
          label="Tempo"
          value={mf.tempo ? Math.round(mf.tempo.bpm) : "–"}
          unit={mf.tempo ? "BPM" : undefined}
          confidence={mf.tempo?.confidence}
          hint={mf.meter?.subdivision === "compound" ? "dotted quarters per minute" : undefined}
        />
        <Readout
          label="Time signature"
          value={mf.meter ? timeSignature(mf.meter) : "–"}
          confidence={mf.meter?.confidence}
          hint={
            mf.meter
              ? `${mf.meter.beats_per_bar} beats a bar, each split in ${mf.meter.subdivision === "compound" ? "three" : "two"}`
              : !mf.tempo
                ? "no steady beat; the score uses 4/4"
                : meterMissing
                  ? "not read yet; the score uses 4/4"
                  : "too few beats to tell; the score uses 4/4"
          }
        />
        <Readout
          label="Notes"
          value={notes.length}
          hint={edits ? `${edits} unsaved ${edits === 1 ? "correction" : "corrections"}` : saved ? "with your saved corrections" : lowConfidence ? `${lowConfidence} with low confidence` : undefined}
        />
        <Readout
          label="Tuning"
          value={mf.tuning.estimated_deviation_cents === null || mf.tuning.estimated_deviation_cents === undefined ? "–" : `${mf.tuning.estimated_deviation_cents > 0 ? "+" : ""}${mf.tuning.estimated_deviation_cents}`}
          unit="cents"
          hint={`from A4 = ${mf.tuning.a4_hz} Hz`}
        />
      </dl>

      {meterMissing && (
        <div className="space-y-3">
          <Notice>
            This recording was analysed before Free-Wave read time signatures, so the score is written in 4/4. Reading
            it transcribes the notes again, which takes a few seconds
            {saved ? " and replaces your saved corrections" : ""}.
          </Notice>
          <Button onClick={readMeter} disabled={!!state.busy}>
            {state.progress ? "Reading…" : "Read time signature"}
          </Button>
          {state.progress && <JobProgress progress={state.progress} />}
        </div>
      )}

      <Section
        title="Piano roll"
        aside={
          edits ? (
            <span className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
              {edits} unsaved {edits === 1 ? "correction" : "corrections"}
              <button className="text-phosphor underline-offset-4 hover:underline disabled:opacity-50" disabled={saving.busy} onClick={saveCorrections}>
                {saving.busy ? "Saving…" : "Save corrections"}
              </button>
              <button
                className="text-muted underline-offset-4 hover:text-porcelain hover:underline disabled:opacity-50"
                disabled={saving.busy}
                onClick={() => {
                  setDraft(null);
                  setSelected(null);
                }}
              >
                Discard changes
              </button>
            </span>
          ) : saved ? (
            <span className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
              Showing your saved corrections
              <button className="text-phosphor underline-offset-4 hover:underline disabled:opacity-50" disabled={saving.busy} onClick={restoreTranscription}>
                {saving.busy ? "Restoring…" : "Restore transcription"}
              </button>
            </span>
          ) : (
            notes.some((n) => n.voice === "accompaniment")
              ? "Melody in amber, chords and bass under it in grey. Fainter notes are less certain."
              : "Chord names on top, beats as vertical lines. Fainter notes are less certain."
          )
        }
      >
        {notes.length || edits ? (
          <PianoRoll
            notes={notes}
            chords={mf.chords}
            beats={mf.beats_s}
            downbeats={downbeats(mf.beats_s, mf.meter)}
            duration={usr.metadata.duration_s}
            time={time}
            onSeek={player.seek}
            selected={selected}
            onSelect={setSelected}
            onEdit={applyEdit}
          />
        ) : (
          <Notice>No pitched notes were found. Pure percussion and noise have no notes to transcribe.</Notice>
        )}
        {saving.error && (
          <div className="mt-3">
            <Notice tone="error">The corrections could not be saved: {saving.error}</Notice>
          </div>
        )}
        {mf.polyphony_note && <p className="mt-3 max-w-[80ch] text-xs text-faint">{mf.polyphony_note}</p>}
      </Section>

      {notes.length > 0 && (
        <Section
          title="Score"
          aside={`${timeSignature(mf.meter)} at ${Math.round(mf.tempo?.bpm ?? 120)} BPM, quantised to ${
            mf.meter?.subdivision === "compound" ? "16ths" : "16ths, or 8th-note triplets where a beat divides in three"
          }${notes.some((n) => n.voice === "accompaniment") ? ". Accompaniment on the lower staff" : ""}`}
        >
          {xmlError ? (
            <Notice tone="error">The score could not be loaded: {xmlError}</Notice>
          ) : xml ? (
            <SheetMusic
              xml={xml}
              onBars={setBarCount}
              fromBar={paged ? page * BARS_PER_PAGE + 1 : undefined}
              toBar={paged ? (page + 1) * BARS_PER_PAGE : undefined}
            />
          ) : null}
          {paged && (
            <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
              <span className="tabular text-muted">
                Bars {page * BARS_PER_PAGE + 1}–{Math.min(barCount, (page + 1) * BARS_PER_PAGE)} of {barCount.toLocaleString("en-GB")}
              </span>
              <Button variant="quiet" disabled={page === 0} onClick={() => setPage({ id, page: page - 1 })}>
                Previous bars
              </Button>
              <Button variant="quiet" disabled={page >= pages - 1} onClick={() => setPage({ id, page: page + 1 })}>
                Next bars
              </Button>
              <Button variant="quiet" disabled={playheadPage === page} onClick={() => setPage({ id, page: Math.min(playheadPage, pages - 1) })}>
                Bars at the playhead
              </Button>
            </div>
          )}
        </Section>
      )}

      <div className="grid gap-12 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <Section title="Chord timeline">
          {mf.chords.filter((c) => c.label !== "N").length ? (
            <ol className="flex flex-wrap gap-2">
              {mf.chords.map((c, i) =>
                c.label === "N" ? null : (
                  <li key={i}>
                    <button
                      onClick={() => player.seek(c.start_s)}
                      className={`rounded-full border px-3 py-1 text-sm transition-colors duration-[120ms] ${
                        time >= c.start_s && time < c.end_s ? "border-glass text-glass" : "border-grid text-porcelain hover:border-grid-strong"
                      }`}
                      style={{ opacity: 0.45 + 0.55 * c.confidence }}
                      title={`${formatTime(c.start_s)}, confidence ${Math.round(c.confidence * 100)}%`}
                    >
                      {c.label}
                    </button>
                  </li>
                ),
              )}
            </ol>
          ) : (
            <p className="text-muted">No chords detected.</p>
          )}
          {mf.key?.alternatives?.length ? (
            <p className="mt-4 text-sm text-muted">
              Other likely keys: {mf.key.alternatives.map((a) => String(a.label)).join(", ")}.
            </p>
          ) : null}
        </Section>
        <Converter />
      </div>
    </div>
  );
}

/** Note ↔ frequency ↔ MIDI calculator backed by /api/music/convert. */
function Converter() {
  const [from, setFrom] = useState<"note" | "frequency" | "midi">("note");
  const [input, setInput] = useState("A4 C4 E4 G4");
  const [rows, setRows] = useState<Converted[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run(e?: React.FormEvent) {
    e?.preventDefault();
    setError(null);
    const values = input.split(/[\s,]+/).filter(Boolean);
    if (!values.length) return;
    try {
      setRows(await api.convert(from, values));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <Section title="Convert notes and frequencies">
      <form onSubmit={run} className="flex flex-wrap items-end gap-3">
        <Toggle
          label="Convert from"
          value={from}
          onChange={(v) => setFrom(v as typeof from)}
          options={[
            ["note", "Notes"],
            ["frequency", "Hz"],
            ["midi", "MIDI"],
          ]}
        />
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          aria-label="Values to convert, separated by spaces"
          className="min-w-[12rem] flex-1 rounded-[var(--radius-control)] border border-grid bg-panel px-3 py-2 text-porcelain hover:border-grid-strong"
        />
        <Button type="submit">Convert</Button>
      </form>
      {error && <div className="mt-3"><Notice tone="error">{error}</Notice></div>}
      {rows && (
        <table className="tabular mt-4 w-full text-sm">
          <thead className="text-left text-muted">
            <tr>
              <th className="py-1.5 font-medium">Input</th>
              <th className="py-1.5 text-right font-medium">Note</th>
              <th className="py-1.5 text-right font-medium">Hz</th>
              <th className="py-1.5 text-right font-medium">MIDI</th>
              <th className="py-1.5 text-right font-medium">λ in air</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-grid border-t border-grid">
            {rows.map((r, i) => (
              <tr key={i}>
                <td className="py-1.5">{String(r.input)}</td>
                {r.error ? (
                  <td colSpan={4} className="py-1.5 text-right text-signal-red">{r.error}</td>
                ) : (
                  <>
                    <td className="py-1.5 text-right">
                      {r.note}
                      {r.cents ? <span className="text-faint"> {r.cents > 0 ? "+" : ""}{r.cents.toFixed(0)}¢</span> : null}
                    </td>
                    <td className="py-1.5 text-right">{r.frequency_hz?.toFixed(2)}</td>
                    <td className="py-1.5 text-right">{r.midi}</td>
                    <td className="py-1.5 text-right">{r.wavelength_m?.toFixed(2)} m</td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Section>
  );
}
