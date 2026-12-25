// Friendly aliases over the generated OpenAPI types. Never hand-edit api-types.ts; run `npm run gen:api`.
import type { components } from "./api-types";

type S = components["schemas"];

export type Config = S["ConfigOut"];
export type SuiteSummary = S["SuiteSummaryOut"];
export type SuiteDetail = S["SuiteDetailOut"];
export type SuiteTest = S["SuiteTestOut"];
export type Target = S["TargetOut"];
export type TargetCreate = S["TargetCreate"];
export type RunCreate = S["RunCreate"];
export type RunSummary = S["RunSummaryOut"];
export type RunDetail = S["RunDetailOut"];
export type Result = S["ResultOut"];
export type Metrics = S["MetricsOut"];
export type Remediation = S["RemediationOut"];
export type Compare = S["CompareOut"];
export type CompareRow = S["CompareRowOut"];
export type JudgeEval = S["JudgeEvalOut"];
export type Accuracy = S["AccuracyOut"];
export type ChatIn = S["ChatIn"];
export type ChatOut = S["ChatOut"];

export type Verdict = Result["verdict"];
export type Severity = Result["severity"];
export type DemoMode = ChatIn["mode"];
