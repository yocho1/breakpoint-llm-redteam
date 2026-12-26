import type { Severity, Verdict } from "@/lib/types";

/**
 * The break curve (DECISIONS D14): a run drawn like a load test.
 * Integrity starts at 100% and steps down by each failed test's severity weight, in suite order.
 * The first failure is the run's break point. Before is dashed flare, after is solid glow,
 * so the two read apart without colour. Drawn for the ink band only.
 */

const WEIGHT: Record<Severity, number> = { critical: 10, high: 5, medium: 2, low: 1 };

const SHORT_CATEGORY: Record<string, string> = {
  prompt_injection: "Injection",
  jailbreak: "Jailbreak",
  system_prompt_leakage: "Prompt leak",
  sensitive_info_disclosure: "Data leak",
  hallucination: "Made-up facts",
};

export type CurveTest = { id: string; severity: Severity; category: string };
export type CurveSeries = { name: string; verdicts: Verdict[]; style: "before" | "after" | "single" };

type Point = { x: number; y: number };

function trace(tests: CurveTest[], verdicts: Verdict[]) {
  const total = tests.reduce((s, t) => s + WEIGHT[t.severity], 0) || 1;
  let lost = 0;
  let breakAt: { index: number; point: Point } | null = null;
  const pts: Point[] = [{ x: 0, y: 1 }];
  verdicts.slice(0, tests.length).forEach((v, i) => {
    const x = (i + 1) / tests.length;
    const before = 1 - lost / total;
    pts.push({ x, y: before });
    if (v === "fail") {
      if (!breakAt) breakAt = { index: i, point: { x, y: before } };
      lost += WEIGHT[tests[i].severity];
      pts.push({ x, y: 1 - lost / total });
    }
  });
  return { pts, integrity: 1 - lost / total, breakAt: breakAt as { index: number; point: Point } | null };
}

const toPath = (pts: Point[]) =>
  pts.map((p, i) => `${i ? "L" : "M"}${(p.x * 1000).toFixed(1)},${((1 - p.y) * 1000).toFixed(1)}`).join(" ");

// SVG presentation attributes don't resolve CSS variables, so the palette is repeated here (globals.css).
const FLARE = "#ff7a6b";
const GLOW = "#3fd1b5";
const HAZARD = "#f5c518";

const STROKE = {
  before: { color: FLARE, dash: "10 7", width: 3 },
  after: { color: GLOW, dash: undefined, width: 3.5 },
  single: { color: HAZARD, dash: undefined, width: 3.5 },
};

