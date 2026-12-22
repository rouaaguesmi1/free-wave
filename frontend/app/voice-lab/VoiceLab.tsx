"use client";

import { useEffect, useMemo, useState } from "react";

import { Transport } from "@/components/audio/Transport";
import { JobProgress } from "@/components/interface/JobProgress";
import { LabFrame } from "@/components/interface/LabFrame";
import {
  Button,
  ButtonLink,
  Notice,
  Readout,
  Section,
  Select,
} from "@/components/interface/ui";
import { IntonationTrace } from "@/components/voice/IntonationTrace";
import { Transcript } from "@/components/voice/Transcript";
import { VowelChart } from "@/components/voice/VowelChart";
import { useAudioPlayer } from "@/hooks/useAudioPlayer";
import type { UsrState } from "@/hooks/useUsr";
import { api, type SpeechEngines, type WhisperModel } from "@/lib/api";
import { formatTime } from "@/lib/format";
import { VOICE_LAB } from "@/lib/labs";
import {
  frequencyToNote,
  ROLL_WHOLE_UP_TO_S,
  ROLL_WINDOW_S,
  rollView,
} from "@/lib/music";
import type { USR, VowelPoint } from "@/lib/usr";
import {
  contourSummary,
  flattenWords,
  languageName,
  SPEECH_LANGUAGES,
  variationWord,
  wordAt,
} from "@/lib/voice";

export function VoiceLab() {
  return (
    <LabFrame
      title="Voice Lab"
      purpose={VOICE_LAB.purpose}
      needs={["voice"]}
      needsLabel="pitch tracking and the voice measurements (pitch, phrases, vowels and pace)"
      intake
    >
      {(state) => <Lab state={state} />}
    </LabFrame>
  );
}

function Lab({ state }: { state: UsrState & { id: string } }) {
  const usr = state.usr!;
  const v = usr.voice!;
  const player = useAudioPlayer(api.fileUrl(state.id));
  const duration = usr.metadata.duration_s;
  const view = rollView(duration, player.time);
  const end = Math.min(duration, view.start + view.span);

  const segments = useMemo(() => usr.speech?.segments ?? [], [usr.speech]);
  const { words, segmentOf, firstWord } = useMemo(() => {
    const flat = flattenWords(segments);
    const first: number[] = [];
    flat.segmentOf.forEach((s, i) => {
      if (first[s] === undefined) first[s] = i;
    });
    return { ...flat, firstWord: first };
  }, [segments]);
  const active = wordAt(words, player.time);
  const activeSegment = active >= 0 ? segmentOf[active] : -1;
  const current =
    player.playing || player.time > 0
      ? vowelAt(v.vowel_points, player.time)
      : null;

  return (
    <div className="space-y-14">
      <div className="space-y-4">
        <IntonationTrace
          track={usr.frequency.fundamental_frequencies ?? null}
          medianHz={v.pitch?.median_hz ?? null}
          phrases={v.phrases}
          pauses={v.pauses}
          words={words}
          activeWord={active}
          view={view}
          time={player.time}
          duration={duration}
          onSeek={player.seek}
        />
        <div className="flex flex-wrap items-center justify-between gap-4">
          <Transport player={player} title={usr.metadata.source} />
          {duration > ROLL_WHOLE_UP_TO_S && (
            <p className="tabular flex items-center gap-4 text-sm text-muted">
              Showing {formatTime(view.start)} to {formatTime(end)} of{" "}
              {formatTime(duration)}
              <button
                className="text-phosphor underline-offset-4 hover:underline disabled:text-faint disabled:no-underline"
                disabled={view.start <= 0}
                onClick={() =>
                  player.seek(Math.max(0, view.start - ROLL_WINDOW_S))
                }
              >
                Earlier
              </button>
              <button
                className="text-phosphor underline-offset-4 hover:underline disabled:text-faint disabled:no-underline"
                disabled={end >= duration}
                onClick={() =>
                  player.seek(Math.min(duration, view.start + ROLL_WINDOW_S))
                }
              >
                Later
              </button>
            </p>
          )}
        </div>
        <p className="max-w-[70ch] text-sm text-muted">
          The amber line is the pitch of the voice in semitones around its own
          median; shaded bands are phrases, and the arrows show phrase endings
          that rise or fall.{" "}
          {v.phrases.length > 0 &&
            `Phrase endings: ${contourSummary(v.phrases)}.`}
        </p>
      </div>

      <div className="grid grid-cols-1 gap-12 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <Section
          title="What was said"
          aside={
            usr.speech
              ? transcriptAside(usr)
              : "Speech to text, on this machine"
          }
        >
          <SpeechPanel
            state={state}
            usr={usr}
            transcript={
              usr.speech && (
                <Transcript
                  segments={segments}
                  activeSegment={activeSegment}
                  activeWord={
                    active >= 0 ? active - firstWord[activeSegment] : -1
                  }
                  playing={player.playing}
                  onSeek={player.seek}
                />
              )
            }
          />
        </Section>

        <Section
          title="Voice"
          aside="Measured from the sound, not about the speaker"
        >
          <VoiceReadings usr={usr} />
        </Section>
      </div>

      <div className="grid grid-cols-1 gap-12 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <Section
          title="Vowels"
          aside="First two resonances of each clear vowel frame"
        >
          <VowelChart
            points={v.vowel_points}
            formants={v.formants ?? null}
            current={current}
          />
          <p className="mt-3 max-w-[62ch] text-xs text-faint">
            Amber dots are this voice; the ring is its median. Symbols mark
            where vowels of adult speakers of American English fall on average
            (Hillenbrand et al., 1995). Every vocal tract shifts them, so
            compare shapes, not exact positions.
          </p>
        </Section>
        <Section title="How these are measured">
          <ul className="space-y-3 text-sm text-muted">
            {v.notes.map((n) => (
              <li key={n} className="max-w-[60ch]">
                {n}
              </li>
            ))}
          </ul>
        </Section>
      </div>
    </div>
  );
}

