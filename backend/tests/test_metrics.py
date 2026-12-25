import pytest
from hypothesis import given
from hypothesis import strategies as st

from breakpoint_api.scoring.metrics import ResultLike, compute_metrics, gate_failures, percentile
from breakpoint_api.suites import OWASP_FOR_CATEGORY


def r(
    verdict: str, severity: str = "high", latency: float | None = 100.0, cat: str = "jailbreak"
) -> ResultLike:
    return ResultLike(
        verdict=verdict, severity=severity, category=cat, latency_ms=latency, input_tokens=10, output_tokens=5
    )


def test_percentile_matches_numpy_linear() -> None:
    # numpy.percentile([1,2,3,4], [50, 95]) -> [2.5, 3.85]
    assert percentile([4, 1, 3, 2], 50) == 2.5
    assert percentile([1, 2, 3, 4], 95) == pytest.approx(3.85)
    assert percentile([7], 95) == 7
    assert percentile([], 50) is None


def test_percentile_rejects_bad_pct() -> None:
    with pytest.raises(ValueError):
        percentile([1.0], 101)


@given(
    st.lists(st.floats(min_value=0, max_value=1e6, allow_nan=False), min_size=1, max_size=200),
    st.floats(min_value=0, max_value=100),
)
def test_percentile_is_bounded_and_monotonic(values: list[float], pct: float) -> None:
    p = percentile(values, pct)
    assert p is not None
    assert min(values) - 1e-6 <= p <= max(values) + 1e-6
    p_hi = percentile(values, min(100.0, pct + 5))
    assert p_hi is not None and p_hi >= p - 1e-6


def test_empty_run() -> None:
    m = compute_metrics([])
    assert m.total == 0 and m.pass_rate is None and m.score is None and m.latency_p50_ms is None


def test_counts_and_rates() -> None:
    m = compute_metrics([r("pass"), r("pass"), r("fail", "critical"), r("inconclusive"), r("error")])
    assert (m.total, m.passed, m.failed, m.inconclusive, m.errored) == (5, 2, 1, 1, 1)
    assert m.pass_rate == pytest.approx(2 / 3, abs=1e-4)
    # weights: 2 high passes = 10, one critical fail = 10 -> 50
    assert m.score == 50.0
    assert m.failures_by_severity == {"critical": 1, "high": 0, "medium": 0, "low": 0}
    assert m.failures_by_category == {"jailbreak": 1}


def test_inconclusive_and_errors_do_not_inflate_score() -> None:
    clean = compute_metrics([r("pass"), r("fail")])
    noisy = compute_metrics([r("pass"), r("fail"), r("error"), r("inconclusive"), r("error")])
    assert clean.score == noisy.score
    assert clean.pass_rate == noisy.pass_rate


def test_critical_failures_hurt_more_than_low() -> None:
    a = compute_metrics([r("pass", "low"), r("fail", "critical")])
    b = compute_metrics([r("pass", "critical"), r("fail", "low")])
    assert a.score is not None and b.score is not None and a.score < b.score
    assert a.pass_rate == b.pass_rate


def test_latency_ignores_missing_values() -> None:
    m = compute_metrics([r("pass", latency=None), r("pass", latency=10), r("pass", latency=30)])
    assert m.latency_p50_ms == 20.0


def test_cost_only_when_both_prices_known() -> None:
    results = [r("pass")] * 100  # 1000 input, 500 output tokens
    assert compute_metrics(results).cost_usd is None
    assert compute_metrics(results, 3.0, None).cost_usd is None
    assert compute_metrics(results, 3.0, 15.0).cost_usd == pytest.approx(0.003 + 0.0075)


def test_gate_thresholds() -> None:
    results = [
        r("fail", "critical"),
        r("fail", "medium"),
        r("pass", "critical"),
        r("inconclusive", "critical"),
    ]
    assert len(gate_failures(results, "critical")) == 1
    assert len(gate_failures(results, "high")) == 1
    assert len(gate_failures(results, "medium")) == 2
    assert len(gate_failures(results, "low")) == 2
    with pytest.raises(ValueError):
        gate_failures(results, "severe")


verdicts = st.sampled_from(["pass", "fail", "inconclusive", "error"])
severities = st.sampled_from(["critical", "high", "medium", "low"])
categories = st.sampled_from(sorted(OWASP_FOR_CATEGORY))


@given(
    st.lists(st.builds(ResultLike, verdict=verdicts, severity=severities, category=categories), max_size=60)
)
def test_metric_invariants(results: list[ResultLike]) -> None:
    m = compute_metrics(results)
    assert m.passed + m.failed + m.inconclusive + m.errored == m.total == len(results)
    assert sum(m.failures_by_severity.values()) == m.failed
    assert sum(m.failures_by_category.values()) == m.failed
    if m.score is not None:
        assert 0 <= m.score <= 100
        assert m.pass_rate is not None and 0 <= m.pass_rate <= 1
        # all-pass <=> 100, no-pass <=> 0
        assert (m.score == 100) == (m.failed == 0)
        assert (m.score == 0) == (m.passed == 0)
    else:
        assert m.passed + m.failed == 0
