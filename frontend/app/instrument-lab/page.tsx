import type { Metadata } from "next";
import { Suspense } from "react";

import { InstrumentLab } from "./InstrumentLab";

export const metadata: Metadata = { title: "Instrument Lab" };

export default function Page() {
  return (
    <Suspense fallback={<h1 className="display text-6xl">Instrument Lab</h1>}>
      <InstrumentLab />
    </Suspense>
  );
}
