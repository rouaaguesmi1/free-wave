/** Small shared primitives. Styling follows docs/design-system.md. */

import Link from "next/link";
import type { ButtonHTMLAttributes, ReactNode } from "react";

import { formatPercent } from "@/lib/format";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "quiet" | "danger"; busy?: string | null };

export function Button({ variant = "quiet", busy, children, className = "", disabled, ...rest }: ButtonProps) {
  const base =
    "inline-flex items-center justify-center gap-2 rounded-[var(--radius-control)] px-3.5 py-2 text-sm font-semibold transition-colors duration-[120ms] disabled:cursor-not-allowed disabled:opacity-50";
  const styles = {
    primary: "bg-phosphor text-ink hover:bg-[#f7c97f]",
    quiet: "border border-grid text-porcelain hover:border-grid-strong hover:bg-panel",
    danger: "border border-grid text-signal-red hover:border-signal-red",
  }[variant];
  return (
    <button className={`${base} ${styles} ${className}`} disabled={disabled || !!busy} aria-busy={!!busy} {...rest}>
      {busy ?? children}
    </button>
  );
}

export function ButtonLink({ href, children, download }: { href: string; children: ReactNode; download?: boolean }) {
  const cls =
    "inline-flex items-center gap-2 rounded-[var(--radius-control)] border border-grid px-3.5 py-2 text-sm font-semibold text-porcelain transition-colors duration-[120ms] hover:border-grid-strong hover:bg-panel";
  if (download || href.startsWith("http")) {
    return (
      <a href={href} className={cls} download={download}>
        {children}
      </a>
    );
  }
  return (
    <Link href={href} className={cls}>
      {children}
    </Link>
  );
}

/** Title + one-line purpose; optional controls on the right. */
export function PageHeader({ title, purpose, children }: { title: string; purpose: string; children?: ReactNode }) {
  return (
    <header className="mb-8 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
      <div>
        <h1 className="display text-5xl md:text-6xl">{title}</h1>
        <p className="mt-3 max-w-[62ch] text-base text-muted">{purpose}</p>
      </div>
      {children && <div className="flex flex-wrap items-center gap-3">{children}</div>}
    </header>
  );
}

/** A measured value: label above, value with unit, optional confidence. */
export function Readout({
  label,
  value,
  unit,
  confidence,
  hint,
}: {
  label: string;
  value: ReactNode;
  unit?: string;
  confidence?: number | null;
  hint?: string;
}) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="mt-1 flex items-baseline gap-1.5">
        <span className="tabular truncate text-[21px] font-medium text-porcelain">{value}</span>
        {unit && <span className="text-sm text-muted">{unit}</span>}
      </dd>
      {confidence !== undefined && confidence !== null && <Confidence value={confidence} />}
      {hint && <p className="mt-1 text-xs text-faint">{hint}</p>}
    </div>
  );
}

/** Confidence uses porcelain opacity, not a traffic light: low confidence is not an error. */
export function Confidence({ value, label = "confidence" }: { value: number; label?: string }) {
  const v = Math.max(0, Math.min(1, value));
  return (
    <div className="mt-1.5 flex items-center gap-2" title={`${label} ${formatPercent(v)}`}>
      <div className="h-1 w-16 overflow-hidden rounded-full bg-grid" aria-hidden>
        <div className="h-full rounded-full bg-porcelain" style={{ width: `${v * 100}%`, opacity: 0.35 + 0.65 * v }} />
      </div>
      <span className="tabular text-xs text-faint">
        {formatPercent(v)} {label}
      </span>
    </div>
  );
}

export function Notice({ tone = "info", children }: { tone?: "info" | "error"; children: ReactNode }) {
  return (
    <p
      role={tone === "error" ? "alert" : undefined}
      className={`max-w-[70ch] border-l-2 pl-3 text-sm leading-relaxed ${
        tone === "error" ? "border-signal-red text-signal-red" : "border-grid-strong text-muted"
      }`}
    >
      {children}
    </p>
  );
}

/** A titled region inside a lab. No box by default: only displays get a frame. */
export function Section({ title, aside, children, className = "" }: { title: string; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={className}>
      <div className="mb-3 flex flex-col gap-1 sm:flex-row sm:items-baseline sm:justify-between sm:gap-4">
        <h2 className="shrink-0 text-base font-semibold text-porcelain">{title}</h2>
        {aside && <div className="text-sm text-muted">{aside}</div>}
      </div>
      {children}
    </section>
  );
}

export function Select({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm text-muted">
      {label}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="max-w-full rounded-[var(--radius-control)] border border-grid bg-panel px-2.5 py-2 text-porcelain hover:border-grid-strong"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}

export function Slider({
  label,
  value,
  min,
  max,
  step,
  onChange,
  format,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  format?: (v: number) => string;
}) {
  return (
    <label className="flex flex-col gap-1.5 text-sm text-muted">
      <span className="flex justify-between gap-3">
        <span>{label}</span>
        <span className="tabular text-porcelain">{format ? format(value) : value}</span>
      </span>
      <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
    </label>
  );
}

export function Toggle({
  value,
  options,
  onChange,
  label,
}: {
  value: string;
  options: [string, string][];
  onChange: (v: string) => void;
  label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-full border border-grid p-0.5">
      {options.map(([v, text]) => (
        <button
          key={v}
          role="radio"
          aria-checked={value === v}
          onClick={() => onChange(v)}
          className={`rounded-full px-3 py-1 text-xs font-medium transition-colors duration-[120ms] ${
            value === v ? "bg-panel text-phosphor" : "text-muted hover:text-porcelain"
          }`}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

export function Placeholder({ h }: { h: number }) {
  return <div className="scope" style={{ height: h }} aria-busy />;
}
