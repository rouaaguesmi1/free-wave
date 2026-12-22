import type { Metadata } from "next";
import { Suspense } from "react";

import { EmotionLab } from "./EmotionLab";

export const metadata: Metadata = { title: "Emotion Lab" };

export default function Page() {
  return (
    <Suspense fallback={<h1 className="display text-6xl">Emotion Lab</h1>}>
      <EmotionLab />
    </Suspense>
  );
}
