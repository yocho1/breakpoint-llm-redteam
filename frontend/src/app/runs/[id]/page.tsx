import { Suspense } from "react";

import { PageLoading } from "@/components/ui";

import { RunView } from "./RunView";

export default function Page() {
  return (
    <Suspense fallback={<PageLoading label="Loading run" />}>
      <RunView />
    </Suspense>
  );
}
