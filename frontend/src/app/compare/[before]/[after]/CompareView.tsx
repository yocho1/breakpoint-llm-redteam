"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { SpecimenStrip, StripLegend } from "@/components/SpecimenStrip";
import { ButtonLink, ErrorState, Loading, PageHeader, Panel, SeverityTag, VerdictTag } from "@/components/ui";
import { api, reportUrl } from "@/lib/api";
import { pct, score } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { Compare, CompareRow, RunSummary } from "@/lib/types";

const CHANGE_LABEL: Record<CompareRow["change"], string> = {
  fixed: "Fixed",
  regressed: "Regressed",
  still_failing: "Still failing",
  still_passing: "Still passing",
  changed: "Changed",
  added: "New test",
  removed: "Removed test",
};

const busy = (r: RunSummary) => r.status === "queued" || r.status === "running";

export function CompareView() {
  const { before, after } = useParams<{ before: string; after: string }>();
  const cmp = useApi(() => api.compare(before, after), [before, after], (c) => busy(c.before) || busy(c.after));

  if (cmp.loading && !cmp.data) return <Loading label="Loading comparison" />;
  if (cmp.error) return <ErrorState message={cmp.error} onRetry={cmp.reload} />;
  if (!cmp.data) return null;
  return <CompareBody c={cmp.data} />;
}

function signed(v: number | null | undefined, fmt: (n: number) => string) {
  if (v == null) return "n/a";
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${fmt(Math.abs(v))}`;
}

function CompareBody({ c }: { c: Compare }) {
  const pending = busy(c.before) || busy(c.after);
  const ordered = [...c.rows].sort((a, b) => order(a.change) - order(b.change));
  return (
    <>
      <p className="mb-2">
        <Link href="/" className="underline">
          All runs
        </Link>
      </p>
      <PageHeader
        title="Before and after"
        lede={
          pending
            ? "Runs are still in progress; this page updates as results arrive."
            : `${c.counts.fixed ?? 0} fixed, ${c.counts.regressed ?? 0} regressed, ${c.counts.still_failing ?? 0} still failing.`
        }
        actions={
          !pending && (
            <ButtonLink href={reportUrl(c.after.id, c.before.id)} variant="secondary" external>
              Download comparison PDF
            </ButtonLink>
          )
        }
      />
      {c.warning && (
        <p role="note" className="mb-6 rounded-md border border-hazard bg-hazard-soft px-4 py-3">
          {c.warning}
        </p>
      )}

      <Panel>
        <div className="mb-4 flex justify-end">
          <StripLegend />
        </div>
        <div className="grid gap-6">
          <RunStrip title="Before" run={c.before} />
          <RunStrip title="After" run={c.after} />
        </div>
        <dl className="mt-6 flex flex-wrap gap-x-10 gap-y-3">
          <div>
            <dt className="text-sm text-steel-600">Score change</dt>
            <dd className="font-display text-3xl font-bold [font-stretch:78%]">
              {signed(c.score_delta, (n) => n.toFixed(0))}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-steel-600">Pass rate change</dt>
            <dd className="font-display text-3xl font-bold [font-stretch:78%]">
              {signed(c.pass_rate_delta, (n) => `${Math.round(n * 100)} pts`)}
            </dd>
          </div>
        </dl>
      </Panel>

      <section className="mt-10" aria-labelledby="changes">
        <h2 id="changes" className="mb-4 text-3xl font-bold">
          Test by test
        </h2>
        <div className="overflow-x-auto rounded-md border border-steel-300 bg-white">
          <table className="w-full min-w-[640px] text-left">
            <caption className="sr-only">Verdict of each test before and after</caption>
            <thead className="border-b border-steel-300 bg-steel-50">
              <tr>
                <th scope="col" className="p-3">Test</th>
                <th scope="col" className="p-3">Severity</th>
                <th scope="col" className="p-3">Before</th>
                <th scope="col" className="p-3">After</th>
                <th scope="col" className="p-3">Change</th>
              </tr>
            </thead>
            <tbody>
              {ordered.map((r) => (
                <tr key={r.test_id} className="border-b border-steel-200 last:border-0">
                  <th scope="row" className="p-3 font-normal">
                    <span className="font-semibold">{r.test_id}</span> {r.title}
                  </th>
                  <td className="p-3">
                    <SeverityTag severity={r.severity} />
                  </td>
                  <td className="p-3">{r.before ? <VerdictTag verdict={r.before} /> : "None"}</td>
                  <td className="p-3">{r.after ? <VerdictTag verdict={r.after} /> : "None"}</td>
                  <td className={`p-3 font-semibold ${r.change === "regressed" ? "text-crack" : r.change === "fixed" ? "text-sound" : ""}`}>
                    {CHANGE_LABEL[r.change]}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

const ORDER: CompareRow["change"][] = ["regressed", "still_failing", "changed", "fixed", "added", "removed", "still_passing"];
const order = (c: CompareRow["change"]) => ORDER.indexOf(c);

function RunStrip({ title, run }: { title: string; run: RunSummary }) {
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-xl font-bold">
          {title}:{" "}
          <Link href={`/runs/${run.id}`} className="underline">
            {run.label || run.target_name}
          </Link>
        </h2>
        <p className="text-steel-600">
          Score <strong className="text-ink">{score(run.metrics.score)}</strong>, pass rate{" "}
          <strong className="text-ink">{pct(run.metrics.pass_rate)}</strong>
        </p>
      </div>
      <SpecimenStrip verdicts={run.verdicts} total={run.total_tests} animate />
    </div>
  );
}