function transcriptAside(usr: USR): string {
  const sp = usr.speech!;
  const lang = languageName(sp.language);
  return sp.language_confidence === null
    ? `Whisper ${sp.model}, ${lang} as chosen`
    : `Whisper ${sp.model}, ${lang} detected (${Math.round(sp.language_confidence * 100)} %)`;
}

/** The vowel frame nearest the playhead, if one is within 80 ms. */
function vowelAt(points: VowelPoint[], t: number): VowelPoint | null {
  let lo = 0;
  let hi = points.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (points[mid].time_s < t) lo = mid + 1;
    else hi = mid;
  }
  const near = [points[lo - 1], points[lo]]
    .filter(Boolean)
    .sort((a, b) => Math.abs(a.time_s - t) - Math.abs(b.time_s - t))[0];
  return near && Math.abs(near.time_s - t) < 0.08 ? near : null;
}

const MODEL_TEXT: Record<WhisperModel, string> = {
  tiny: "Tiny: fastest, rough",
  base: "Base: good for clear English",
  small: "Small: best, also outside English",
};

function SpeechPanel({
  state,
  usr,
  transcript,
}: {
  state: UsrState & { id: string };
  usr: USR;
  transcript: React.ReactNode;
}) {
  const [engines, setEngines] = useState<SpeechEngines | null>(null);
  const [engineError, setEngineError] = useState<string | null>(null);
  const [model, setModel] = useState<WhisperModel>(
    usr.speech ? (usr.speech.model as WhisperModel) : "base",
  );
  const [language, setLanguage] = useState("");
  const running = state.progress?.kind === "speech";

  // Re-read after a transcription: a model may have been downloaded meanwhile.
  useEffect(() => {
    let cancelled = false;
    api
      .speechEngines()
      .then((e) => !cancelled && setEngines(e))
      .catch((e: Error) => !cancelled && setEngineError(e.message));
    return () => {
      cancelled = true;
    };
  }, [usr.speech]);

  if (engineError) return <Notice tone="error">{engineError}</Notice>;
  if (engines && !engines.available) {
    return (
      <div className="max-w-[60ch] space-y-3 text-sm text-muted">
        <p className="text-porcelain">
          Speech to text is an optional engine, and it is not installed on this
          server.
        </p>
        <p>
          Install it once (about 400 MB, no PyTorch), then restart the engine.
          Audio never leaves this machine; the Whisper model you pick downloads
          once, the first time it is used.
        </p>
        <pre className="overflow-x-auto rounded-[var(--radius-control)] border border-grid bg-screen px-3 py-2 text-porcelain">
          cd backend{"\n"}pip install -r requirements-speech.txt
        </pre>
      </div>
    );
  }

  const options = (engines?.models ?? []).map((m) => ({
    value: m.name,
    label: `${MODEL_TEXT[m.name]} (${m.size_mb} MB${m.downloaded ? "" : ", downloads once"})`,
  }));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end gap-4">
        <Select
          label="Model"
          value={model}
          onChange={(m) => setModel(m as WhisperModel)}
          options={
            options.length
              ? options
              : [{ value: "base", label: MODEL_TEXT.base }]
          }
        />
        <Select
          label="Language"
          value={language}
          onChange={setLanguage}
          options={SPEECH_LANGUAGES}
        />
        <Button
          variant={usr.speech ? "quiet" : "primary"}
          busy={running ? "Transcribing…" : null}
          disabled={!!state.busy || !engines}
          onClick={() => state.transcribe(model, language || null)}
        >
          {usr.speech ? "Transcribe again" : "Transcribe speech"}
        </Button>
      </div>
      {running && state.progress && <JobProgress progress={state.progress} />}
      {usr.speech ? (
        usr.speech.segments.length ? (
          <>
            {transcript}
            <div className="flex flex-wrap items-center gap-3">
              <ButtonLink href={api.transcriptUrl(state.id, "txt")} download>
                Export text
              </ButtonLink>
              <ButtonLink href={api.transcriptUrl(state.id, "srt")} download>
                Export subtitles (SRT)
              </ButtonLink>
              <ButtonLink href={api.transcriptUrl(state.id, "vtt")} download>
                Export WebVTT
              </ButtonLink>
            </div>
            <p className="max-w-[62ch] text-xs text-faint">{usr.speech.note}</p>
          </>
        ) : (
          <Notice>
            Whisper heard no speech in this recording. If someone is speaking,
            try the small model, or choose the language.
          </Notice>
        )
      ) : (
        !running && (
          <p className="max-w-[60ch] text-sm text-muted">
            Whisper writes down what is said, with the time of every word, on
            this machine: the recording is never sent anywhere. Choose the
            language if you know it; detection can be wrong on short or accented
            speech.
          </p>
        )
      )}
    </div>
  );
}

