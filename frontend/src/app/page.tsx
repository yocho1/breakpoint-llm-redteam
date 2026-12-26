import { Suspense } from "react";

import { PageLoading } from "@/components/ui";

import { Dashboard } from "./Dashboard";

export default function Page() {
  return (
    <Suspense fallback={<PageLoading label="Loading runs" />}>
      <Dashboard />
    </Suspense>
  );
}
