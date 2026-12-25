"use client";

import { ErrorState } from "@/components/ui";

export default function Error({ reset }: { error: Error; reset: () => void }) {
  return <ErrorState message="This page hit an unexpected error." onRetry={reset} />;
}
