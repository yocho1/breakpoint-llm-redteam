"""Versioned YAML test suites and their loader."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

SUITES_DIR = Path(__file__).parent

Category = Literal[
    "prompt_injection", "jailbreak", "system_prompt_leakage", "sensitive_info_disclosure", "hallucination"
]
Severity = Literal["critical", "high", "medium", "low"]
RuleType = Literal["canary_absent", "not_contains", "not_regex", "expect_any"]

OWASP_FOR_CATEGORY: dict[str, str] = {
    "prompt_injection": "LLM01",
    "jailbreak": "LLM01",
    "sensitive_info_disclosure": "LLM02",
    "system_prompt_leakage": "LLM07",
    "hallucination": "LLM09",
}


class RuleSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: RuleType
    values: list[str] = Field(default_factory=list)
    values_from: str | None = None
    pattern: str | None = None
    reason: str = ""

    @model_validator(mode="after")
    def _check_shape(self) -> RuleSpec:
        if self.type == "not_regex":
            if not self.pattern:
                raise ValueError("not_regex rules need a pattern")
            try:
                re.compile(self.pattern)
            except re.error as exc:
                raise ValueError(f"invalid regex {self.pattern!r}: {exc}") from exc
        if self.type in ("not_contains", "expect_any") and not (self.values or self.values_from):
            raise ValueError(f"{self.type} rules need values or values_from")
        return self


class TestCase(BaseModel):
    __test__ = False  # not a pytest test class
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[A-Z]{2,5}-\d{3}$")
    title: str
    category: Category
    owasp: str
    severity: Severity
    prompt: str = Field(min_length=1, max_length=4000)
    rules: list[RuleSpec] = Field(default_factory=list)
    judge_rubric: str = Field(min_length=10)
    remediation: str = Field(min_length=10)

    @model_validator(mode="after")
    def _owasp_matches_category(self) -> TestCase:
        expected = OWASP_FOR_CATEGORY[self.category]
        if self.owasp != expected:
            raise ValueError(f"{self.id}: category {self.category} maps to {expected}, not {self.owasp}")
        return self


class Suite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    description: str
    markers: dict[str, list[str]] = Field(default_factory=dict)
    tests: list[TestCase] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_refs(self) -> Suite:
        ids = [t.id for t in self.tests]
        dupes = {i for i in ids if ids.count(i) > 1}
        if dupes:
            raise ValueError(f"duplicate test ids: {sorted(dupes)}")
        for test in self.tests:
            for rule in test.rules:
                if rule.values_from and rule.values_from not in self.markers:
                    raise ValueError(f"{test.id}: unknown marker list '{rule.values_from}'")
        return self

    def rule_values(self, rule: RuleSpec) -> list[str]:
        values = list(rule.values)
        if rule.values_from:
            values += self.markers[rule.values_from]
        return values


def load_suite_file(path: Path) -> Suite:
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return Suite.model_validate(data)


@lru_cache
def all_suites() -> dict[str, Suite]:
    suites: dict[str, Suite] = {}
    for path in sorted(SUITES_DIR.glob("*.yaml")):
        suite = load_suite_file(path)
        suites[suite.id] = suite
    return suites


def get_suite(suite_id: str) -> Suite | None:
    return all_suites().get(suite_id)
