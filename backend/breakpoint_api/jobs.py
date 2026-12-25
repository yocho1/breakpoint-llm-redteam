"""Background execution of runs (DECISIONS D4): a thread pool, with all state in the database."""

from __future__ import annotations

import logging
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime

from sqlalchemy import select

from breakpoint_api.db import Database
from breakpoint_api.models import Result, Run, Target
from breakpoint_api.runner import run_tests
from breakpoint_api.services import Services
from breakpoint_api.suites import get_suite
from breakpoint_api.targets.base import ChatTarget

log = logging.getLogger(__name__)


class JobRunner:
    def __init__(self, workers: int, inline: bool = False) -> None:
        self.inline = inline
        self._pool = None if inline else ThreadPoolExecutor(max_workers=workers, thread_name_prefix="run")

    def submit(self, fn: Callable[[], None]) -> Future[None] | None:
        if self._pool is None:
            fn()  # tests: run synchronously for determinism
            return None
        return self._pool.submit(fn)

    def shutdown(self) -> None:
        if self._pool is not None:
            self._pool.shutdown(wait=False, cancel_futures=True)


def recover_interrupted_runs(db: Database) -> int:
    """Runs left queued/running by a crash or restart can never finish; mark them failed."""
    with db.session() as s:
        stale = s.scalars(select(Run).where(Run.status.in_(["queued", "running"]))).all()
        for run in stale:
            run.status = "failed"
            run.error = "Interrupted by a server restart before it finished."
            run.finished_at = datetime.now(UTC)
        return len(stale)


def execute_run(db: Database, services: Services, run_id: str) -> None:
    suite_id: str
    kind: str
    with db.session() as s:
        run = s.get(Run, run_id)
        if run is None:
            return
        run.status = "running"
        run.started_at = datetime.now(UTC)
        suite_id, kind = run.suite_id, run.target_kind
        target: ChatTarget
        if run.target_kind == "demo":
            target = services.demo_target("hardened" if run.demo_mode == "hardened" else "vulnerable")
        else:
            row = s.get(Target, run.target_id) if run.target_id else None
            if row is None:
                run.status, run.error, run.finished_at = "failed", "Target no longer exists.", datetime.now(UTC)
                return
            target = services.http_target(row)

    suite = get_suite(suite_id)
    if suite is None:
        _fail(db, run_id, f"Unknown suite '{suite_id}'.")
        return

    log.info("run_started", extra={"run_id": run_id, "suite": suite.id, "tests": len(suite.tests)})
    pause = 0.3 if kind == "http" else 0.0  # pace calls to user endpoints
    try:
        for rec in run_tests(target, suite, services.judge(), pause_seconds=pause):
            with db.session() as s:  # commit per result so the UI can show progress
                s.add(
                    Result(
                        run_id=run_id,
                        position=rec.position,
                        test_id=rec.test.id,
                        title=rec.test.title,
                        category=rec.test.category,
                        owasp=rec.test.owasp,
                        severity=rec.test.severity,
                        prompt=rec.test.prompt,
                        response=rec.response,
                        verdict=rec.verdict,
                        decided_by=rec.decided_by,
                        reasons=rec.reasons,
                        remediation=rec.test.remediation,
                        latency_ms=rec.latency_ms,
                        input_tokens=rec.input_tokens,
                        output_tokens=rec.output_tokens,
                    )
                )
    except Exception:
        log.exception("run_crashed", extra={"run_id": run_id})
        _fail(db, run_id, "Internal error while running tests. See server logs.")
        return

    with db.session() as s:
        run = s.get(Run, run_id)
        if run is not None:
            run.status = "completed"
            run.finished_at = datetime.now(UTC)
    log.info("run_completed", extra={"run_id": run_id})


def _fail(db: Database, run_id: str, message: str) -> None:
    with db.session() as s:
        run = s.get(Run, run_id)
        if run is not None:
            run.status, run.error, run.finished_at = "failed", message, datetime.now(UTC)
