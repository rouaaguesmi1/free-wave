export function formatDuration(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return "0:00";
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function formatTime(seconds: number): string {
  return `${formatDuration(seconds)}.${String(Math.floor((seconds % 1) * 10))}`;
}

export function formatHz(hz: number): string {
  if (!Number.isFinite(hz)) return "–";
  if (hz < 1000) return `${Math.round(hz)} Hz`;
  const k = hz / 1000;
  return `${Number(k.toFixed(k >= 10 ? 1 : 2))} kHz`; // 10 kHz, 2.5 kHz, 1.25 kHz
}

export function formatPercent(x: number): string {
  return `${Math.round(x * 100)}%`;
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
}

/** A rough duration for estimates: "under a minute", "about 4 min", "about 1 h 10 min". */
export function formatApprox(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 50) return "under a minute";
  const m = Math.round(seconds / 60);
  if (m < 60) return `about ${m} min`;
  return `about ${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`;
}
