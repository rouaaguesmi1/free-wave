"use client";

import type { OpenSheetMusicDisplay } from "opensheetmusicdisplay";
import { useEffect, useRef, useState } from "react";

type Props = {
  xml: string;
  /** First and last bar to draw (1-based, inclusive). Long scores are drawn a page at a time. */
  fromBar?: number;
  toBar?: number;
  /** Called with the score's bar count once it has been read. */
  onBars?: (bars: number) => void;
};

/** Renders MusicXML with OpenSheetMusicDisplay on a porcelain "paper" sheet: the one light surface
 *  in the app, because a score is paper. Loaded with next/dynamic (OSMD touches `window` on import). */
export default function SheetMusic({ xml, fromBar, toBar, onBars }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const osmd = useRef<OpenSheetMusicDisplay | null>(null);
  const [loadedXml, setLoadedXml] = useState<string | null>(null);
  const [error, setError] = useState<{ xml: string; message: string } | null>(null);
  const reportBars = useRef(onBars);
  useEffect(() => {
    reportBars.current = onBars;
  }, [onBars]);

  // Parse once per score...
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const { OpenSheetMusicDisplay } = await import("opensheetmusicdisplay");
      if (cancelled || !host.current) return;
      host.current.innerHTML = "";
      const sheet = new OpenSheetMusicDisplay(host.current, {
        autoResize: true,
        backend: "svg",
        drawTitle: false,
        drawComposer: false,
        drawCredits: false,
        drawPartNames: false,
        defaultColorMusic: "#1b2238",
      });
      try {
        await sheet.load(xml);
        if (cancelled) return;
        osmd.current = sheet;
        reportBars.current?.(sheet.Sheet.SourceMeasures.length);
        setLoadedXml(xml);
      } catch (e) {
        if (!cancelled) setError({ xml, message: e instanceof Error ? e.message : "The score could not be read." });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [xml]);

  // ...and lay out only the bars on show: layout is the slow part of a long score.
  useEffect(() => {
    const sheet = osmd.current;
    if (!sheet || loadedXml !== xml) return;
    try {
      sheet.setOptions({ drawFromMeasureNumber: fromBar ?? 1, drawUpToMeasureNumber: toBar ?? Number.MAX_SAFE_INTEGER });
      sheet.render();
    } catch (e) {
      console.error(e);
    }
  }, [loadedXml, xml, fromBar, toBar]);

  if (error?.xml === xml) return <p className="text-sm text-signal-red">The score could not be drawn: {error.message}</p>;
  return <div ref={host} className="rounded-[var(--radius-control)] bg-porcelain px-2 py-4 text-ink" aria-label="Sheet music" role="img" />;
}
