import "@fontsource/instrument-serif/400-italic.css";
import "@fontsource-variable/instrument-sans";
import "./globals.css";

import type { Metadata } from "next";

import { Rack } from "@/components/interface/Rack";

export const metadata: Metadata = {
  title: { default: "Free-Wave", template: "%s | Free-Wave" },
  description: "Analyse, translate, compose and visualise sound: waveforms, notes, instruments and mood.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="antialiased">
      <body className="min-h-dvh lg:flex">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:bg-panel focus:px-3 focus:py-2">
          Skip to content
        </a>
        <Rack />
        <main id="main" className="min-w-0 flex-1 px-5 py-8 md:px-10 lg:px-14 lg:py-12">
          <div className="mx-auto max-w-[1180px]">{children}</div>
        </main>
      </body>
    </html>
  );
}
