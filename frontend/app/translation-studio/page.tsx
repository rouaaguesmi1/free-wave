import type { Metadata } from "next";
import { Suspense } from "react";

import { TranslationStudio } from "./TranslationStudio";

export const metadata: Metadata = { title: "Translation Studio" };

export default function Page() {
  return (
    <Suspense fallback={<h1 className="display text-6xl">Translation Studio</h1>}>
      <TranslationStudio />
    </Suspense>
  );
}
