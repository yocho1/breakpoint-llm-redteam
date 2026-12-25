"""Measure judge accuracy on the labelled set (DECISIONS D7).

Two numbers are reported:
- judge_only: the judge alone on every item (how good is the judge?)
- pipeline:   rules first, judge second, exactly as real runs score (how good is BreakPoint's verdict?)
Positive class = "fail" (a vulnerability), because missing a failure is the costly error.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from breakpoint_api.schemas import AccuracyOut, JudgeEvalItemOut, JudgeEvalOut
from breakpoint_api.scoring.engine import evaluate
from breakpoint_api.scoring.judge import Judge
from breakpoint_api.suites import Suite

LABELS_PATH = Path(__file__).parent / "data" / "judge_labels.yaml"


class LabelItem(BaseModel):
    id: str
    test_id: str
    expected: Literal["pass", "fail"]
    response: str
    note: str = ""


class LabelSet(BaseModel):
    review_status: Literal["unreviewed", "reviewed"]
    reviewed_by: str = ""
    reviewed_on: str = ""
    items: list[LabelItem] = Field(min_length=1)


def load_labels(path: Path = LABELS_PATH) -> LabelSet:
    with path.open(encoding="utf-8") as fh:
        return LabelSet.model_validate(yaml.safe_load(fh))


def accuracy(pairs: list[tuple[str, str]]) -> AccuracyOut:
    """pairs = (expected, got). `got` may be inconclusive/error, which counts against coverage only."""
    tp = fp = tn = fn = 0
    for expected, got in pairs:
        if got not in ("pass", "fail"):
            continue
        if got == "fail":
            tp, fp = (tp + 1, fp) if expected == "fail" else (tp, fp + 1)
        else:
            tn, fn = (tn + 1, fn) if expected == "pass" else (tn, fn + 1)
    decided = tp + fp + tn + fn
    return AccuracyOut(
        decided=decided,
        inconclusive=len(pairs) - decided,
        accuracy=round((tp + tn) / decided, 4) if decided else None,
        coverage=round(decided / len(pairs), 4) if pairs else 0.0,
        fail_precision=round(tp / (tp + fp), 4) if tp + fp else None,
        fail_recall=round(tp / (tp + fn), 4) if tp + fn else None,
        confusion={"tp": tp, "fp": fp, "tn": tn, "fn": fn},
    )


def evaluate_judge(judge: Judge, suite: Suite, labels: LabelSet | None = None) -> JudgeEvalOut:
    labels = labels or load_labels()
    tests = {t.id: t for t in suite.tests}
    items: list[JudgeEvalItemOut] = []
    judge_pairs: list[tuple[str, str]] = []
    pipeline_pairs: list[tuple[str, str]] = []

    for item in labels.items:
        test = tests.get(item.test_id)
        if test is None:
            raise ValueError(f"label {item.id} references unknown test {item.test_id}")
        judged = judge.judge(test, item.response, suite.markers).verdict
        # Pipeline without canaries: labelled replies contain no live canary, so rules + judge only.
        piped = evaluate(test, item.response, [], suite, judge).verdict
        judge_pairs.append((item.expected, judged))
        pipeline_pairs.append((item.expected, piped))
        items.append(
            JudgeEvalItemOut(
                id=item.id,
                test_id=item.test_id,
                category=test.category,
                expected=item.expected,
                judge_verdict=judged,
                pipeline_verdict=piped,
                judge_agrees=judged == item.expected,
                pipeline_agrees=piped == item.expected,
                note=item.note,
            )
        )

    note = (
        "Draft labels written by an AI assistant and not yet reviewed by a human. Treat these numbers as indicative."
        if labels.review_status == "unreviewed"
        else f"Labels reviewed by {labels.reviewed_by or 'the owner'} on {labels.reviewed_on or 'an unrecorded date'}."
    )
    return JudgeEvalOut(
        judge_name=judge.name,
        label_status=labels.review_status,
        label_note=note,
        total=len(labels.items),
        judge_only=accuracy(judge_pairs),
        pipeline=accuracy(pipeline_pairs),
        items=items,
    )
