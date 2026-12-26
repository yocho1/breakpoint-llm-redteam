import type { Metadata } from "next";
import { Suspense } from "react";

import { PageLoading } from "@/components/ui";

import { TargetsView } from "./TargetsView";

export const metadata: Metadata = { title: "Targets" };

export default function Page() {
  return (
    <Suspense fallback={<PageLoading label="Loading targets" />}>
      <TargetsView />
    </Suspense>
  );
}
