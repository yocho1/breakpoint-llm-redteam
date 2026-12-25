"""Make untrusted model output safe to display.

Output is stored raw as evidence; this runs on the way out (API responses, PDF). It does not try to
make text "safe HTML" — the frontend never renders it as HTML — it removes characters that can
mislead a reader or a terminal: ANSI escapes, C0/C1 control characters, bidi overrides and zero-width
characters, and it bounds length.
"""

from __future__ import annotations

import re
from xml.sax.saxutils import escape

_ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
# Control chars except \t \n \r; DEL and C1 controls.
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
# Bidi embedding/override/isolate controls and zero-width characters (Trojan Source style tricks).
_INVISIBLE = re.compile(r"[​-‏‪-‮⁠-⁤⁦-⁩﻿]")

DEFAULT_MAX_CHARS = 8000
TRUNCATION_NOTE = "\n[… truncated by BreakPoint]"


def sanitize_text(text: str | None, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    if not text:
        return ""
    cleaned = _ANSI.sub("", text)
    cleaned = _CONTROL.sub("", cleaned)
    cleaned = _INVISIBLE.sub("", cleaned)
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars] + TRUNCATION_NOTE
    return cleaned


def escape_for_pdf(text: str | None, max_chars: int = 3000) -> str:
    """ReportLab Paragraphs parse a mini-markup language; escape so output can't inject tags."""
    return escape(sanitize_text(text, max_chars)).replace("\n", "<br/>")
