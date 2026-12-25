import { Suspense } from "react";

import { Loading } from "@/components/ui";

import { RunView } from "./RunView";

export default function Page() {
  return (
    <Suspense fallback={<Loading label="Loading run" />}>
      <RunView />
    </Suspense>
  );
}
