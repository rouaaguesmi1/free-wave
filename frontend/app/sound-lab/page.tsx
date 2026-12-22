import type { Metadata } from "next";
import { Suspense } from "react";

import { SoundLab } from "./SoundLab";

export const metadata: Metadata = { title: "Sound Lab" };

export default function Page() {
  return (
    <Suspense fallback={<h1 className="display text-6xl">Sound Lab</h1>}>
      <SoundLab />
    </Suspense>
  );
}
