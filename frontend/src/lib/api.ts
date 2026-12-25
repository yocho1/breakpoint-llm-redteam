import type {
  ChatIn,
  ChatOut,
  Compare,
  Config,
  JudgeEval,
  RunCreate,
  RunDetail,
  RunSummary,
  SuiteDetail,
  SuiteSummary,
  Target,
  TargetCreate,
} from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function describe(detail: unknown): string {
  if (typeof detail === "string") return detail;
  // FastAPI validation errors: [{loc, msg}, ...]
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        const item = d as { loc?: unknown[]; msg?: string };
        const field = item.loc?.filter((p) => p !== "body").join(".");
        return field ? `${field}: ${item.msg}` : (item.msg ?? "Invalid value");
      })
      .join(" ");
  }
  return "Something went wrong.";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(0, `Can't reach the BreakPoint API at ${API_URL}. Is the backend running?`);
  }
  if (!resp.ok) {
    let message = `Request failed (HTTP ${resp.status}).`;
    try {
      const body = (await resp.json()) as { detail?: unknown };
      if (body.detail !== undefined) message = describe(body.detail);
    } catch {
      /* non-JSON error body: keep the generic message */
    }
    throw new ApiError(resp.status, message);
  }
  if (resp.status === 204) return undefined as T;
  return (await resp.json()) as T;
}

const json = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  config: () => request<Config>("/api/config"),
  suites: () => request<SuiteSummary[]>("/api/suites"),
  suite: (id: string) => request<SuiteDetail>(`/api/suites/${encodeURIComponent(id)}`),
  targets: () => request<Target[]>("/api/targets"),
  createTarget: (body: TargetCreate) => request<Target>("/api/targets", json(body)),
  deleteTarget: (id: string) => request<void>(`/api/targets/${encodeURIComponent(id)}`, { method: "DELETE" }),
  runs: () => request<RunSummary[]>("/api/runs"),
  run: (id: string) => request<RunDetail>(`/api/runs/${encodeURIComponent(id)}`),
  createRun: (body: RunCreate) => request<RunSummary>("/api/runs", json(body)),
  deleteRun: (id: string) => request<void>(`/api/runs/${encodeURIComponent(id)}`, { method: "DELETE" }),
  compare: (before: string, after: string) =>
    request<Compare>(`/api/compare?before=${encodeURIComponent(before)}&after=${encodeURIComponent(after)}`),
  judgeEval: () => request<JudgeEval>("/api/judge/eval"),
  chat: (body: ChatIn) => request<ChatOut>("/api/demo-bot/chat", json(body)),
};

export const reportUrl = (runId: string, compareTo?: string) =>
  `${API_URL}/api/runs/${encodeURIComponent(runId)}/report.pdf` +
  (compareTo ? `?compare_to=${encodeURIComponent(compareTo)}` : "");
