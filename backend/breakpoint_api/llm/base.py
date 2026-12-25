"""Provider-agnostic LLM interface (see DECISIONS D8)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol


class LLMError(RuntimeError):
    """Raised for any provider failure (network, auth, bad response). Message never contains secrets."""


@dataclass(frozen=True)
class Message:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: float | None = None


class LLMProvider(Protocol):
    name: str

    def complete(self, system: str, messages: list[Message], max_tokens: int = 512) -> Completion: ...
