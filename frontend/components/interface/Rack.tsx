"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { LABS } from "@/lib/labs";

/** The equipment rack: one slot per lab, each with its own signal glyph.
 *  Below `lg` it is a horizontal strip; edge arrows show (and scroll to) labs that are off-screen. */
export function Rack() {
  const pathname = usePathname();
  const strip = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState({ left: false, right: false });

  useEffect(() => {
    const el = strip.current;
    if (!el) return;
    const update = () => {
      const scrollable = el.scrollWidth - el.clientWidth > 2;
      setMore({ left: scrollable && el.scrollLeft > 2, right: scrollable && el.scrollLeft < el.scrollWidth - el.clientWidth - 2 });
    };
    // ResizeObserver also reports once on observe, which gives the initial state.
    const ro = new ResizeObserver(update);
    ro.observe(el);
    el.addEventListener("scroll", update, { passive: true });
    return () => {
      ro.disconnect();
      el.removeEventListener("scroll", update);
    };
  }, []);

  // Keep the current lab visible in the strip after navigating.
  useEffect(() => {
    const el = strip.current;
    if (!el || el.scrollWidth <= el.clientWidth) return;
    el.querySelector<HTMLElement>('[aria-current="page"]')?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [pathname]);

  const nudge = (dir: 1 | -1) => strip.current?.scrollBy({ left: dir * strip.current.clientWidth * 0.7, behavior: "smooth" });

  return (
    <nav aria-label="Labs" className="relative lg:sticky lg:top-0 lg:h-dvh lg:w-60 lg:shrink-0 lg:border-r border-b lg:border-b-0 border-grid bg-ink">
      <div ref={strip} className="flex items-center gap-6 overflow-x-auto px-4 py-3 [scrollbar-width:none] lg:block lg:overflow-visible lg:px-5 lg:py-8">
        <Link href="/" className="shrink-0 lg:mb-10 lg:block" aria-current={pathname === "/" ? "page" : undefined}>
          <span className="display text-3xl text-porcelain lg:text-4xl">Free-Wave</span>
        </Link>
        <ul className="flex gap-1 lg:flex-col lg:gap-0.5">
          {LABS.map((lab) => {
            const active = pathname.startsWith(lab.href);
            return (
              <li key={lab.href} className="shrink-0">
                <Link
                  href={lab.href}
                  aria-current={active ? "page" : undefined}
                  className={`group relative flex items-center gap-3 rounded-[var(--radius-control)] px-3 py-2 text-sm transition-colors duration-[120ms] ${
                    active ? "bg-panel text-porcelain" : "text-muted hover:text-porcelain"
                  }`}
                >
                  {active && <span aria-hidden className="absolute left-0 top-2 bottom-2 hidden w-0.5 rounded-full bg-phosphor lg:block" />}
                  <svg viewBox="0 0 40 16" className="hidden h-4 w-10 shrink-0 lg:block" aria-hidden>
                    <path
                      d={lab.glyph}
                      fill="none"
                      strokeWidth={1.4}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className={active ? "stroke-phosphor" : "stroke-faint group-hover:stroke-muted"}
                    />
                  </svg>
                  <span className="whitespace-nowrap">{lab.name}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      </div>
      {/* Pointer shortcuts only: keyboard focus already scrolls each link into view. */}
      {more.left && (
        <button
          tabIndex={-1}
          aria-hidden
          onClick={() => nudge(-1)}
          className="absolute inset-y-0 left-0 flex w-10 items-center justify-center border-r border-grid bg-ink text-muted hover:text-porcelain lg:hidden"
        >
          <ChevronLeft size={18} />
        </button>
      )}
      {more.right && (
        <button
          tabIndex={-1}
          aria-hidden
          onClick={() => nudge(1)}
          className="absolute inset-y-0 right-0 flex w-10 items-center justify-center border-l border-grid bg-ink text-muted hover:text-porcelain lg:hidden"
        >
          <ChevronRight size={18} />
        </button>
      )}
    </nav>
  );
}
