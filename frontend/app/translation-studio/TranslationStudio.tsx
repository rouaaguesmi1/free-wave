"use client";

import { useRouter } from "next/navigation";
import { useEffect, useLayoutEffect, useRef, useState } from "react";

import { Button, Notice, PageHeader, Section, Select, Slider, Toggle } from "@/components/interface/ui";
import { PianoRoll } from "@/components/music/PianoRoll";
import { api, download, type MappingRow, type Translation } from "@/lib/api";
import { LABS } from "@/lib/labs";
import { playNotes, PRESETS, type Playback } from "@/lib/synth";

const SCHEMES = [
  { value: "letters", label: "Letters", explain: "Each letter climbs the scale from a. Vowels are held longer, capitals are accented, punctuation rests." },
  { value: "syllables", label: "Syllables", explain: "One note per syllable. Longer syllables hold longer, and every sentence resolves on the home note." },
  { value: "ascii", label: "Character codes", explain: "Each character's code picks a scale step. Even rhythm, machine-like." },
];
const SCALES = ["major", "minor", "dorian", "pentatonic_major", "pentatonic_minor", "blues", "chromatic"];
const TONICS = ["C3", "D3", "E3", "F3", "G3", "A3", "C4", "D4", "E4", "F4", "G4", "A4", "Bb3", "Eb4"];
const SAMPLE = "Music is the arithmetic of sounds, as optics is the geometry of light.";
const DEFAULT_SYMBOLS = "* = C5\n+ = E5\n- = G4\n~ = A4\n. = rest";

