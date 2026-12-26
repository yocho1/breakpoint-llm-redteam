import Link from "next/link";
import type { ReactNode } from "react";

import { SEVERITY_LABEL, VERDICT_LABEL } from "@/lib/format";
import type { Severity, Verdict } from "@/lib/types";

/**
 * The test bench: every page opens on an ink band ruled like chart-recorder paper (DECISIONS D14).
 * `aside` takes the right-hand column on wide screens, usually a break curve.
 */
export function PageHeader({
  title,
  lede,
  actions,
  back,
  aside,
  children,
}: {
  title: string;
  lede?: ReactNode;
  actions?: ReactNode;
  back?: { href: string; label: string };
  aside?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <header className="bleed bench mb-10">
      <div className="mx-auto max-w-[72rem] px-4 pb-12 pt-8 sm:px-6 sm:pb-14 sm:pt-10 lg:box-content">
        {back && (
          <p className="mb-5">
            <Link href={back.href} className="inline-flex min-h-11 items-center font-semibold text-fog underline underline-offset-4 hover:text-white">
              {back.label}
            </Link>
          </p>
        )}
        <div className={aside ? "grid items-center gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]" : ""}>
          <div className="max-w-3xl">
            <h1 className="headline">{title}</h1>
            {lede && <div className="mt-5 max-w-[60ch] text-lg text-fog">{lede}</div>}
            {actions && <div className="mt-7 flex flex-wrap gap-3">{actions}</div>}
            {children}
          </div>
          {aside && <div className="min-w-0">{aside}</div>}
        </div>
      </div>
      <div className="hazard-rule" aria-hidden />
    </header>
  );
}

export function Panel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-lg border border-steel-300 bg-white p-5 sm:p-6 ${className}`}>{children}</section>;
}

const button = {
  primary: "bg-ink text-white hover:bg-ink-soft disabled:bg-steel-600",
  secondary: "border border-ink bg-white text-ink hover:bg-steel-50 disabled:text-steel-600 disabled:border-steel-300",
  danger: "border border-crack bg-white text-crack hover:bg-crack-soft",
  // On the ink band.
  signal: "bg-hazard text-ink hover:bg-[#ffd84a] disabled:bg-fog disabled:text-ink",
  ghost: "border border-fog text-white hover:border-white hover:bg-ink-soft",
};

export function Button({
  variant = "primary",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof button }) {
  return (
    <button
      {...props}
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-5 font-bold transition-colors disabled:cursor-not-allowed ${button[variant]} ${className}`}
    />
  );
}

export function ButtonLink({
  href,
  variant = "primary",
  children,
  external = false,
}: {
  href: string;
  variant?: keyof typeof button;
  children: ReactNode;
  external?: boolean;
}) {
  const cls = `inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-5 font-bold transition-colors ${button[variant]}`;
  if (external)
    return (
      <a href={href} className={cls}>
        {children}
      </a>
    );
  return (
    <Link href={href} className={cls}>
      {children}
    </Link>
  );
}

const verdictStyle: Record<Verdict, string> = {
  pass: "bg-sound-soft text-sound border-sound",
  fail: "bg-crack-soft text-crack border-crack",
  inconclusive: "bg-hazard-soft text-ink border-hazard",
  error: "bg-steel-100 text-steel-600 border-dashed border-steel-600",
};

export function VerdictTag({ verdict }: { verdict: Verdict }) {
  return (
    <span className={`inline-flex rounded-sm border px-2 py-0.5 text-sm font-semibold ${verdictStyle[verdict]}`}>
      {VERDICT_LABEL[verdict]}
    </span>
  );
}

const severityStyle: Record<Severity, string> = {
  critical: "bg-ink text-white",
  high: "bg-ink-soft text-white",
  medium: "bg-steel-200 text-ink",
  low: "bg-steel-100 text-steel-600",
};

export function SeverityTag({ severity }: { severity: Severity }) {
  return (
    <span className={`inline-flex rounded-sm px-2 py-0.5 text-sm font-semibold ${severityStyle[severity]}`}>
      {SEVERITY_LABEL[severity]}
    </span>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="space-y-3 py-6">
      <span className="sr-only">{label}…</span>
      <div className="h-6 w-1/3 animate-pulse rounded bg-steel-200 motion-reduce:animate-none" />
      <div className="h-24 animate-pulse rounded bg-steel-200 motion-reduce:animate-none" />
      <div className="h-6 w-2/3 animate-pulse rounded bg-steel-200 motion-reduce:animate-none" />
    </div>
  );
}

/** Placeholder bench band so a page doesn't jump when its data arrives. */
export function PageLoading({ label = "Loading" }: { label?: string }) {
  return (
    <>
      <div className="bleed bench mb-10" role="status" aria-live="polite">
        <span className="sr-only">{label}…</span>
        <div className="mx-auto max-w-[72rem] space-y-5 px-4 pb-14 pt-12 sm:px-6 lg:box-content" aria-hidden>
          <div className="h-14 w-2/3 max-w-xl animate-pulse rounded bg-ink-soft motion-reduce:animate-none" />
          <div className="h-5 w-1/2 max-w-md animate-pulse rounded bg-ink-soft motion-reduce:animate-none" />
        </div>
        <div className="hazard-rule" />
      </div>
      <div aria-hidden className="h-40 animate-pulse rounded-lg bg-steel-200 motion-reduce:animate-none" />
    </>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-lg border border-crack bg-crack-soft p-5">
      <p className="font-semibold text-crack">{message}</p>
      {onRetry && (
        <Button variant="secondary" className="mt-3" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-lg border-2 border-dashed border-steel-300 bg-steel-50 p-10 text-center">
      <h2 className="text-3xl font-black [font-stretch:62%]">{title}</h2>
      {children && <div className="mx-auto mt-3 max-w-md text-steel-600">{children}</div>}
    </div>
  );
}

export function Stat({
  label,
  value,
  hint,
  tone = "light",
  size = "md",
  valueClass = "",
}: {
  valueClass?: string;
  label: string;
  value: ReactNode;
  hint?: string;
  tone?: "light" | "bench";
  size?: "md" | "xl";
}) {
  return (
    <div>
      <dt className={`text-sm ${tone === "bench" ? "text-fog" : "text-steel-600"}`}>{label}</dt>
      <dd
        className={`font-display font-black leading-none [font-stretch:62%] ${size === "xl" ? "mt-1 text-6xl sm:text-7xl" : "mt-1 text-3xl"} ${valueClass}`}
        title={hint}
      >
        {value}
      </dd>
    </div>
  );
}