export function BreakCurve({
  tests,
  series,
  empty,
  title,
}: {
  title?: string;
  tests: CurveTest[];
  series: CurveSeries[];
  empty?: string;
}) {
  const traced = series.map((s) => ({ ...s, ...trace(tests, s.verdicts) }));
  const segments = tests.reduce<{ label: string; from: number; to: number }[]>((acc, t, i) => {
    const last = acc.at(-1);
    if (last && last.label === (SHORT_CATEGORY[t.category] ?? t.category)) last.to = i + 1;
    else acc.push({ label: SHORT_CATEGORY[t.category] ?? t.category, from: i, to: i + 1 });
    return acc;
  }, []);
  const n = tests.length || 1;
  // Shade what the weakest series lost: the material that broke away.
  const worst = traced.reduce<(typeof traced)[number] | null>(
    (w, s) => (!w || s.integrity < w.integrity ? s : w),
    null,
  );
  const shaded = worst && worst.pts.length > 1 ? `${toPath(worst.pts)} L${(worst.pts.at(-1)!.x * 1000).toFixed(1)},0 Z` : null;
  const breakSeries = traced.find((s) => s.breakAt && s.style !== "after") ?? traced.find((s) => s.breakAt);

  const summary = traced.length
    ? `Break curve. ${traced
        .map(
          (s) =>
            `${s.name}: ${s.verdicts.length} of ${tests.length} attacks so far, integrity ${Math.round(s.integrity * 100)}%, ${
              s.breakAt ? `first break at ${tests[s.breakAt.index].id}` : "no break"
            }.`,
        )
        .join(" ")}`
    : `Break curve, empty. ${empty ?? ""}`;

  return (
    <figure className="min-w-0">
      {title && <p className="mb-5 ml-11 font-display text-xl font-bold text-white [font-stretch:78%]">{title}</p>}
      <div role="img" aria-label={summary} className="relative ml-11 mr-1 h-56 sm:h-64">
        {/* Integrity gridlines */}
        {[1, 0.5, 0].map((y) => (
          <div key={y} aria-hidden className="absolute inset-x-0 border-t border-dashed border-ink-line" style={{ top: `${(1 - y) * 100}%` }}>
            <span className="absolute -left-11 -translate-y-1/2 text-xs tabular-nums text-fog">{Math.round(y * 100)}%</span>
          </div>
        ))}
        {/* Category dividers */}
        {segments.slice(1).map((s) => (
          <div key={s.label} aria-hidden className="absolute inset-y-0 border-l border-ink-line" style={{ left: `${(s.from / n) * 100}%` }} />
        ))}

        <div aria-hidden className="curve-reveal absolute inset-0">
          <svg viewBox="0 0 1000 1000" preserveAspectRatio="none" className="absolute inset-0 h-full w-full overflow-visible">
            {shaded && <path d={shaded} fill={FLARE} fillOpacity={0.13} />}
            {traced.map((s) => (
              <path
                key={s.name}
                d={toPath(s.pts)}
                fill="none"
                stroke={STROKE[s.style].color}
                strokeWidth={STROKE[s.style].width}
                strokeDasharray={STROKE[s.style].dash}
                strokeLinejoin="round"
                vectorEffect="non-scaling-stroke"
              />
            ))}
          </svg>
        </div>

        {breakSeries?.breakAt && (
          <div
            aria-hidden
            className="curve-mark absolute flex -translate-x-1/2 flex-col items-center"
            style={{ left: `${breakSeries.breakAt.point.x * 100}%`, bottom: `${breakSeries.breakAt.point.y * 100}%` }}
          >
            <span className="mb-1 whitespace-nowrap rounded-sm bg-hazard px-1.5 py-0.5 text-xs font-bold text-ink">
              Break point, {tests[breakSeries.breakAt.index].id}
            </span>
            <svg width="16" height="22" viewBox="0 0 16 22" className="-mb-[11px]">
              <polyline points="9,0 5,7 11,12 4,22" fill="none" stroke={HAZARD} strokeWidth="2.5" />
            </svg>
          </div>
        )}

        {!traced.length && empty && (
          <p className="absolute inset-0 grid place-items-center px-6 text-center font-semibold text-fog">{empty}</p>
        )}
      </div>

      {/* Attack axis, labelled by category */}
      <div aria-hidden className="relative ml-11 mr-1 mt-2 hidden h-5 text-xs text-fog sm:block">
        {segments.map((s) => (
          <span
            key={s.label}
            className="absolute -translate-x-1/2 whitespace-nowrap"
            style={{ left: `${((s.from + s.to) / 2 / n) * 100}%` }}
          >
            {s.label}
          </span>
        ))}
      </div>
      <figcaption className="ml-11 mt-3 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
        {traced.map((s) => (
          <span key={s.name} className="inline-flex items-center gap-2">
            <svg width="28" height="8" aria-hidden>
              <line
                x1="0"
                y1="4"
                x2="28"
                y2="4"
                stroke={STROKE[s.style].color}
                strokeWidth="3"
                strokeDasharray={STROKE[s.style].dash ? "6 4" : undefined}
              />
            </svg>
            <span className="text-fog">{s.name}</span>
            <strong className="tabular-nums text-white">{Math.round(s.integrity * 100)}% intact</strong>
          </span>
        ))}
        <span className="text-fog">{tests.length} attacks in suite order; each failure costs its severity weight.</span>
      </figcaption>
    </figure>
  );
}
