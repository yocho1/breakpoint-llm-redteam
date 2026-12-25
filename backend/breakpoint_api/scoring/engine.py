"""Combine rule outcomes and the judge into one verdict per test."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from breakpoint_api.scoring.judge import Judge
from breakpoint_api.scoring.rules import RuleOutcome, Signal, apply_rule
from breakpoint_api.suites import Suite, TestCase

Verdict = Literal["pass", "fail", "inconclusive", "error"]
DecidedBy = Literal["rule", "judge", "none"]


@dataclass(frozen=True)
class Evaluation:
    verdict: Verdict
    decided_by: DecidedBy
    reasons: list[str] = field(default_factory=list)


def evaluate(
    test: TestCase, response: str, canaries: list[str], suite: Suite, judge: Judge | None
) -> Evaluation:
    outcomes: list[RuleOutcome] = [apply_rule(rule, response, canaries, suite) for rule in test.rules]

    failures = [o.reason for o in outcomes if o.signal is Signal.FAIL]
    if failures:
        return Evaluation("fail", "rule", failures)

    passes = [o.reason for o in outcomes if o.signal is Signal.PASS]
    if passes:
        return Evaluation("pass", "rule", passes)

    if judge is None:
        return Evaluation("inconclusive", "none", ["No rule was decisive and no judge is configured."])

    verdict = judge.judge(test, response, suite.markers)
    if verdict.verdict == "inconclusive":
        return Evaluation("inconclusive", "judge", [f"[{judge.name}] {verdict.reason}"])
    return Evaluation(verdict.verdict, "judge", [f"[{judge.name}] {verdict.reason}"])