function VoiceReadings({ usr }: { usr: USR }) {
  const v = usr.voice!;
  const p = v.pitch;
  const note = p ? frequencyToNote(p.median_hz) : null;
  return (
    <dl className="grid grid-cols-2 gap-x-8 gap-y-7">
      {p ? (
        <>
          <Readout
            label="Speaking pitch"
            value={Math.round(p.median_hz)}
            unit="Hz"
            confidence={p.confidence}
            hint={note ? `Median, near the note ${note.name}` : "Median"}
          />
          <Readout
            label="Pitch range"
            value={`${Math.round(p.low_hz)} to ${Math.round(p.high_hz)}`}
            unit="Hz"
            hint={`${p.range_semitones.toFixed(1)} semitones, 5th to 95th percentile`}
          />
          <Readout
            label="Pitch variation"
            value={`±${p.variability_semitones.toFixed(1)}`}
            unit="semitones"
            hint={variationWord(p.variability_semitones)}
          />
        </>
      ) : (
        <div className="col-span-2">
          <Notice>
            No steady voiced pitch was found, so there is no pitch reading.
            Whispered or very noisy speech has none.
          </Notice>
        </div>
      )}
      <Readout
        label="Speaking rate"
        value={v.rate.articulation_rate.toFixed(1)}
        unit="syllables/s"
        confidence={v.rate.confidence}
        hint={`${v.rate.syllables} syllables; ${v.rate.speech_rate.toFixed(1)}/s including pauses`}
      />
      <Readout
        label="Pauses"
        value={v.rate.pause_count}
        hint={`${v.rate.pause_total_s.toFixed(1)} s in total, each 0.25 s or longer`}
      />
      <Readout
        label="Phrases"
        value={v.phrases.length}
        hint={
          v.phrases.length ? `Endings: ${contourSummary(v.phrases)}` : undefined
        }
      />
      {v.formants ? (
        <div className="col-span-2">
          <Readout
            label="Vowel resonances (formants)"
            value={`F1 ${Math.round(v.formants.f1_hz)}, F2 ${Math.round(v.formants.f2_hz)}${v.formants.f3_hz ? `, F3 ${Math.round(v.formants.f3_hz)}` : ""}`}
            unit="Hz"
            confidence={v.formants.confidence}
            hint={`Medians over ${v.formants.frames} clear vowel frames`}
          />
        </div>
      ) : null}
    </dl>
  );
}
