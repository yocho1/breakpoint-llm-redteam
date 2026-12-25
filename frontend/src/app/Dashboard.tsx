"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { SpecimenStrip, StripLegend } from "@/components/SpecimenStrip";
import { Button, EmptyState, ErrorState, Loading, PageHeader, Panel } from "@/components/ui";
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

  return (
    <>
      <PageHeader
        title="Where does your chatbot break?"
        lede="BreakPoint fires 20 harmless attacks mapped to the OWASP Top 10 for LLM apps, scores every reply, suggests fixes and proves they worked with a before and after comparison."
      />

      {config.data?.demo_mode && (
        <p className="mb-6 rounded-md border border-hazard bg-hazard-soft px-4 py-3">
          <strong>Demo mode.</strong> No API key is configured, so ShopBot runs as a deterministic simulation
          and the judge is a keyword heuristic. Results show how BreakPoint works, not how a real model behaves.
          {config.data.provider_error && <> ({config.data.provider_error})</>}
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-[1.1fr_1fr]">
        <Panel>
          <h2 className="text-2xl font-bold">See it in one click</h2>
          <p className="mt-2 text-steel-600">
            Run the suite against ShopBot in vulnerable mode, then again with the recommended fixes applied, and
            compare the two.
          </p>
          <Button className="mt-4" onClick={beforeAfterDemo} disabled={busy !== null}>
            {busy === "demo" ? "Starting both runs…" : "Run the before and after demo"}
          </Button>
        </Panel>

        <Panel>
          <h2 className="text-2xl font-bold">Start a run</h2>
          <form onSubmit={startRun} className="mt-3 space-y-3">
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
              <p className="mt-1 text-sm text-steel-600">
                <Link className="underline" href="/targets">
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
            <Button type="submit" disabled={busy !== null}>
              {busy === "run" ? "Starting…" : "Start run"}
            </Button>
          </form>
        </Panel>
      </div>
      {formError && (
        <div className="mt-4">
          <ErrorState message={formError} />
        </div>
      )}

      <section className="mt-12" aria-labelledby="history">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <h2 id="history" className="text-3xl font-bold">
            Run history
          </h2>
          <StripLegend />
        </div>
        <RunHistory state={runs} />
      </section>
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
      <p className="mb-3 text-steel-600">Tick two completed runs to compare them, older one first.</p>
      <ol className="space-y-3">
        {runs.map((r) => (
          <li key={r.id} className="rounded-md border border-steel-300 bg-white p-4">
            <div className="flex flex-wrap items-start gap-4">
              <input
                type="checkbox"
                className="mt-1 h-5 w-5 accent-ink"
                aria-label={`Select run ${r.label || r.target_name} for comparison`}
                checked={compare.includes(r.id)}
                disabled={r.status !== "completed"}
                onChange={() => toggle(r.id)}
              />
              <div className="min-w-0 flex-1">
                <Link href={`/runs/${r.id}`} className="text-lg font-bold underline-offset-2 hover:underline">
                  {r.label || r.target_name}
                </Link>
                <p className="text-sm text-steel-600">
                  {r.label ? `${r.target_name}, ` : ""}
                  {when(r.created_at)}, suite v{r.suite_version}, judge {r.judge_name}
                </p>
                <div className="mt-3">
                  <SpecimenStrip verdicts={r.verdicts} total={r.total_tests} size="sm" />
                </div>
              </div>
              <dl className="grid grid-cols-4 gap-x-5 gap-y-1 text-sm sm:text-right">
                <div>
                  <dt className="text-steel-600">Score</dt>
                  <dd className="font-bold">{r.status === "completed" ? score(r.metrics.score) : r.status}</dd>
                </div>
                <div>
                  <dt className="text-steel-600">Pass rate</dt>
                  <dd className="font-bold">{pct(r.metrics.pass_rate)}</dd>
                </div>
                <div>
                  <dt className="text-steel-600">P95</dt>
                  <dd className="font-bold">{ms(r.metrics.latency_p95_ms)}</dd>
                </div>
                <div>
                  <dt className="text-steel-600">Cost</dt>
                  <dd className="font-bold">{usd(r.metrics.cost_usd)}</dd>
                </div>
              </dl>
            </div>
          </li>
        ))}
      </ol>
      <div className="sticky bottom-4 mt-4 flex justify-end">
        <Button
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
    </>
  );
}
