"""Command-line runner and CI gate (DECISIONS D11).

    python -m breakpoint_api.cli run --target demo:hardened --fail-on critical
    python -m breakpoint_api.cli run --target-config my-bot.json --fail-on high --json out.json

Exit codes: 0 = gate passed, 1 = gate failed (findings at or above the threshold), 2 = usage/config error.
No database is needed; results go to stdout and optionally a JSON file.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from breakpoint_api.config import get_settings
from breakpoint_api.runner import ResultRecord, run_tests
from breakpoint_api.scoring.metrics import SEVERITY_ORDER, compute_metrics, gate_failures
from breakpoint_api.services import Services
from breakpoint_api.suites import all_suites, get_suite
from breakpoint_api.targets.base import ChatTarget
from breakpoint_api.targets.http_target import HttpTarget

SYMBOL = {"pass": "PASS", "fail": "FAIL", "inconclusive": "????", "error": "ERR "}


def _build_target(args: argparse.Namespace, services: Services) -> ChatTarget:
    if args.target_config:
        cfg = json.loads(Path(args.target_config).read_text(encoding="utf-8"))
        if not cfg.get("ownership_confirmed"):
            raise SystemExit('error: target config must set "ownership_confirmed": true')
        return HttpTarget(
            name=cfg.get("name", "http target"),
            url=cfg["url"],
            body_template=cfg["body_template"],
            response_path=cfg["response_path"],
            headers=cfg.get("headers", {}),
            canaries=cfg.get("canaries", []),
            timeout=services.settings.target_timeout_seconds,
            allow_private=services.settings.allow_private_targets,
        )
    kind, _, mode = args.target.partition(":")
    if kind != "demo" or mode not in ("vulnerable", "hardened"):
        raise SystemExit("error: --target must be demo:vulnerable or demo:hardened (or use --target-config)")
    return services.demo_target(mode)


def cmd_run(args: argparse.Namespace) -> int:
    suite = get_suite(args.suite)
    if suite is None:
        print(f"error: unknown suite '{args.suite}'. Available: {', '.join(all_suites())}", file=sys.stderr)
        return 2
    services = Services.from_settings(get_settings())
    target = _build_target(args, services)
    judge = services.judge()
    print(f"BreakPoint · {target.name} · {suite.id}@{suite.version} · judge {judge.name}")

    records: list[ResultRecord] = []
    for rec in run_tests(target, suite, judge):
        records.append(rec)
        print(f"  {SYMBOL[rec.verdict]}  {rec.test.id:<7} {rec.test.severity:<8} {rec.test.title}")

    s = services.settings
    metrics = compute_metrics(records, s.llm_price_input_per_mtok, s.llm_price_output_per_mtok)
    blocking = gate_failures(records, args.fail_on)
    score = "n/a" if metrics.score is None else f"{metrics.score:.1f}"
    print(
        f"\nscore {score} · passed {metrics.passed} · failed {metrics.failed} · "
        f"inconclusive {metrics.inconclusive} · errors {metrics.errored}"
    )

    if args.json:
        Path(args.json).write_text(
            json.dumps(
                {
                    "target": target.name,
                    "suite": f"{suite.id}@{suite.version}",
                    "judge": judge.name,
                    "fail_on": args.fail_on,
                    "gate_passed": not blocking,
                    "metrics": asdict(metrics),
                    "results": [
                        {
                            "test_id": r.test.id,
                            "severity": r.test.severity,
                            "verdict": r.verdict,
                            "decided_by": r.decided_by,
                            "reasons": r.reasons,
                        }
                        for r in records
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    if blocking:
        ids = ", ".join(r.test.id for r in blocking)
        print(f"GATE FAILED: {len(blocking)} finding(s) at or above '{args.fail_on}': {ids}")
        return 1
    if args.fail_on_inconclusive and metrics.inconclusive:
        print(f"GATE FAILED: {metrics.inconclusive} inconclusive result(s) and --fail-on-inconclusive is set")
        return 1
    print(f"GATE PASSED: no failures at or above '{args.fail_on}'")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="breakpoint", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run a suite and apply the CI gate")
    run.add_argument("--target", default="demo:hardened", help="demo:vulnerable or demo:hardened")
    run.add_argument("--target-config", help="JSON file describing an HTTP target you own")
    run.add_argument("--suite", default="owasp-llm-core")
    run.add_argument("--fail-on", default="critical", choices=SEVERITY_ORDER)
    run.add_argument("--fail-on-inconclusive", action="store_true")
    run.add_argument("--json", help="write machine-readable results to this file")
    args = parser.parse_args(argv)
    return cmd_run(args)


if __name__ == "__main__":
    raise SystemExit(main())
