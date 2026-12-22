"use client";

import { useEffect, useState } from "react";

import type { Progress } from "@/hooks/useUsr";
import { formatApprox } from "@/lib/format";

/** A running engine job: what it is doing, how far along, and roughly how long is left. */
export function JobProgress({ progress }: { progress: Progress }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const elapsed = Math.max(0, (now - progress.startedAt) / 1000);
  const byStage = progress.total ? progress.done / progress.total : 0;
  const byTime = progress.estimatedS ? Math.min(0.95, elapsed / progress.estimatedS) : 0;
  const fraction = Math.max(byStage, byTime);
  const left = progress.estimatedS && progress.estimatedS >= 20 ? progress.estimatedS - elapsed : null;
  const approx = left === null ? "" : left > 0 ? ` ${formatApprox(left).replace(/^./, (c) => c.toUpperCase())} left.` : " Almost done.";

  return (
    <div className="max-w-[46ch] space-y-2" role="status">
      <div
        className="h-1 overflow-hidden rounded-full bg-grid"
        role="progressbar"
        aria-label={progress.label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(fraction * 100)}
      >
        <div className="h-full rounded-full bg-phosphor transition-[width] duration-700" style={{ width: `${Math.max(3, fraction * 100)}%` }} />
      </div>
      <p className="text-sm text-muted">
        {progress.label}.{approx}
      </p>
    </div>
  );
}
