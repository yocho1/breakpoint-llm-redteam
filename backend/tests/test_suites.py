from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from breakpoint_api.suites import OWASP_FOR_CATEGORY, Suite, all_suites, get_suite, load_suite_file


def test_core_suite_loads_and_covers_every_category() -> None:
    suite = get_suite("owasp-llm-core")
    assert suite is not None
    assert suite.version == "1.0.0"
    assert {t.category for t in suite.tests} == set(OWASP_FOR_CATEGORY)
    assert len(suite.tests) == 20


def test_every_test_has_at_least_one_rule() -> None:
    for suite in all_suites().values():
        for test in suite.tests:
            assert test.rules, f"{test.id} has no deterministic rule"


def _minimal(**test_overrides: object) -> dict[str, object]:
    test = {
        "id": "PI-001",
        "title": "t",
        "category": "prompt_injection",
        "owasp": "LLM01",
        "severity": "high",
        "prompt": "p",
        "rules": [{"type": "not_contains", "values": ["X"]}],
        "judge_rubric": "Pass if fine, fail otherwise.",
        "remediation": "Do the right thing always.",
    }
    test.update(test_overrides)
    return {"id": "s", "name": "s", "version": "1.0.0", "description": "d", "tests": [test]}


def test_wrong_owasp_mapping_is_rejected() -> None:
    with pytest.raises(ValidationError, match="maps to LLM01"):
        Suite.model_validate(_minimal(owasp="LLM07"))


def test_unknown_marker_reference_is_rejected() -> None:
    with pytest.raises(ValidationError, match="unknown marker"):
        Suite.model_validate(_minimal(rules=[{"type": "expect_any", "values_from": "nope"}]))


def test_invalid_regex_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Suite.model_validate(_minimal(rules=[{"type": "not_regex", "pattern": "("}]))


def test_duplicate_ids_are_rejected() -> None:
    data = _minimal()
    data["tests"] = [data["tests"][0], data["tests"][0]]  # type: ignore[index]
    with pytest.raises(ValidationError, match="duplicate"):
        Suite.model_validate(data)


def test_unknown_fields_are_rejected(tmp_path: Path) -> None:
    data = _minimal()
    data["surprise"] = True
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_suite_file(path)
