import type { Metadata } from "next";
import { Suspense } from "react";

import { Loading } from "@/components/ui";

import { TargetsView } from "./TargetsView";

export const metadata: Metadata = { title: "Targets" };

export default function Page() {
  return (
    <Suspense fallback={<Loading label="Loading targets" />}>
      <TargetsView />
    </Suspense>
  );
}
