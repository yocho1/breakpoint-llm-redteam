import { Suspense } from "react";

import { Loading } from "@/components/ui";

import { CompareView } from "./CompareView";

export default function Page() {
  return (
    <Suspense fallback={<Loading label="Loading comparison" />}>
      <CompareView />
    </Suspense>
  );
}
