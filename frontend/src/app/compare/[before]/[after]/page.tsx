import { Suspense } from "react";

import { PageLoading } from "@/components/ui";

import { CompareView } from "./CompareView";

export default function Page() {
  return (
    <Suspense fallback={<PageLoading label="Loading comparison" />}>
      <CompareView />
    </Suspense>
  );
}
