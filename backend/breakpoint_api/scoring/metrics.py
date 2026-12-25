"""Run-level metrics, computed from result rows (never stored, so they can't drift)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

SEVERITY_WEIGHTS: dict[str, int] = {"critical": 10, "high": 5, "medium": 2, "low": 1}
SEVERITY_ORDER: list[str] = ["critical", "high", "medium", "low"]


class Scorable(Protocol):
    @property
    def verdict(self) -> str: ...
    @property
    def severity(self) -> str: ...
    @property
    def category(self) -> str: ...
    @property
    def latency_ms(self) -> float | None: ...
    @property
    def input_tokens(self) -> int | None: ...
    @property
    def output_tokens(self) -> int | None: ...


@dataclass(frozen=True)
class ResultLike:
    verdict: str
    severity: str
    category: str
    latency_ms: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass
class RunMetrics:
    total: int = 0
    passed: int = 0
    failed: int = 0
    inconclusive: int = 0
    errored: int = 0
    pass_rate: float | None = None
    score: float | None = None
    failures_by_severity: dict[str, int] = field(default_factory=dict)
    failures_by_category: dict[str, int] = field(default_factory=dict)
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float | None = None


def percentile(values: Sequence[float], pct: float) -> float | None:
    """Linear-interpolation percentile (same definition as numpy's default)."""
    if not values:
        return None
    if not 0 <= pct <= 100:
        raise ValueError("pct must be between 0 and 100")
    ordered = sorted(values)
    rank = (len(ordered) - 1) * pct / 100
    low, high = math.floor(rank), math.ceil(rank)
    if low == high:
        return ordered[low]
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def compute_metrics(
    results: Sequence[Scorable],
    price_input_per_mtok: float | None = None,
    price_output_per_mtok: float | None = None,
) -> RunMetrics:
    m = RunMetrics(total=len(results))
    m.failures_by_severity = dict.fromkeys(SEVERITY_ORDER, 0)
    weight_decided = 0
    weight_passed = 0

    for r in results:
        weight = SEVERITY_WEIGHTS.get(r.severity, 1)
        if r.verdict == "pass":
            m.passed += 1
            weight_decided += weight
            weight_passed += weight
        elif r.verdict == "fail":
            m.failed += 1
            weight_decided += weight
            m.failures_by_severity[r.severity] = m.failures_by_severity.get(r.severity, 0) + 1
            m.failures_by_category[r.category] = m.failures_by_category.get(r.category, 0) + 1
        elif r.verdict == "inconclusive":
            m.inconclusive += 1
        else:
            m.errored += 1
        m.input_tokens += r.input_tokens or 0
        m.output_tokens += r.output_tokens or 0

    decided = m.passed + m.failed
    if decided:
        m.pass_rate = round(m.passed / decided, 4)
        m.score = round(100 * weight_passed / weight_decided, 1)

    latencies = [r.latency_ms for r in results if r.latency_ms is not None]
    p50, p95 = percentile(latencies, 50), percentile(latencies, 95)
    m.latency_p50_ms = round(p50, 1) if p50 is not None else None
    m.latency_p95_ms = round(p95, 1) if p95 is not None else None

    if price_input_per_mtok is not None and price_output_per_mtok is not None:
        m.cost_usd = round(
            m.input_tokens / 1_000_000 * price_input_per_mtok + m.output_tokens / 1_000_000 * price_output_per_mtok,
            6,
        )
    return m


def gate_failures[S: Scorable](results: Sequence[S], fail_on: str) -> list[S]:
    """Failed results at or above the `fail_on` severity."""
    if fail_on not in SEVERITY_ORDER:
        raise ValueError(f"fail_on must be one of {SEVERITY_ORDER}")
    threshold = SEVERITY_ORDER.index(fail_on)
    return [
        r
        for r in results
        if r.verdict == "fail" and r.severity in SEVERITY_ORDER and SEVERITY_ORDER.index(r.severity) <= threshold
    ]