export function TranslationStudio() {
  const router = useRouter();
  const [mode, setMode] = useState<"text" | "symbols">("text");
  const [text, setText] = useState(SAMPLE);
  const [scheme, setScheme] = useState("syllables");
  const [scale, setScale] = useState("pentatonic_major");
  const [tonic, setTonic] = useState("D4");
  const [bpm, setBpm] = useState(96);
  const [instrument, setInstrument] = useState("piano");
  const [symbols, setSymbols] = useState(DEFAULT_SYMBOLS);
  const [sequence, setSequence] = useState("*+-~*+-..*~+*");
  const [result, setResult] = useState<Translation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [time, setTime] = useState(0);
  const playback = useRef<Playback | null>(null);
  const [playing, setPlaying] = useState(false);

  // Translate as you type (debounced), so the score follows the text.
  useEffect(() => {
    const handle = setTimeout(async () => {
      setError(null);
      try {
        if (mode === "text") {
          if (!text.trim()) return setResult(null);
          setResult(await api.translateText({ text, scheme, scale, tonic, bpm }));
        } else {
          const mapping = parseSymbols(symbols);
          if (!sequence || !Object.keys(mapping).length) return setResult(null);
          setResult(await api.translateSymbols({ sequence, mapping, bpm, beats: 0.5 }));
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    }, 350);
    return () => clearTimeout(handle);
  }, [mode, text, scheme, scale, tonic, bpm, symbols, sequence]);

  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    const tick = () => {
      const p = playback.current;
      if (p) setTime(p.ctx.currentTime - p.startedAt);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing]);

  useLayoutEffect(() => () => playback.current?.stop(), []);

  function togglePlay() {
    if (playback.current) {
      playback.current.stop();
      playback.current = null;
      setPlaying(false);
      setTime(0);
      return;
    }
    if (!result?.notes.length) return;
    playback.current = playNotes(result.notes, instrument, 0, () => {
      playback.current = null;
      setPlaying(false);
      setTime(0);
    });
    setPlaying(true);
  }

  async function exportAs(format: "midi" | "musicxml" | "wav") {
    if (!result) return;
    setBusy(format);
    try {
      const mode = scale.includes("minor") ? "minor" : "major";
      const blob = await api.render({ notes: result.notes, format, bpm: result.bpm, title: "Free-Wave translation", instrument, key_tonic: tonic.replace(/\d+$/, ""), key_mode: mode });
      download(blob, `free-wave-translation.${format === "midi" ? "mid" : format}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }

  async function analyse() {
    if (!result) return;
    setBusy("analyse");
    try {
      const name = mode === "text" ? text.slice(0, 40).trim() : "Symbol melody";
      const usr = await api.notesToAudio(result.notes, instrument, name);
      router.push(`/music-studio?id=${usr.metadata.audio_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(null);
    }
  }

  const schemeInfo = SCHEMES.find((s) => s.value === scheme)!;

  return (
    <>
      <PageHeader title="Translation Studio" purpose={LABS[6].purpose}>
        <Toggle
          label="Translate from"
          value={mode}
          onChange={(v) => setMode(v as "text" | "symbols")}
          options={[
            ["text", "Text"],
            ["symbols", "Symbols"],
          ]}
        />
      </PageHeader>

      <div className="space-y-12">
        <div className="grid gap-10 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
          {mode === "text" ? (
            <label className="flex flex-col gap-2">
              <span className="text-sm text-muted">Text</span>
              <textarea
                value={text}
                onChange={(e) => setText(e.target.value)}
                maxLength={2000}
                rows={4}
                className="display resize-y rounded-[var(--radius-control)] border border-grid bg-transparent p-4 text-3xl leading-snug text-porcelain hover:border-grid-strong"
              />
            </label>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="flex flex-col gap-2">
                <span className="text-sm text-muted">Your alphabet, one symbol per line</span>
                <textarea
                  value={symbols}
                  onChange={(e) => setSymbols(e.target.value)}
                  rows={7}
                  className="tabular rounded-[var(--radius-control)] border border-grid bg-transparent p-3 text-porcelain hover:border-grid-strong"
                />
              </label>
              <label className="flex flex-col gap-2">
                <span className="text-sm text-muted">Sequence to play</span>
                <textarea
                  value={sequence}
                  onChange={(e) => setSequence(e.target.value)}
                  rows={7}
                  className="display rounded-[var(--radius-control)] border border-grid bg-transparent p-3 text-3xl text-porcelain hover:border-grid-strong"
                />
              </label>
            </div>
          )}

          <div className="grid content-start gap-5 sm:grid-cols-2">
            {mode === "text" && (
              <div className="sm:col-span-2">
                <Select label="Mapping" value={scheme} onChange={setScheme} options={SCHEMES.map(({ value, label }) => ({ value, label }))} />
                <p className="mt-2 text-sm text-muted">{schemeInfo.explain}</p>
              </div>
            )}
            {mode === "text" && <Select label="Scale" value={scale} onChange={setScale} options={SCALES.map((s) => ({ value: s, label: s.replace("_", " ") }))} />}
            {mode === "text" && <Select label="Home note" value={tonic} onChange={setTonic} options={TONICS.map((t) => ({ value: t, label: t }))} />}
            <Select label="Instrument" value={instrument} onChange={setInstrument} options={Object.keys(PRESETS).map((p) => ({ value: p, label: p }))} />
            <Slider label="Tempo" value={bpm} min={40} max={200} step={1} onChange={setBpm} format={(v) => `${v} BPM`} />
          </div>
        </div>

        {error && <Notice tone="error">{error}</Notice>}

        {result && (
          <>
            <Section title="Melody" aside={`${result.notes.length} notes, ${result.duration_s.toFixed(1)} s`}>
              <LeadSheet rows={result.mapping} time={time} playing={playing} />
            </Section>
            <PianoRoll notes={result.notes} duration={Math.max(result.duration_s, 0.5)} time={time} height={220} />
            <div className="flex flex-wrap gap-3">
              <Button variant="primary" onClick={togglePlay}>
                {playing ? "Stop" : "Play melody"}
              </Button>
              <Button onClick={() => exportAs("midi")} busy={busy === "midi" ? "Exporting…" : null}>
                Export MIDI
              </Button>
              <Button onClick={() => exportAs("musicxml")} busy={busy === "musicxml" ? "Exporting…" : null}>
                Export MusicXML
              </Button>
              <Button onClick={() => exportAs("wav")} busy={busy === "wav" ? "Rendering…" : null}>
                Export WAV
              </Button>
              <Button onClick={analyse} busy={busy === "analyse" ? "Rendering and analysing…" : null}>
                Analyse as a recording
              </Button>
            </div>
            <p className="max-w-[72ch] text-sm text-muted">
              Analysing renders the melody to audio, then runs the full engine on it, so you can check that the
              Music Studio hears the same notes you wrote.
            </p>
          </>
        )}
      </div>
    </>
  );
}

/** Words with their notes written above, like lyrics in a lead sheet. Rests show as gaps. */
function LeadSheet({ rows, time, playing }: { rows: MappingRow[]; time: number; playing: boolean }) {
  return (
    <div className="flex flex-wrap items-end gap-x-1 gap-y-5 border-y border-grid py-6" aria-label="Each token with the note it became">
      {rows.map((r, i) => {
        const next = rows[i + 1]?.start_s ?? Infinity;
        const sounding = playing && time >= r.start_s && time < next;
        if (r.note === null)
          return <span key={i} className="w-3" aria-hidden title={r.token === " " ? "space: rest" : `${r.token}: rest`} />;
        return (
          <span key={i} className="flex flex-col items-center px-0.5">
            <span className={`tabular text-xs ${sounding ? "text-glass" : "text-phosphor"}`}>{r.note}</span>
            <span className={`display text-2xl ${sounding ? "text-glass" : "text-porcelain"}`}>{r.token}</span>
          </span>
        );
      })}
    </div>
  );
}

function parseSymbols(text: string): Record<string, string | null> {
  const out: Record<string, string | null> = {};
  for (const line of text.split("\n")) {
    const m = /^\s*(\S+)\s*=\s*(\S+)\s*$/.exec(line);
    if (m) out[m[1]] = m[2].toLowerCase() === "rest" ? null : m[2];
  }
  return out;
}
