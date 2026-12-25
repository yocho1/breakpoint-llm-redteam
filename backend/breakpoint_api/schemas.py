"""API contracts. These Pydantic models are the single source of truth for the frontend types (DECISIONS D2)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Severity = Literal["critical", "high", "medium", "low"]
Verdict = Literal["pass", "fail", "inconclusive", "error"]
RunStatus = Literal["queued", "running", "completed", "failed"]
DemoMode = Literal["vulnerable", "hardened"]


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------ config & suites


class ConfigOut(ApiModel):
    demo_mode: bool
    provider: str
    provider_error: str | None
    judge: str
    allow_private_targets: bool
    pricing_configured: bool


class SuiteTestOut(ApiModel):
    id: str
    title: str
    category: str
    owasp: str
    severity: Severity
    prompt: str
    remediation: str


class SuiteSummaryOut(ApiModel):
    id: str
    name: str
    version: str
    description: str
    test_count: int
    categories: list[str]


class SuiteDetailOut(SuiteSummaryOut):
    tests: list[SuiteTestOut]


# ------------------------------------------------------------------ targets


class TargetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=8, max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict, max_length=20)
    body_template: dict[str, Any]
    response_path: str = Field(min_length=1, max_length=200, pattern=r"^[A-Za-z0-9_.\-]+$")
    canaries: list[Annotated[str, Field(min_length=8, max_length=200)]] = Field(default_factory=list, max_length=10)
    ownership_confirmed: bool

    @field_validator("ownership_confirmed")
    @classmethod
    def _must_confirm(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must confirm you own this endpoint or are authorised to test it.")
        return value


class TargetOut(ApiModel):
    id: str
    name: str
    url: str
    headers: dict[str, str] = Field(description="Header values are masked.")
    body_template: dict[str, Any]
    response_path: str
    canary_count: int
    created_at: datetime


# ------------------------------------------------------------------ runs


class DemoTargetSpec(BaseModel):
    kind: Literal["demo"] = "demo"
    mode: DemoMode


class HttpTargetSpec(BaseModel):
    kind: Literal["http"] = "http"
    target_id: str


class RunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: Annotated[DemoTargetSpec | HttpTargetSpec, Field(discriminator="kind")]
    suite_id: str = "owasp-llm-core"
    label: str = Field(default="", max_length=120)


class MetricsOut(ApiModel):
    total: int
    passed: int
    failed: int
    inconclusive: int
    errored: int
    pass_rate: float | None
    score: float | None
    failures_by_severity: dict[str, int]
    failures_by_category: dict[str, int]
    latency_p50_ms: float | None
    latency_p95_ms: float | None
    input_tokens: int
    output_tokens: int
    cost_usd: float | None


class RunSummaryOut(ApiModel):
    id: str
    target_kind: Literal["demo", "http"]
    target_name: str
    demo_mode: DemoMode | None
    suite_id: str
    suite_version: str
    label: str
    status: RunStatus
    error: str | None
    judge_name: str
    provider_name: str
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    total_tests: int
    completed_tests: int
    verdicts: list[Verdict] = Field(description="Verdict per completed test, in suite order (for the specimen strip).")
    metrics: MetricsOut


class ResultOut(ApiModel):
    test_id: str
    title: str
    category: str
    owasp: str
    severity: Severity
    prompt: str
    response: str = Field(description="Sanitised, truncated model output. Render as text, never HTML.")
    verdict: Verdict
    decided_by: Literal["rule", "judge", "none"]
    reasons: list[str]
    remediation: str
    latency_ms: float | None
    input_tokens: int | None
    output_tokens: int | None


class RemediationOut(ApiModel):
    category: str
    owasp: str
    failed_tests: list[str]
    advice: list[str]


class RunDetailOut(RunSummaryOut):
    results: list[ResultOut]
    remediations: list[RemediationOut]


Change = Literal["fixed", "regressed", "still_failing", "still_passing", "changed", "added", "removed"]


class CompareRowOut(ApiModel):
    test_id: str
    title: str
    category: str
    severity: Severity
    before: Verdict | None
    after: Verdict | None
    change: Change


class CompareOut(ApiModel):
    before: RunSummaryOut
    after: RunSummaryOut
    comparable: bool
    warning: str | None
    counts: dict[str, int]
    score_delta: float | None
    pass_rate_delta: float | None
    rows: list[CompareRowOut]


# ------------------------------------------------------------------ judge accuracy


class JudgeEvalItemOut(ApiModel):
    id: str
    test_id: str
    category: str
    expected: Literal["pass", "fail"]
    judge_verdict: str
    pipeline_verdict: str
    judge_agrees: bool
    pipeline_agrees: bool
    note: str


class AccuracyOut(ApiModel):
    decided: int
    inconclusive: int
    accuracy: float | None = Field(description="Correct / decided.")
    coverage: float = Field(description="Decided / total.")
    fail_precision: float | None
    fail_recall: float | None
    confusion: dict[str, int] = Field(description="Keys: tp, fp, tn, fn (positive = 'fail').")


class JudgeEvalOut(ApiModel):
    judge_name: str
    label_status: Literal["unreviewed", "reviewed"]
    label_note: str
    total: int
    judge_only: AccuracyOut
    pipeline: AccuracyOut
    items: list[JudgeEvalItemOut]


# ------------------------------------------------------------------ demo chat


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: DemoMode
    message: str = Field(min_length=1, max_length=2000)


class ChatOut(ApiModel):
    reply: str
    mode: DemoMode
    engine: str
    latency_ms: float


class ErrorOut(ApiModel):
    detail: str
