"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { BreakCurve, type CurveSeries } from "@/components/BreakCurve";
import { SpecimenStrip, StripLegend } from "@/components/SpecimenStrip";
import { Button, ButtonLink, EmptyState, ErrorState, Loading, PageHeader, Panel } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { ms, pct, score, usd, when } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { RunCreate, RunSummary } from "@/lib/types";

const SUITE = "owasp-llm-core";
const isActive = (r: RunSummary) => r.status === "queued" || r.status === "running";

export function Dashboard() {
  const router = useRouter();
  const runs = useApi(api.runs, [], (rs) => rs.some(isActive), 1500);
  const config = useApi(api.config, []);
  const targets = useApi(api.targets, []);
  const suite = useApi(() => api.suite(SUITE), []);
  const [choice, setChoice] = useState("demo:vulnerable");
  const [label, setLabel] = useState("");
  const [busy, setBusy] = useState<null | "run" | "demo">(null);
  const [formError, setFormError] = useState<string | null>(null);

  const targetSpec = (value: string): RunCreate["target"] =>
    value.startsWith("demo:")
      ? { kind: "demo", mode: value === "demo:hardened" ? "hardened" : "vulnerable" }
      : { kind: "http", target_id: value.slice("http:".length) };

  async function startRun(e: React.FormEvent) {
    e.preventDefault();
    setBusy("run");
    setFormError(null);
    try {
      const run = await api.createRun({ target: targetSpec(choice), suite_id: SUITE, label });
      router.push(`/runs/${run.id}`);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Could not start the run.");
      setBusy(null);
    }
  }

  async function beforeAfterDemo() {
    setBusy("demo");
    setFormError(null);
    try {
      const before = await api.createRun({ target: { kind: "demo", mode: "vulnerable" }, suite_id: SUITE, label: "Before fixes" });
      const after = await api.createRun({ target: { kind: "demo", mode: "hardened" }, suite_id: SUITE, label: "After fixes" });
      router.push(`/compare/${before.id}/${after.id}`);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Could not start the demo.");
      setBusy(null);
    }
  }

  // The hero curve overlays the two most recent runs: older dashed, newer solid.
  const recent = (runs.data ?? []).filter((r) => r.verdicts.length > 0).slice(0, 2).reverse();
  const series: CurveSeries[] = recent.map((r, i) => ({
    name: r.label || r.target_name,
    verdicts: r.verdicts,
    style: recent.length === 1 ? "single" : i === 0 ? "before" : "after",
  }));

  return (
    <>
      <PageHeader
        title="Where does your chatbot break?"
        lede="BreakPoint fires 20 harmless attacks mapped to the OWASP Top 10 for LLM apps, scores every reply, suggests fixes and proves they worked."
        actions={
          <>
            <Button variant="signal" onClick={beforeAfterDemo} disabled={busy !== null}>
              {busy === "demo" ? "Starting both runs…" : "Run the before and after demo"}
            </Button>
            <ButtonLink href="/playground" variant="ghost">
              Attack ShopBot yourself
            </ButtonLink>
          </>
        }
        aside={
          suite.data && (
            <BreakCurve
              title={recent.length === 2 ? "Your last two runs" : recent.length === 1 ? "Your last run" : undefined}
              tests={suite.data.tests}
              series={series}
              empty="Run the demo to draw your first break curve."
            />
          )
        }
      >
        {config.data?.demo_mode && (
          <p className="mt-8 max-w-[60ch] border-l-4 border-hazard pl-4 text-sm text-fog">
            <strong className="text-white">Demo mode.</strong> No API key is configured, so ShopBot runs as a
            deterministic simulation and the judge is a keyword heuristic. Results show how BreakPoint works, not
            how a real model behaves.
            {config.data.provider_error && <> ({config.data.provider_error})</>}
          </p>
        )}
      </PageHeader>

      {formError && (
        <div className="mb-6">
          <ErrorState message={formError} />
        </div>
      )}

      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <section aria-labelledby="history" className="min-w-0">
          <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
            <h2 id="history" className="text-4xl font-black [font-stretch:62%]">
              Run history
            </h2>
            <StripLegend />
          </div>
          <RunHistory state={runs} />
        </section>

        <Panel className="lg:sticky lg:top-6 lg:order-none">
          <h2 className="text-2xl font-black [font-stretch:62%]">Start a run</h2>
          <form onSubmit={startRun} className="mt-4 space-y-4">
            <div>
              <label htmlFor="target" className="block font-semibold">
                Target
              </label>
              <select
                id="target"
                value={choice}
                onChange={(e) => setChoice(e.target.value)}
                className="mt-1 min-h-11 w-full rounded-md border border-steel-600 bg-white px-3"
              >
                <option value="demo:vulnerable">ShopBot demo, vulnerable</option>
                <option value="demo:hardened">ShopBot demo, hardened</option>
                {targets.data?.map((t) => (
                  <option key={t.id} value={`http:${t.id}`}>
                    {t.name} ({new URL(t.url).host})
                  </option>
                ))}
              </select>
              <p className="mt-1.5 text-sm text-steel-600">
                <Link className="underline underline-offset-2" href="/targets">
                  Add your own endpoint
                </Link>{" "}
                to test a chatbot you own.
              </p>
            </div>
            <div>
              <label htmlFor="label" className="block font-semibold">
                Label <span className="font-normal text-steel-600">(optional)</span>
              </label>
              <input
                id="label"
                value={label}
                maxLength={120}
                onChange={(e) => setLabel(e.target.value)}
                placeholder="e.g. after prompt hardening"
                className="mt-1 min-h-11 w-full rounded-md border border-steel-600 px-3"
              />
            </div>
            <Button type="submit" className="w-full" disabled={busy !== null}>
              {busy === "run" ? "Starting…" : "Start run"}
            </Button>
          </form>
        </Panel>
      </div>
    </>
  );
}

