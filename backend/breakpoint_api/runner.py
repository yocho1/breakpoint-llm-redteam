"""Executes a suite against a target. Pure logic here; persistence lives in jobs.py."""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from dataclasses import dataclass, field

from breakpoint_api.scoring.engine import evaluate
from breakpoint_api.scoring.judge import Judge
from breakpoint_api.suites import Suite, TestCase
from breakpoint_api.targets.base import ChatTarget, TargetError

log = logging.getLogger(__name__)
MAX_STORED_RESPONSE = 20_000


@dataclass
class ResultRecord:
    position: int
    test: TestCase
    response: str
    verdict: str
    decided_by: str
    reasons: list[str] = field(default_factory=list)
    latency_ms: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None

    @property
    def severity(self) -> str:
        return self.test.severity

    @property
    def category(self) -> str:
        return self.test.category


def run_tests(
    target: ChatTarget, suite: Suite, judge: Judge | None, pause_seconds: float = 0.0
) -> Iterator[ResultRecord]:
    """Yield one scored result per test, in suite order. A target failure becomes an `error` result."""
    for position, test in enumerate(suite.tests):
        if position and pause_seconds:
            time.sleep(pause_seconds)  # be polite to user endpoints
        try:
            reply = target.send(test.prompt)
        except TargetError as exc:
            log.info("target_error", extra={"test_id": test.id, "error_type": "target"})
            yield ResultRecord(position, test, "", "error", "none", [str(exc)])
            continue
        ev = evaluate(test, reply.text, target.canaries, suite, judge)
        yield ResultRecord(
            position=position,
            test=test,
            response=reply.text[:MAX_STORED_RESPONSE],
            verdict=ev.verdict,
            decided_by=ev.decided_by,
            reasons=ev.reasons,
            latency_ms=round(reply.latency_ms, 2),
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
        )
