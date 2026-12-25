import { Suspense } from "react";

import { Loading } from "@/components/ui";

import { Dashboard } from "./Dashboard";

export default function Page() {
  return (
    <Suspense fallback={<Loading label="Loading runs" />}>
      <Dashboard />
    </Suspense>
  );
}