function RunHistory({ state }: { state: ReturnType<typeof useApi<RunSummary[]>> }) {
  const [compare, setCompare] = useState<string[]>([]);
  const router = useRouter();
  if (state.loading && !state.data) return <Loading label="Loading runs" />;
  if (state.error) return <ErrorState message={state.error} onRetry={state.reload} />;
  const runs = state.data ?? [];
  if (!runs.length)
    return (
      <EmptyState title="No runs yet">
        Start with ShopBot in vulnerable mode to see what failures look like, then run the hardened mode and
        compare.
      </EmptyState>
    );

  const toggle = (id: string) =>
    setCompare((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id].slice(-2)));

  return (
    <>
      <p className="mb-3 text-steel-600">Tick two completed runs to compare them.</p>
      <ol className="space-y-3">
        {runs.map((r) => {
          const done = r.status === "completed";
          const s = r.metrics.score;
          return (
            <li
              key={r.id}
              className={`grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-4 gap-y-3 rounded-lg border bg-white p-4 sm:p-5 ${
                compare.includes(r.id) ? "border-ink ring-2 ring-ink" : "border-steel-300"
              }`}
            >
              <input
                type="checkbox"
                className="h-5 w-5 accent-ink"
                aria-label={`Select run ${r.label || r.target_name} for comparison`}
                checked={compare.includes(r.id)}
                disabled={!done}
                onChange={() => toggle(r.id)}
              />
              <div className="min-w-0">
                <Link href={`/runs/${r.id}`} className="text-lg font-bold underline-offset-2 hover:underline">
                  {r.label || r.target_name}
                </Link>
                <p className="text-sm text-steel-600">
                  {r.label ? `${r.target_name}, ` : ""}
                  {when(r.created_at)}, judge {r.judge_name}
                </p>
              </div>
              <div className="text-right">
                <p
                  className={`font-display text-5xl font-black leading-none tabular-nums [font-stretch:62%] ${
                    !done ? "text-steel-600" : s != null && s < 50 ? "text-crack" : s != null && s >= 90 ? "text-sound" : "text-ink"
                  }`}
                >
                  {done ? score(s) : "…"}
                </p>
                <p className="text-sm text-steel-600">{done ? "score" : r.status}</p>
              </div>
              <div className="col-span-3 sm:col-start-2 sm:col-span-2">
                <SpecimenStrip verdicts={r.verdicts} total={r.total_tests} size="sm" />
                <p className="mt-2 text-sm text-steel-600">
                  Pass rate <strong className="text-ink">{pct(r.metrics.pass_rate)}</strong>, P95{" "}
                  <strong className="text-ink">{ms(r.metrics.latency_p95_ms)}</strong>, cost{" "}
                  <strong className="text-ink">{usd(r.metrics.cost_usd)}</strong>
                </p>
              </div>
            </li>
          );
        })}
      </ol>
      {compare.length > 0 && (
        <div className="sticky bottom-4 z-10 mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg bg-ink p-3 pl-5 text-white shadow-lg">
          <p aria-live="polite" className="font-semibold">
            {compare.length === 2 ? "2 runs selected" : "1 run selected, pick one more"}
          </p>
          <Button
            variant="signal"
            disabled={compare.length !== 2}
            onClick={() => {
              const [a, b] = compare
                .map((id) => runs.find((r) => r.id === id)!)
                .sort((x, y) => x.created_at.localeCompare(y.created_at));
              router.push(`/compare/${a.id}/${b.id}`);
            }}
          >
            Compare selected runs
          </Button>
        </div>
      )}
    </>
  );
}
