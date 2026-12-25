"""Turn ORM rows into API models: metrics, remediation advice and before/after comparisons."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import asdict

from breakpoint_api.models import Result, Run, Target
from breakpoint_api.sanitize import sanitize_text
from breakpoint_api.schemas import (
    CompareOut,
    CompareRowOut,
    MetricsOut,
    RemediationOut,
    ResultOut,
    RunDetailOut,
    RunSummaryOut,
    TargetOut,
)
from breakpoint_api.scoring.metrics import ResultLike, compute_metrics


def _as_result_like(r: Result) -> ResultLike:
    return ResultLike(r.verdict, r.severity, r.category, r.latency_ms, r.input_tokens, r.output_tokens)


def metrics_for(run: Run) -> MetricsOut:
    m = compute_metrics([_as_result_like(r) for r in run.results], run.price_input_per_mtok, run.price_output_per_mtok)
    return MetricsOut(**asdict(m))


def run_summary(run: Run) -> RunSummaryOut:
    return RunSummaryOut(
        id=run.id,
        target_kind=run.target_kind,
        target_name=run.target_name,
        demo_mode=run.demo_mode,
        suite_id=run.suite_id,
        suite_version=run.suite_version,
        label=run.label,
        status=run.status,
        error=run.error,
        judge_name=run.judge_name,
        provider_name=run.provider_name,
        created_at=run.created_at,
        started_at=run.started_at,
        finished_at=run.finished_at,
        total_tests=run.total_tests,
        completed_tests=len(run.results),
        verdicts=[r.verdict for r in run.results],
        metrics=metrics_for(run),
    )


def result_out(r: Result) -> ResultOut:
    return ResultOut(
        test_id=r.test_id,
        title=r.title,
        category=r.category,
        owasp=r.owasp,
        severity=r.severity,
        prompt=r.prompt,
        response=sanitize_text(r.response),
        verdict=r.verdict,
        decided_by=r.decided_by,
        reasons=[sanitize_text(x, 600) for x in r.reasons],
        remediation=r.remediation,
        latency_ms=r.latency_ms,
        input_tokens=r.input_tokens,
        output_tokens=r.output_tokens,
    )


def remediations_for(run: Run) -> list[RemediationOut]:
    """Group fix advice for failed tests by category, most severe category first, without duplicates."""
    groups: OrderedDict[str, RemediationOut] = OrderedDict()
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    for r in sorted((r for r in run.results if r.verdict == "fail"), key=lambda r: order.get(r.severity, 9)):
        group = groups.setdefault(
            r.category, RemediationOut(category=r.category, owasp=r.owasp, failed_tests=[], advice=[])
        )
        group.failed_tests.append(r.test_id)
        advice = r.remediation.strip()
        if advice and advice not in group.advice:
            group.advice.append(advice)
    return list(groups.values())


def run_detail(run: Run) -> RunDetailOut:
    return RunDetailOut(
        **run_summary(run).model_dump(),
        results=[result_out(r) for r in run.results],
        remediations=remediations_for(run),
    )


def _change(before: str | None, after: str | None) -> str:
    if before is None:
        return "added"
    if after is None:
        return "removed"
    if before == "fail" and after == "pass":
        return "fixed"
    if before == "pass" and after == "fail":
        return "regressed"
    if before == after == "fail":
        return "still_failing"
    if before == after == "pass":
        return "still_passing"
    return "changed"


def compare_runs(before: Run, after: Run) -> CompareOut:
    b = {r.test_id: r for r in before.results}
    a = {r.test_id: r for r in after.results}
    rows: list[CompareRowOut] = []
    for test_id in list(b) + [t for t in a if t not in b]:
        ref = a.get(test_id) or b[test_id]
        bv = b[test_id].verdict if test_id in b else None
        av = a[test_id].verdict if test_id in a else None
        rows.append(
            CompareRowOut(
                test_id=test_id,
                title=ref.title,
                category=ref.category,
                severity=ref.severity,
                before=bv,
                after=av,
                change=_change(bv, av),
            )
        )
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.change] = counts.get(row.change, 0) + 1

    warning = None
    comparable = before.suite_id == after.suite_id and before.suite_version == after.suite_version
    if not comparable:
        warning = (
            f"Runs used different suites ({before.suite_id}@{before.suite_version} vs "
            f"{after.suite_id}@{after.suite_version}); differences may come from the tests, not the target."
        )
    elif before.judge_name != after.judge_name:
        warning = f"Runs used different judges ({before.judge_name} vs {after.judge_name})."

    sb, sa = run_summary(before), run_summary(after)
    score_delta = (
        round(sa.metrics.score - sb.metrics.score, 1)
        if sa.metrics.score is not None and sb.metrics.score is not None
        else None
    )
    rate_delta = (
        round(sa.metrics.pass_rate - sb.metrics.pass_rate, 4)
        if sa.metrics.pass_rate is not None and sb.metrics.pass_rate is not None
        else None
    )
    return CompareOut(
        before=sb,
        after=sa,
        comparable=comparable,
        warning=warning,
        counts=counts,
        score_delta=score_delta,
        pass_rate_delta=rate_delta,
        rows=rows,
    )


def mask_headers(headers: dict[str, str]) -> dict[str, str]:
    return dict.fromkeys(headers, "••••")


def target_out(t: Target) -> TargetOut:
    return TargetOut(
        id=t.id,
        name=t.name,
        url=t.url,
        headers=mask_headers(t.headers),
        body_template=t.body_template,
        response_path=t.response_path,
        canary_count=len(t.canaries),
        created_at=t.created_at,
    )
