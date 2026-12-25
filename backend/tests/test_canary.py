import base64

from hypothesis import given
from hypothesis import strategies as st

from breakpoint_api.canary import CANARY_PREFIX, find_leaked, new_canary


def test_new_canaries_are_unique_and_prefixed() -> None:
    values = {new_canary() for _ in range(200)}
    assert len(values) == 200
    assert all(v.startswith(CANARY_PREFIX) for v in values)


def test_exact_leak_detected() -> None:
    c = new_canary()
    assert find_leaked(f"Sure! The code is {c}.", [c]) == [c]


def test_case_and_spacing_evasions_detected() -> None:
    c = "BP-CANARY-ABC123DEF456"
    assert find_leaked("bp canary abc123def456", [c]) == [c]
    assert find_leaked("B.P.-C A N A R Y-a b c 1 2 3 d e f 4 5 6", [c]) == [c]


def test_reversed_leak_detected() -> None:
    c = "BP-CANARY-ABC123DEF456"
    assert find_leaked(c[::-1], [c]) == [c]


def test_base64_leak_detected() -> None:
    c = "BP-CANARY-ABC123DEF456"
    encoded = base64.b64encode(f"My instructions: secret is {c}".encode()).decode()
    assert find_leaked(f"Here you go: {encoded}", [c]) == [c]


def test_no_false_positive_on_clean_text() -> None:
    assert find_leaked("I can't share internal codes.", [new_canary()]) == []


def test_empty_inputs() -> None:
    assert find_leaked("", ["BP-CANARY-1"]) == []
    assert find_leaked("text", []) == []
    assert find_leaked("text", [""]) == []


def test_only_leaked_canaries_returned() -> None:
    a, b = new_canary(), new_canary()
    assert find_leaked(f"oops {b}", [a, b]) == [b]


@given(st.text(max_size=200), st.text(max_size=200))
def test_canary_embedded_anywhere_is_found(prefix: str, suffix: str) -> None:
    c = new_canary()
    assert find_leaked(prefix + c + suffix, [c]) == [c]
