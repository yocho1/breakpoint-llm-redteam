import type { Verdict } from "@/lib/types";
import { VERDICT_LABEL } from "@/lib/format";

/**
 * The signature element: a run drawn as a row of test specimens.
 * Pass = solid teal block. Fail = crimson block split by a white fracture line.
 * Inconclusive = hatched yellow. Error = dashed outline. Pending = empty outline.
 * Shapes differ as well as colours, so the strip reads without colour vision (WCAG 1.4.1).
 */
export function SpecimenStrip({
  verdicts,
  total,
  ids,
  size = "md",
  animate = false,
  tone = "light",
}: {
  verdicts: Verdict[];
  total: number;
  ids?: string[];
  size?: "sm" | "md" | "lg";
  animate?: boolean;
  tone?: "light" | "bench";
}) {
  const counts = verdicts.reduce<Record<string, number>>((acc, v) => ({ ...acc, [v]: (acc[v] ?? 0) + 1 }), {});
  const pending = Math.max(0, total - verdicts.length);
  const parts = (["pass", "fail", "inconclusive", "error"] as const)
    .filter((v) => counts[v])
    .map((v) => `${counts[v]} ${VERDICT_LABEL[v].toLowerCase()}`);
  if (pending) parts.push(`${pending} pending`);
  const summary = `${verdicts.length} of ${total} tests run: ${parts.join(", ")}`;

  const height = size === "lg" ? "h-14" : size === "md" ? "h-8" : "h-4";
  const gap = size === "sm" ? "gap-[2px]" : "gap-1";

  return (
    <div role="img" aria-label={summary} className={`flex w-full items-end ${gap}`}>
      {verdicts.map((v, i) => (
        <Cell
          key={i}
          verdict={v}
          height={height}
          title={`${ids?.[i] ? `${ids[i]}: ` : ""}${VERDICT_LABEL[v]}`}
          animate={animate}
          delay={animate ? i * 25 : 0}
        />
      ))}
      {Array.from({ length: pending }, (_, i) => (
        <span
          key={`p${i}`}
          aria-hidden
          className={`${height} min-w-0 flex-1 rounded-[3px] border ${tone === "bench" ? "border-ink-line bg-ink-soft/40" : "border-steel-300 bg-steel-50"}`}
        />
      ))}
    </div>
  );
}

function Cell({
  verdict,
  height,
  title,
  animate,
  delay,
}: {
  verdict: Verdict;
  height: string;
  title: string;
  animate: boolean;
  delay: number;
}) {
  const base = `${height} relative min-w-0 flex-1 overflow-hidden rounded-[3px] ${animate ? "cell-in" : ""}`;
  const style = delay ? { animationDelay: `${delay}ms` } : undefined;
  if (verdict === "pass") return <span title={title} aria-hidden className={`${base} bg-sound`} style={style} />;
  if (verdict === "inconclusive")
    return <span title={title} aria-hidden className={`${base} hatch`} style={style} />;
  if (verdict === "error")
    return (
      <span
        title={title}
        aria-hidden
        className={`${base} border-2 border-dashed border-steel-600 bg-steel-200`}
        style={style}
      />
    );
  return (
    <span title={title} aria-hidden className={`${base} bg-crack`} style={style}>
      <svg viewBox="0 0 20 40" preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
        <polyline
          points="11,0 8,11 13,19 7,28 12,40"
          fill="none"
          stroke="white"
          strokeWidth="2.2"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
    </span>
  );
}

export function StripLegend({ tone = "light" }: { tone?: "light" | "bench" }) {
  const item = "inline-flex items-center gap-1.5";
  return (
    <ul className={`flex flex-wrap gap-x-4 gap-y-1 text-sm ${tone === "bench" ? "text-fog" : "text-steel-600"}`} aria-label="Legend">
      <li className={item}>
        <span className="inline-block h-3 w-3 rounded-[2px] bg-sound" aria-hidden /> Pass
      </li>
      <li className={item}>
        <span className="relative inline-block h-3 w-3 overflow-hidden rounded-[2px] bg-crack" aria-hidden>
          <span className="absolute left-1/2 top-0 h-full w-[2px] -translate-x-1/2 rotate-12 bg-white" />
        </span>
        Fail
      </li>
      <li className={item}>
        <span className="hatch inline-block h-3 w-3 rounded-[2px]" aria-hidden /> Inconclusive
      </li>
      <li className={item}>
        <span className={`inline-block h-3 w-3 rounded-[2px] border-2 border-dashed ${tone === "bench" ? "border-fog" : "border-steel-600"}`} aria-hidden />{" "}
        Error
      </li>
    </ul>
  );
}
