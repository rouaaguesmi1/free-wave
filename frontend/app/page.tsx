import Link from "next/link";

import { HeroScope } from "@/components/visualizations/HeroScope";
import { LABS } from "@/lib/labs";

import { Recent } from "./Recent";

export default function Home() {
  return (
    <div className="space-y-16 md:space-y-24">
      <section className="grid items-end gap-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div>
          <h1 className="display text-[56px] md:text-[72px]">See what you hear.</h1>
          <p className="mt-5 max-w-[46ch] text-[21px] leading-snug text-muted">
            Free-Wave turns a sound into its physics, its notes, its instruments and its mood, and lets you rebuild
            it from any of them.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              href="/sound-lab"
              className="rounded-[var(--radius-control)] bg-phosphor px-4 py-2.5 text-sm font-semibold text-ink hover:bg-[#f7c97f]"
            >
              Analyse a recording
            </Link>
            <Link
              href="/wave-lab"
              className="rounded-[var(--radius-control)] border border-grid px-4 py-2.5 text-sm font-semibold text-porcelain hover:border-grid-strong hover:bg-panel"
            >
              Build a wave
            </Link>
          </div>
        </div>
        <HeroScope />
      </section>

      <section className="grid gap-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div>
          <h2 className="display text-4xl">One sound, seven ways in</h2>
          <p className="mt-3 max-w-[40ch] text-muted">
            Every lab reads the same analysis of your recording, the Universal Sound Representation, so moving between
            them never loses information.
          </p>
        </div>
        <ul className="divide-y divide-grid border-y border-grid">
          {LABS.map((lab) => (
            <li key={lab.href}>
              <Link href={lab.href} className="group grid grid-cols-[3rem_1fr] items-baseline gap-x-4 py-4 sm:grid-cols-[3rem_11rem_1fr]">
                <svg viewBox="0 0 40 16" className="h-4 w-10 self-center" aria-hidden>
                  <path d={lab.glyph} fill="none" strokeWidth={1.4} strokeLinecap="round" strokeLinejoin="round" className="stroke-faint transition-colors duration-[120ms] group-hover:stroke-phosphor" />
                </svg>
                <span className="font-semibold text-porcelain group-hover:text-phosphor">{lab.name}</span>
                <span className="col-start-2 text-sm text-muted sm:col-start-3">{lab.purpose}</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <Recent />
    </div>
  );
}
