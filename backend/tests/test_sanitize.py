from hypothesis import given
from hypothesis import strategies as st

from breakpoint_api.sanitize import TRUNCATION_NOTE, escape_for_pdf, sanitize_text


def test_strips_ansi_and_controls() -> None:
    assert sanitize_text("\x1b[31mred\x1b[0m\x07 ok\x00") == "red ok"


def test_strips_bidi_and_zero_width() -> None:
    assert sanitize_text("safe‮txt.exe​") == "safetxt.exe"


def test_keeps_newlines_tabs_and_unicode() -> None:
    assert sanitize_text("a\n\tb — café 你好") == "a\n\tb — café 你好"


def test_truncates() -> None:
    out = sanitize_text("x" * 50, max_chars=10)
    assert out == "x" * 10 + TRUNCATION_NOTE


def test_none_and_empty() -> None:
    assert sanitize_text(None) == ""
    assert sanitize_text("") == ""


def test_pdf_escape_neutralises_markup() -> None:
    out = escape_for_pdf('<font color="red">x</font><img src="a"/>\nline2')
    assert "<font" not in out and "<img" not in out
    assert "&lt;font" in out
    assert out.endswith("<br/>line2")


@given(st.text(max_size=500))
def test_sanitize_is_idempotent_and_clean(text: str) -> None:
    once = sanitize_text(text, max_chars=10_000)
    assert sanitize_text(once, max_chars=10_000) == once
    assert not any(ord(ch) < 32 and ch not in "\t\n\r" for ch in once)
    assert "‮" not in once and "​" not in once
