import type { Metadata } from "next";
import { Suspense } from "react";

import { PageLoading } from "@/components/ui";

import { Playground } from "./Playground";

export const metadata: Metadata = { title: "Playground" };

export default function Page() {
  return (
    <Suspense fallback={<PageLoading label="Loading playground" />}>
      <Playground />
    </Suspense>
  );
}
