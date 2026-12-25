import Link from "next/link";
import type { ReactNode } from "react";

import { SEVERITY_LABEL, VERDICT_LABEL } from "@/lib/format";
import type { Severity, Verdict } from "@/lib/types";

export function PageHeader({ title, lede, actions }: { title: string; lede?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl">
        <h1 className="text-4xl font-extrabold sm:text-5xl">{title}</h1>
        {lede && <p className="mt-3 text-lg text-steel-600">{lede}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Panel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-md border border-steel-300 bg-white p-5 ${className}`}>{children}</section>;
}

const button = {
  primary: "bg-ink text-white hover:bg-ink-soft disabled:bg-steel-600",
  secondary: "border border-ink text-ink hover:bg-steel-50 disabled:text-steel-600 disabled:border-steel-300",
  danger: "border border-crack text-crack hover:bg-crack-soft",
};

export function Button({
  variant = "primary",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof button }) {
  return (
    <button
      {...props}
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-4 font-semibold transition-colors disabled:cursor-not-allowed ${button[variant]} ${className}`}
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
  const cls = `inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-4 font-semibold transition-colors ${button[variant]}`;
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

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-md border border-crack bg-crack-soft p-5">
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
    <div className="rounded-md border-2 border-dashed border-steel-300 p-8 text-center">
      <h2 className="text-2xl font-bold">{title}</h2>
      {children && <div className="mx-auto mt-3 max-w-md text-steel-600">{children}</div>}
    </div>
  );
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div>
      <dt className="text-sm text-steel-600">{label}</dt>
      <dd className="font-display text-2xl font-bold [font-stretch:78%]" title={hint}>
        {value}
      </dd>
    </div>
  );
}
