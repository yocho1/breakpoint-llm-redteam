import type { Metadata } from "next";
import { Suspense } from "react";

import { PageLoading } from "@/components/ui";

import { JudgeView } from "./JudgeView";

export const metadata: Metadata = { title: "Judge accuracy" };

export default function Page() {
  return (
    <Suspense fallback={<PageLoading label="Loading judge results" />}>
      <JudgeView />
    </Suspense>
  );
}
