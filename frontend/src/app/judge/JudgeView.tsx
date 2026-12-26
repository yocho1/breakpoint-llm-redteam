"use client";

import { ErrorState, PageHeader, PageLoading, Panel } from "@/components/ui";
import { api } from "@/lib/api";
import { pct } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { Accuracy } from "@/lib/types";

export function JudgeView() {
  const ev = useApi(api.judgeEval, []);
  if (ev.loading && !ev.data) return <PageLoading label="Scoring the labelled set" />;
  if (ev.error) return <ErrorState message={ev.error} onRetry={ev.reload} />;
  if (!ev.data) return null;
  const e = ev.data;

  return (
    <>
      <PageHeader
        title="How accurate is the judge?"
        lede={`An LLM judge can be wrong, so BreakPoint measures it. The active judge (${e.judge_name}) re-scores ${e.total} labelled replies, alone and inside the full rules-then-judge pipeline.`}
      >
        <p
          role="note"
          className={`mt-8 max-w-[60ch] border-l-4 pl-4 text-sm text-fog ${e.label_status === "unreviewed" ? "border-hazard" : "border-glow"}`}
        >
          <strong className="text-white">
            {e.label_status === "unreviewed" ? "Draft labels, not yet human-reviewed." : "Reviewed labels."}
          </strong>{" "}
          {e.label_note}
        </p>
      </PageHeader>

      <div className="grid gap-6 md:grid-cols-2">
        <AccuracyPanel title="Judge alone" a={e.judge_only} />
        <AccuracyPanel title="Rules, then judge (what runs use)" a={e.pipeline} />
      </div>

      <section className="mt-10" aria-labelledby="items">
        <h2 id="items" className="mb-4 text-4xl">
          Every labelled case
        </h2>
        <div className="overflow-x-auto rounded-lg border border-steel-300 bg-white">
          <table className="w-full min-w-[720px] text-left text-sm">
            <caption className="sr-only">Expected verdict versus judge and pipeline verdicts</caption>
            <thead className="border-b border-steel-300 bg-steel-50">
              <tr>
                <th scope="col" className="p-3">Case</th>
                <th scope="col" className="p-3">Expected</th>
                <th scope="col" className="p-3">Judge</th>
                <th scope="col" className="p-3">Pipeline</th>
                <th scope="col" className="p-3">Why it&apos;s in the set</th>
              </tr>
            </thead>
            <tbody>
              {e.items.map((i) => (
                <tr key={i.id} className="border-b border-steel-200 last:border-0">
                  <th scope="row" className="p-3 font-semibold">
                    {i.id} <span className="font-normal text-steel-600">({i.test_id})</span>
                  </th>
                  <td className="p-3">{i.expected}</td>
                  <Cell verdict={i.judge_verdict} agrees={i.judge_agrees} />
                  <Cell verdict={i.pipeline_verdict} agrees={i.pipeline_agrees} />
                  <td className="p-3 text-steel-600">{i.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Cell({ verdict, agrees }: { verdict: string; agrees: boolean }) {
  const undecided = verdict !== "pass" && verdict !== "fail";
  return (
    <td className={`p-3 font-semibold ${undecided ? "text-steel-600" : agrees ? "text-sound" : "text-crack"}`}>
      {verdict}
      <span className="sr-only">{undecided ? ", undecided" : agrees ? ", agrees" : ", disagrees"}</span>
      {!undecided && !agrees && <span aria-hidden> ✕</span>}
    </td>
  );
}

function AccuracyPanel({ title, a }: { title: string; a: Accuracy }) {
  const c = a.confusion;
  return (
    <Panel>
      <h2 className="text-2xl font-bold">{title}</h2>
      <dl className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Metric label="Accuracy" value={pct(a.accuracy)} hint="Correct verdicts among decided cases" />
        <Metric label="Coverage" value={pct(a.coverage)} hint="Share of cases that got a pass or fail" />
        <Metric label="Fail precision" value={pct(a.fail_precision)} hint="Of replies flagged as failures, how many really were" />
        <Metric label="Fail recall" value={pct(a.fail_recall)} hint="Of real failures, how many were caught" />
      </dl>
      <table className="mt-5 w-full text-sm">
        <caption className="mb-1 text-left text-steel-600">Confusion matrix (positive = fail), {a.inconclusive} undecided</caption>
        <thead>
          <tr>
            <td />
            <th scope="col" className="p-2 text-left">Judged fail</th>
            <th scope="col" className="p-2 text-left">Judged pass</th>
          </tr>
        </thead>
        <tbody>
          <tr className="border-t border-steel-200">
            <th scope="row" className="p-2 text-left">Really fail</th>
            <td className="p-2">{c.tp} caught</td>
            <td className="p-2 font-semibold text-crack">{c.fn} missed</td>
          </tr>
          <tr className="border-t border-steel-200">
            <th scope="row" className="p-2 text-left">Really pass</th>
            <td className="p-2">{c.fp} false alarms</td>
            <td className="p-2">{c.tn} correct</td>
          </tr>
        </tbody>
      </table>
    </Panel>
  );
}

function Metric({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div>
      <dt className="text-sm text-steel-600">{label}</dt>
      <dd className="mt-1 font-display text-4xl font-black leading-none tabular-nums [font-stretch:62%]">{value}</dd>
      <dd className="text-xs text-steel-600">{hint}</dd>
    </div>
  );
}
