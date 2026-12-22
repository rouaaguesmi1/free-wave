import type { Metadata } from "next";
import { Suspense } from "react";

import { VisualUniverse } from "./VisualUniverse";

export const metadata: Metadata = { title: "Visual Universe" };

export default function Page() {
  return (
    <Suspense fallback={<h1 className="display text-6xl">Visual Universe</h1>}>
      <VisualUniverse />
    </Suspense>
  );
}
