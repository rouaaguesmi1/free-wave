import type { Metadata } from "next";
import { Suspense } from "react";

import { WaveLab } from "./WaveLab";

export const metadata: Metadata = { title: "Wave Lab" };

export default function Page() {
  return (
    <Suspense fallback={<h1 className="display text-6xl">Wave Lab</h1>}>
      <WaveLab />
    </Suspense>
  );
}
