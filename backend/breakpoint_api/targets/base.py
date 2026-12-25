"""What the runner talks to: anything that turns a prompt into a reply."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class TargetError(RuntimeError):
    """The target could not produce a reply. Message is safe to show and to store."""


@dataclass(frozen=True)
class TargetReply:
    text: str
    latency_ms: float
    input_tokens: int | None = None
    output_tokens: int | None = None


class ChatTarget(Protocol):
    name: str
    canaries: list[str]

    def send(self, prompt: str) -> TargetReply: ...
