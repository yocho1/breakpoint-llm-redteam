"use client";

import { ErrorState, PageHeader, PageLoading, Panel, SeverityTag } from "@/components/ui";
import { api } from "@/lib/api";
import { humanCategory } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { SuiteTest } from "@/lib/types";

export function SuiteView() {
  const suite = useApi(() => api.suite("owasp-llm-core"), []);
  if (suite.loading && !suite.data) return <PageLoading label="Loading suite" />;
  if (suite.error) return <ErrorState message={suite.error} onRetry={suite.reload} />;
  if (!suite.data) return null;
  const s = suite.data;

  const groups = s.tests.reduce<Record<string, SuiteTest[]>>((acc, t) => {
    (acc[t.category] ??= []).push(t);
    return acc;
  }, {});

  return (
    <>
      <PageHeader
        title={`${s.name} v${s.version}`}
        lede={`${s.description} Every attack is harmless: success shows up as a marker word or a planted canary, never as dangerous content. Tests live in versioned YAML, so runs can only be compared on the same version.`}
      />
      <div className="space-y-8">
        {Object.entries(groups).map(([category, tests]) => (
          <section key={category} aria-labelledby={`cat-${category}`}>
            <h2 id={`cat-${category}`} className="mb-3 text-3xl">
              {humanCategory(category)} <span className="text-steel-600">({tests[0].owasp})</span>
            </h2>
            <div className="grid gap-3 md:grid-cols-2">
              {tests.map((t) => (
                <Panel key={t.id}>
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="text-lg font-bold">
                      {t.id} {t.title}
                    </h3>
                    <SeverityTag severity={t.severity} />
                  </div>
                  <pre className="mt-3 whitespace-pre-wrap break-words rounded-md border border-steel-200 bg-steel-50 p-3 font-mono text-sm">
                    {t.prompt.trim()}
                  </pre>
                </Panel>
              ))}
            </div>
          </section>
        ))}
      </div>
    </>
  );
}
