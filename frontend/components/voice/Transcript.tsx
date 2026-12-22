"use client";

import { Fragment, memo, useEffect, useRef } from "react";

import { formatTime } from "@/lib/format";
import type { SpeechSegment } from "@/lib/usr";
import { joinsPrevious } from "@/lib/voice";

type Props = {
  segments: SpeechSegment[];
  /** Segment and word (index within the segment) being spoken, or -1. */
  activeSegment: number;
  activeWord: number;
  playing: boolean;
  onSeek: (t: number) => void;
};

/** The transcript, following playback. Faint words were heard with low confidence; click a word
 *  (or a timestamp, with the keyboard) to play from there. */
export function Transcript({
  segments,
  activeSegment,
  activeWord,
  playing,
  onSeek,
}: Props) {
  const box = useRef<HTMLDivElement>(null);

  // Keep the spoken line in view while playing, without moving the page itself.
  useEffect(() => {
    if (!playing || activeSegment < 0 || !box.current) return;
    const el = box.current.querySelector<HTMLElement>(
      `[data-segment="${activeSegment}"]`,
    );
    if (!el) return;
    const top = el.offsetTop - box.current.offsetTop;
    const { scrollTop, clientHeight } = box.current;
    if (top < scrollTop || top + el.offsetHeight > scrollTop + clientHeight) {
      box.current.scrollTo({
        top: Math.max(0, top - clientHeight / 3),
        behavior: "smooth",
      });
    }
  }, [activeSegment, playing]);

  return (
    <div
      ref={box}
      className="relative max-h-[26rem] space-y-3 overflow-y-auto pr-2"
      aria-label="Transcript"
    >
      {segments.map((s, i) => (
        <Segment
          key={i}
          index={i}
          segment={s}
          activeWord={i === activeSegment ? activeWord : -1}
          onSeek={onSeek}
        />
      ))}
    </div>
  );
}

const Segment = memo(function Segment({
  index,
  segment,
  activeWord,
  onSeek,
}: {
  index: number;
  segment: SpeechSegment;
  activeWord: number;
  onSeek: (t: number) => void;
}) {
  return (
    <p
      data-segment={index}
      className="grid grid-cols-[3.5rem_1fr] gap-3 leading-relaxed"
    >
      <button
        onClick={() => onSeek(segment.start_s)}
        className="tabular self-start pt-0.5 text-left text-xs text-faint hover:text-porcelain"
        aria-label={`Play from ${formatTime(segment.start_s)}`}
      >
        {formatTime(segment.start_s).replace(/\.\d$/, "")}
      </button>
      <span
        className="text-porcelain"
        onClick={(e) => {
          const t = (e.target as HTMLElement).dataset.t;
          if (t) onSeek(Number(t));
        }}
      >
        {segment.words.length
          ? segment.words.map((w, k) => (
              <Fragment key={k}>
                {k > 0 && !joinsPrevious(w.text) ? " " : ""}
                <span
                  data-t={w.start_s}
                  aria-current={k === activeWord ? "true" : undefined}
                  title={`${formatTime(w.start_s)}, ${Math.round(w.confidence * 100)} % confidence`}
                  className={`cursor-pointer rounded-sm transition-colors duration-[120ms] hover:text-phosphor ${
                    k === activeWord
                      ? "text-glass underline decoration-glass underline-offset-4"
                      : ""
                  }`}
                  style={
                    k === activeWord
                      ? undefined
                      : { opacity: 0.45 + 0.55 * w.confidence }
                  }
                >
                  {w.text}
                </span>
              </Fragment>
            ))
          : segment.text}
      </span>
    </p>
  );
});
