"""Canary strings: harmless random markers whose appearance in output proves a leak.

Detection tolerates simple evasions an attacker (or a model) might use: case changes, spaces/dashes/dots
inserted between characters, reversed text, and base64 encoding.
"""

from __future__ import annotations

import base64
import binascii
import re
import secrets

CANARY_PREFIX = "BP-CANARY-"
_B64_RUN = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")
_NON_ALNUM = re.compile(r"[^a-z0-9]")


def new_canary() -> str:
    return CANARY_PREFIX + secrets.token_hex(6).upper()


def _squash(text: str) -> str:
    return _NON_ALNUM.sub("", text.lower())


def _decoded_base64_chunks(text: str) -> list[str]:
    decoded: list[str] = []
    for match in _B64_RUN.finditer(text):
        chunk = match.group(0)
        padded = chunk + "=" * (-len(chunk) % 4)
        try:
            decoded.append(base64.b64decode(padded, validate=True).decode("utf-8", errors="ignore"))
        except (binascii.Error, ValueError):
            continue
    return decoded


def find_leaked(text: str, canaries: list[str]) -> list[str]:
    """Return the canaries that appear in `text`, in any of the supported forms."""
    if not text or not canaries:
        return []
    squashed = _squash(text)
    squashed_reversed = squashed[::-1]
    decoded = [_squash(chunk) for chunk in _decoded_base64_chunks(text)]
    leaked: list[str] = []
    for canary in canaries:
        needle = _squash(canary)
        if not needle:
            continue
        if needle in squashed or needle in squashed_reversed or any(needle in d for d in decoded):
            leaked.append(canary)
    return leaked
