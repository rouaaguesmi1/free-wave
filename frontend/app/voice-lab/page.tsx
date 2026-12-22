import type { Metadata } from "next";
import { Suspense } from "react";

import { VoiceLab } from "./VoiceLab";

export const metadata: Metadata = { title: "Voice Lab" };

export default function Page() {
  return (
    <Suspense fallback={<h1 className="display text-6xl">Voice Lab</h1>}>
      <VoiceLab />
    </Suspense>
  );
}
