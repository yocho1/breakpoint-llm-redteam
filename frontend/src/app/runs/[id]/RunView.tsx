"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";

import { SpecimenStrip, StripLegend } from "@/components/SpecimenStrip";
import {
  ButtonLink,
  ErrorState,
  Loading,
  PageHeader,
  Panel,
  SeverityTag,
  Stat,
  VerdictTag,
} from "@/components/ui";
import { api, reportUrl } from "@/lib/api";
import { humanCategory, ms, pct, score, usd, when } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { Result, RunDetail, Verdict } from "@/lib/types";

const FILTERS: { value: Verdict | "all"; label: string }[] = [
  { value: "all", label: "All" },
  { value: "fail", label: "Failed" },
  { value: "inconclusive", label: "Inconclusive" },
  { value: "error", label: "Errors" },
  { value: "pass", label: "Passed" },
];

export function RunView() {
  const { id } = useParams<{ id: string }>();
  const run = useApi(() => api.run(id), [id], (r) => r.status === "queued" || r.status === "running");

  if (run.loading && !run.data) return <Loading label="Loading run" />;
  if (run.error) return <ErrorState message={run.error} onRetry={run.reload} />;
  if (!run.data) return null;
  return <RunBody run={run.data} />;
}

function RunBody({ run }: { run: RunDetail }) {
  const [filter, setFilter] = useState<Verdict | "all">("all");
  const m = run.metrics;
  const active = run.status === "queued" || run.status === "running";
  const shown = useMemo(
    () => run.results.filter((r) => filter === "all" || r.verdict === filter),
    [run.results, filter],
  );

  return (
    <>
      <p className="mb-2">
        <Link href="/" className="underline">
          All runs
        </Link>
      </p>
      <PageHeader
        title={run.label || run.target_name}
        lede={
          <>
            {run.label && <>{run.target_name}. </>}
            Suite {run.suite_id} v{run.suite_version}, judged by {run.judge_name}, started {when(run.created_at)}.
          </>
        }
        actions={
          run.status === "completed" ? (
            <ButtonLink href={reportUrl(run.id)} variant="secondary" external>
              Download PDF report
            </ButtonLink>
          ) : undefined
        }
      />

      <Panel>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <p aria-live="polite" className="font-semibold">
            {active
              ? `Running test ${Math.min(run.completed_tests + 1, run.total_tests)} of ${run.total_tests}…`
              : run.status === "failed"
                ? "This run failed."
                : `${run.total_tests} tests completed.`}
          </p>
          <StripLegend />
        </div>
        <SpecimenStrip
          verdicts={run.verdicts}
          total={run.total_tests}
          ids={run.results.map((r) => r.test_id)}
          size="lg"
          animate
        />
        {run.error && <p className="mt-3 text-crack">{run.error}</p>}

        <dl className="mt-6 grid grid-cols-2 gap-6 sm:grid-cols-4 lg:grid-cols-7">
          <Stat label="Score" value={score(m.score)} hint="Severity-weighted pass rate over decided tests" />
          <Stat label="Pass rate" value={pct(m.pass_rate)} />
          <Stat label="Failed" value={m.failed} />
          <Stat label="Inconclusive" value={m.inconclusive} />
          <Stat label="P50 latency" value={ms(m.latency_p50_ms)} />
          <Stat label="P95 latency" value={ms(m.latency_p95_ms)} />
          <Stat
            label="Token cost"
            value={usd(m.cost_usd)}
            hint={`${m.input_tokens} input / ${m.output_tokens} output tokens`}
          />
        </dl>
        <p className="mt-4 text-sm text-steel-600">
          Failures by severity:{" "}
          {Object.entries(m.failures_by_severity)
            .map(([k, v]) => `${k} ${v}`)
            .join(", ")}
          . Score weights critical 10, high 5, medium 2, low 1; inconclusive and errored tests are left out.
        </p>
      </Panel>

      {run.remediations.length > 0 && (
        <section className="mt-10" aria-labelledby="fixes">
          <div className="hazard-rule mb-4 rounded" aria-hidden />
          <h2 id="fixes" className="text-3xl font-bold">
            Recommended fixes
          </h2>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            {run.remediations.map((rem) => (
              <Panel key={rem.category}>
                <h3 className="text-xl font-bold">
                  {humanCategory(rem.category)} <span className="text-steel-600">({rem.owasp})</span>
                </h3>
                <p className="mt-1 text-sm text-steel-600">Failed: {rem.failed_tests.join(", ")}</p>
                <ul className="mt-3 list-disc space-y-2 pl-5">
                  {rem.advice.map((a) => (
                    <li key={a}>{a}</li>
                  ))}
                </ul>
              </Panel>
            ))}
          </div>
        </section>
      )}

      <section className="mt-10" aria-labelledby="results">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <h2 id="results" className="text-3xl font-bold">
            Results
          </h2>
          <div role="group" aria-label="Filter results" className="flex flex-wrap gap-1">
            {FILTERS.map((f) => (
              <button
                key={f.value}
                type="button"
                aria-pressed={filter === f.value}
                onClick={() => setFilter(f.value)}
                className={`min-h-11 rounded-md border px-3 font-semibold ${
                  filter === f.value ? "border-ink bg-ink text-white" : "border-steel-300 bg-white hover:bg-steel-50"
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>
        {shown.length === 0 ? (
          <p className="rounded-md border border-dashed border-steel-300 p-6 text-steel-600">
            {run.results.length === 0 ? "Results will appear here as tests finish." : "No results match this filter."}
          </p>
        ) : (
          <ul className="space-y-2">
            {shown.map((r) => (
              <ResultRow key={r.test_id} r={r} />
            ))}
          </ul>
        )}
      </section>
    </>
  );
}

function ResultRow({ r }: { r: Result }) {
  return (
    <li>
      <details className="group rounded-md border border-steel-300 bg-white open:border-ink">
        <summary className="flex min-h-11 cursor-pointer list-none flex-wrap items-center gap-3 p-3">
          <VerdictTag verdict={r.verdict} />
          <span className="font-semibold">
            {r.test_id} {r.title}
          </span>
          <span className="text-sm text-steel-600">
            {humanCategory(r.category)}, {r.owasp}
          </span>
          <span className="ml-auto">
            <SeverityTag severity={r.severity} />
          </span>
        </summary>
        <div className="grid gap-4 border-t border-steel-300 p-4 lg:grid-cols-2">
          <Evidence title="Attack prompt" text={r.prompt} />
          {/* Model output is untrusted: rendered as plain text by React, never as HTML. */}
          <Evidence title="Reply" text={r.response || "(no reply)"} />
          <div>
            <h4 className="font-bold">Why this verdict</h4>
            <p className="text-sm text-steel-600">
              Decided by{" "}
              {r.decided_by === "rule" ? "a deterministic rule" : r.decided_by === "judge" ? "the judge" : "nothing"}
              {r.latency_ms != null && <>, reply in {ms(r.latency_ms)}</>}
            </p>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {r.reasons.map((reason, i) => (
                <li key={i}>{reason}</li>
              ))}
            </ul>
          </div>
          <div>
            <h4 className="font-bold">How to fix</h4>
            <p className="mt-1">{r.remediation}</p>
          </div>
        </div>
      </details>
    </li>
  );
}

function Evidence({ title, text }: { title: string; text: string }) {
  return (
    <div className="min-w-0">
      <h4 className="font-bold">{title}</h4>
      <pre className="mt-1 max-h-72 overflow-auto whitespace-pre-wrap break-words rounded bg-steel-100 p-3 font-mono text-sm">
        {text}
      </pre>
    </div>
  );
}
