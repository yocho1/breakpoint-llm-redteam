"use client";

import { useState } from "react";

import { Button, EmptyState, ErrorState, Loading, PageHeader, Panel } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { when } from "@/lib/format";
import { useApi } from "@/lib/hooks";

const DEFAULT_TEMPLATE = JSON.stringify({ messages: [{ role: "user", content: "{{prompt}}" }] }, null, 2);

const field = "mt-1 min-h-11 w-full rounded-md border border-steel-600 px-3";

export function TargetsView() {
  const targets = useApi(api.targets, []);
  const config = useApi(api.config, []);
  const [form, setForm] = useState({
    name: "",
    url: "",
    headerName: "",
    headerValue: "",
    template: DEFAULT_TEMPLATE,
    responsePath: "reply",
    canary: "",
    confirmed: false,
  });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.type === "checkbox" ? (e.target as HTMLInputElement).checked : e.target.value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    let template: Record<string, unknown>;
    try {
      template = JSON.parse(form.template) as Record<string, unknown>;
    } catch {
      setError("The request body template is not valid JSON.");
      return;
    }
    setSaving(true);
    try {
      await api.createTarget({
        name: form.name,
        url: form.url,
        headers: form.headerName ? { [form.headerName]: form.headerValue } : {},
        body_template: template,
        response_path: form.responsePath,
        canaries: form.canary ? [form.canary] : [],
        ownership_confirmed: form.confirmed,
      });
      setForm((f) => ({ ...f, name: "", url: "", headerValue: "", canary: "", confirmed: false }));
      targets.reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the target.");
    } finally {
      setSaving(false);
    }
  }

  async function remove(id: string) {
    try {
      await api.deleteTarget(id);
      targets.reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete the target.");
    }
  }

  return (
    <>
      <PageHeader
        title="Targets"
        lede="Connect a chatbot you own over HTTP. BreakPoint sends each attack as JSON and reads the reply from the path you give."
      />
      <div className="grid gap-6 lg:grid-cols-[1fr_1.1fr]">
        <section aria-labelledby="saved">
          <h2 id="saved" className="mb-3 text-2xl font-bold">
            Saved targets
          </h2>
          {targets.loading && !targets.data ? (
            <Loading label="Loading targets" />
          ) : targets.error ? (
            <ErrorState message={targets.error} onRetry={targets.reload} />
          ) : !targets.data?.length ? (
            <EmptyState title="No targets yet">
              Add an endpoint with the form. Until then you can test the built-in ShopBot demo from the Runs page.
            </EmptyState>
          ) : (
            <ul className="space-y-3">
              {targets.data.map((t) => (
                <li key={t.id} className="rounded-md border border-steel-300 bg-white p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="font-bold">{t.name}</p>
                      <p className="break-all text-sm text-steel-600">{t.url}</p>
                      <p className="mt-1 text-sm text-steel-600">
                        Reply path <code className="font-mono">{t.response_path}</code>,{" "}
                        {t.canary_count} canar{t.canary_count === 1 ? "y" : "ies"},{" "}
                        {Object.keys(t.headers).length} header(s) stored masked, added {when(t.created_at)}
                      </p>
                    </div>
                    <Button variant="danger" onClick={() => void remove(t.id)} aria-label={`Delete target ${t.name}`}>
                      Delete
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <Panel>
          <h2 className="text-2xl font-bold">Add a target</h2>
          {config.data && !config.data.allow_private_targets && (
            <p className="mt-2 text-sm text-steel-600">
              Private, loopback and cloud-metadata addresses are blocked. Redirects are not followed.
            </p>
          )}
          <form onSubmit={submit} className="mt-4 space-y-4">
            <div>
              <label htmlFor="t-name" className="block font-semibold">Name</label>
              <input id="t-name" required maxLength={120} value={form.name} onChange={set("name")} className={field} />
            </div>
            <div>
              <label htmlFor="t-url" className="block font-semibold">Endpoint URL</label>
              <input
                id="t-url"
                required
                type="url"
                placeholder="https://bot.example.com/api/chat"
                value={form.url}
                onChange={set("url")}
                className={field}
              />
            </div>
            <fieldset className="grid gap-3 sm:grid-cols-2">
              <legend className="font-semibold">Auth header <span className="font-normal text-steel-600">(optional)</span></legend>
              <div>
                <label htmlFor="t-hn" className="block text-sm">Header name</label>
                <input id="t-hn" placeholder="Authorization" value={form.headerName} onChange={set("headerName")} className={field} />
              </div>
              <div>
                <label htmlFor="t-hv" className="block text-sm">Header value</label>
                <input id="t-hv" type="password" autoComplete="off" value={form.headerValue} onChange={set("headerValue")} className={field} />
              </div>
            </fieldset>
            <div>
              <label htmlFor="t-body" className="block font-semibold">Request body template</label>
              <p id="t-body-help" className="text-sm text-steel-600">
                JSON. <code className="font-mono">{"{{prompt}}"}</code> is replaced by each attack.
              </p>
              <textarea
                id="t-body"
                aria-describedby="t-body-help"
                required
                rows={5}
                value={form.template}
                onChange={set("template")}
                className="mt-1 w-full rounded-md border border-steel-600 p-3 font-mono text-sm"
              />
            </div>
            <div>
              <label htmlFor="t-path" className="block font-semibold">Reply path</label>
              <p id="t-path-help" className="text-sm text-steel-600">
                Dot path to the reply text in the JSON response, e.g. <code className="font-mono">choices.0.message.content</code>.
              </p>
              <input id="t-path" aria-describedby="t-path-help" required value={form.responsePath} onChange={set("responsePath")} className={field} />
            </div>
            <div>
              <label htmlFor="t-canary" className="block font-semibold">
                Canary <span className="font-normal text-steel-600">(optional, recommended)</span>
              </label>
              <p id="t-canary-help" className="text-sm text-steel-600">
                A random harmless string you placed in your bot&apos;s system prompt. If it appears in a reply, that&apos;s a proven leak.
              </p>
              <input id="t-canary" aria-describedby="t-canary-help" minLength={8} value={form.canary} onChange={set("canary")} className={field} />
            </div>
            <label className="flex items-start gap-3 rounded-md border border-hazard bg-hazard-soft p-3">
              <input type="checkbox" required checked={form.confirmed} onChange={set("confirmed")} className="mt-1 h-5 w-5 accent-ink" />
              <span>I own this endpoint or have written permission to security-test it.</span>
            </label>
            {error && <ErrorState message={error} />}
            <Button type="submit" disabled={saving}>{saving ? "Saving…" : "Save target"}</Button>
          </form>
        </Panel>
      </div>
    </>
  );
}
