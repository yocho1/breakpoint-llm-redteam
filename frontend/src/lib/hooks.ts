"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "./api";

export type AsyncState<T> = { data: T | null; error: string | null; loading: boolean; reload: () => void };

/** Fetch on mount; optionally keep polling while `poll(data)` returns true. */
export function useApi<T>(fn: () => Promise<T>, deps: unknown[], poll?: (data: T) => boolean, intervalMs = 1000) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);
  const fnRef = useRef(fn);
  const pollRef = useRef(poll);
  useEffect(() => {
    fnRef.current = fn;
    pollRef.current = poll;
  });

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const load = async () => {
      try {
        const result = await fnRef.current();
        if (cancelled) return;
        setData(result);
        setError(null);
        setLoading(false);
        if (pollRef.current?.(result)) timer = setTimeout(load, intervalMs);
      } catch (e) {
        if (cancelled) return;
        setError(e instanceof ApiError ? e.message : "Unexpected error.");
        setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick, intervalMs]);

  const reload = useCallback(() => {
    setLoading(true);
    setTick((t) => t + 1);
  }, []);

  return { data, error, loading, reload } satisfies AsyncState<T>;
}
