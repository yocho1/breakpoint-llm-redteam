import type { Metadata } from "next";
import { Suspense } from "react";

import { Loading } from "@/components/ui";

import { SuiteView } from "./SuiteView";

export const metadata: Metadata = { title: "Test suite" };

export default function Page() {
  return (
    <Suspense fallback={<Loading label="Loading suite" />}>
      <SuiteView />
    </Suspense>
  );
}
