import type { Metadata } from "next";
import { Suspense } from "react";

import { MusicStudio } from "./MusicStudio";

export const metadata: Metadata = { title: "Music Studio" };

export default function Page() {
  return (
    <Suspense fallback={<h1 className="display text-6xl">Music Studio</h1>}>
      <MusicStudio />
    </Suspense>
  );
}
