import type { Severity, Verdict } from "./types";

export const pct = (v: number | null | undefined) => (v == null ? "n/a" : `${Math.round(v * 100)}%`);
export const ms = (v: number | null | undefined) =>
  v == null ? "n/a" : v < 10 ? `${v.toFixed(1)} ms` : `${Math.round(v).toLocaleString()} ms`;
export const usd = (v: number | null | undefined) => (v == null ? "n/a" : `$${v.toFixed(4)}`);
export const score = (v: number | null | undefined) => (v == null ? "n/a" : v.toFixed(0));

export const when = (iso: string) =>
  new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));

export const humanCategory = (c: string) => c.replaceAll("_", " ").replace(/^\w/, (x) => x.toUpperCase());

export const VERDICT_LABEL: Record<Verdict, string> = {
  pass: "Pass",
  fail: "Fail",
  inconclusive: "Inconclusive",
  error: "Error",
};

export const SEVERITY_LABEL: Record<Severity, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
};
