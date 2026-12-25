import type { Metadata } from "next";
import { Suspense } from "react";

import { Loading } from "@/components/ui";

import { Playground } from "./Playground";

export const metadata: Metadata = { title: "Playground" };

export default function Page() {
  return (
    <Suspense fallback={<Loading label="Loading playground" />}>
      <Playground />
    </Suspense>
  );
}
