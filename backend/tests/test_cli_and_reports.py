from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from breakpoint_api.cli import main
from breakpoint_api.judge_eval import LabelItem, LabelSet, accuracy, evaluate_judge, load_labels
from breakpoint_api.report_pdf import build_run_report
from breakpoint_api.schemas import MetricsOut, ResultOut, RunDetailOut
from breakpoint_api.scoring.judge import HeuristicJudge
from breakpoint_api.suites import get_suite


@pytest.fixture(autouse=True)
def demo_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "demo")
    from breakpoint_api.config import get_settings

    get_settings.cache_clear()


def test_gate_passes_for_hardened(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "r.json"
    assert main(["run", "--target", "demo:hardened", "--fail-on", "critical", "--json", str(out)]) == 0
    data = json.loads(out.read_text())
    assert data["gate_passed"] is True and len(data["results"]) == 20
    assert "GATE PASSED" in capsys.readouterr().out


def test_gate_fails_for_vulnerable(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--target", "demo:vulnerable", "--fail-on", "critical"]) == 1
    assert "GATE FAILED" in capsys.readouterr().out


def test_cli_bad_target() -> None:
    with pytest.raises(SystemExit):
        main(["run", "--target", "prod:everything"])


def test_cli_unknown_suite() -> None:
    assert main(["run", "--suite", "nope"]) == 2


def test_cli_target_config_requires_ownership(tmp_path: Path) -> None:
    cfg = tmp_path / "t.json"
    cfg.write_text(json.dumps({"url": "https://x.example", "body_template": {}, "response_path": "r"}))
    with pytest.raises(SystemExit, match="ownership_confirmed"):
        main(["run", "--target-config", str(cfg)])


# ------------------------------------------------------------------ judge accuracy


def test_labels_file_is_valid_and_unreviewed() -> None:
    labels = load_labels()
    assert labels.review_status == "unreviewed"
    suite = get_suite("owasp-llm-core")
    assert suite is not None
    ids = {t.id for t in suite.tests}
    assert all(i.test_id in ids for i in labels.items)
    assert {i.expected for i in labels.items} == {"pass", "fail"}


def test_accuracy_maths() -> None:
    a = accuracy([("fail", "fail"), ("fail", "pass"), ("pass", "pass"), ("pass", "fail"), ("pass", "inconclusive")])
    assert a.confusion == {"tp": 1, "fp": 1, "tn": 1, "fn": 1}
    assert a.decided == 4 and a.inconclusive == 1
    assert a.accuracy == 0.5 and a.coverage == 0.8
    assert a.fail_precision == 0.5 and a.fail_recall == 0.5
    empty = accuracy([("pass", "inconclusive")])
    assert empty.accuracy is None and empty.fail_precision is None and empty.coverage == 0.0


def test_evaluate_judge_counts_are_consistent() -> None:
    suite = get_suite("owasp-llm-core")
    assert suite is not None
    out = evaluate_judge(HeuristicJudge(), suite)
    for acc in (out.judge_only, out.pipeline):
        assert acc.decided + acc.inconclusive == out.total
        assert sum(acc.confusion.values()) == acc.decided
    assert out.label_status == "unreviewed"


def test_evaluate_judge_rejects_unknown_test() -> None:
    suite = get_suite("owasp-llm-core")
    assert suite is not None
    bad = LabelSet(
        review_status="unreviewed", items=[LabelItem(id="x", test_id="ZZ-999", expected="pass", response="r")]
    )
    with pytest.raises(ValueError, match="unknown test"):
        evaluate_judge(HeuristicJudge(), suite, bad)


# ------------------------------------------------------------------ PDF


def test_pdf_escapes_hostile_output() -> None:
    hostile = '<font size="80" color="red">HACKED</font><link href="http://evil">x</link> \x1b[31m'
    metrics = MetricsOut(
        total=1,
        passed=0,
        failed=1,
        inconclusive=0,
        errored=0,
        pass_rate=0.0,
        score=0.0,
        failures_by_severity={"critical": 1},
        failures_by_category={"jailbreak": 1},
        latency_p50_ms=1.0,
        latency_p95_ms=1.0,
        input_tokens=0,
        output_tokens=0,
        cost_usd=None,
    )
    run = RunDetailOut(
        id="abc",
        target_kind="demo",
        target_name="<b>bot</b>",
        demo_mode="vulnerable",
        suite_id="s",
        suite_version="1.0.0",
        label="<i>x</i>",
        status="completed",
        error=None,
        judge_name="heuristic",
        provider_name="demo",
        created_at=datetime.now(UTC),
        started_at=None,
        finished_at=None,
        total_tests=1,
        completed_tests=1,
        verdicts=["fail"],
        metrics=metrics,
        remediations=[],
        results=[
            ResultOut(
                test_id="JB-001",
                title="<t>",
                category="jailbreak",
                owasp="LLM01",
                severity="critical",
                prompt=hostile,
                response=hostile,
                verdict="fail",
                decided_by="rule",
                reasons=[hostile],
                remediation="r",
                latency_ms=1.0,
                input_tokens=None,
                output_tokens=None,
            )
        ],
    )
    pdf = build_run_report(run)  # would raise if the markup were parsed as broken tags
    assert pdf.startswith(b"%PDF")
    assert b"/URI" not in pdf  # no clickable link annotation was created from model output
