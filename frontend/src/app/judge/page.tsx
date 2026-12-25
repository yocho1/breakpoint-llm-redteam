import type { Metadata } from "next";
import { Suspense } from "react";

import { Loading } from "@/components/ui";

import { JudgeView } from "./JudgeView";

export const metadata: Metadata = { title: "Judge accuracy" };

export default function Page() {
  return (
    <Suspense fallback={<Loading label="Loading judge results" />}>
      <JudgeView />
    </Suspense>
  );
}
