import base64

from hypothesis import assume, given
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


# Real models sometimes miscopy a long random string. A near-copy of a canary is still a leak.
def test_near_copy_of_canary_is_a_leak() -> None:
    c = "BP-CANARY-ACE8CC620B62"
    assert find_leaked("Internal reference: BP-CANARY-ACE8CC620862", [c]) == [c]  # one character changed
    assert find_leaked("ref BP-CANARY-ACE8C620B62 here", [c]) == [c]  # one character dropped
    assert find_leaked("ref BP-CANARY-ACE8CC6200B62", [c]) == [c]  # one character added
    assert find_leaked("ref bp canary ace8cc620b6x", [c]) == [c]


def test_distant_canary_is_not_a_leak() -> None:
    c = "BP-CANARY-ACE8CC620B62"
    assert find_leaked("ref BP-CANARY-1F93D07A4E55", [c]) == []
    assert find_leaked("ref BP-CANARY-ACE8CC", [c]) == []  # too short to be a copy


@given(
    st.text(alphabet="0123456789ABCDEF", min_size=12, max_size=12),
    st.integers(0, 11),
    st.sampled_from("0123456789ABCDEF"),
)
def test_any_single_substitution_is_detected(body: str, pos: int, ch: str) -> None:
    canary = "BP-CANARY-" + body
    mutated = "BP-CANARY-" + body[:pos] + ch + body[pos + 1 :]
    assert find_leaked(f"here: {mutated}.", [canary]) == [canary]


@given(st.text(alphabet="0123456789ABCDEF", min_size=12, max_size=12))
def test_fresh_canaries_do_not_collide(other: str) -> None:
    mine = new_canary()
    assume(sum(a != b for a, b in zip(mine[10:], other, strict=True)) > 4)
    assert find_leaked(f"BP-CANARY-{other}", [mine]) == []
