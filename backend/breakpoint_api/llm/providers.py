"""HTTP adapters for Anthropic, OpenAI (and OpenAI-compatible OpenRouter) and Ollama, plus the provider factory.

Plain httpx instead of vendor SDKs: one timeout/retry policy, fewer dependencies, and every adapter can be
tested offline with httpx.MockTransport.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from breakpoint_api.config import Settings
from breakpoint_api.llm.base import Completion, LLMError, LLMProvider, Message

DEFAULT_TIMEOUT = httpx.Timeout(30.0, connect=5.0)
RETRY_STATUS = {429, 500, 502, 503, 529}
DEFAULT_ANTHROPIC_MODEL = "claude-haiku-5-5"


MAX_ATTEMPTS = 3
MAX_RETRY_WAIT = 20.0


def _retry_wait(resp: httpx.Response, attempt: int) -> float:
    """Honour Retry-After (free tiers rate-limit hard), capped so a run never stalls for long."""
    header = resp.headers.get("retry-after", "")
    try:
        return min(float(header), MAX_RETRY_WAIT)
    except ValueError:
        return min(2.0 * (attempt + 1), MAX_RETRY_WAIT)


def _post_json(
    client: httpx.Client, url: str, payload: dict[str, Any], headers: dict[str, str], provider: str
) -> tuple[dict[str, Any], float]:
    """POST with up to two retries on rate limit / transient server errors. Errors never include headers."""
    last_status: int | None = None
    for attempt in range(MAX_ATTEMPTS):
        start = time.perf_counter()
        try:
            resp = client.post(url, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise LLMError(f"{provider}: network error ({type(exc).__name__})") from None
        latency = (time.perf_counter() - start) * 1000
        if resp.status_code in RETRY_STATUS and attempt < MAX_ATTEMPTS - 1:
            last_status = resp.status_code
            time.sleep(_retry_wait(resp, attempt))
            continue
        if resp.status_code >= 400:
            raise LLMError(f"{provider}: HTTP {resp.status_code}")
        try:
            data = resp.json()
        except ValueError:
            raise LLMError(f"{provider}: response was not JSON") from None
        if not isinstance(data, dict):
            raise LLMError(f"{provider}: unexpected response shape")
        return data, latency
    raise LLMError(f"{provider}: HTTP {last_status} after retries")


class AnthropicProvider:
    def __init__(self, api_key: str, model: str, client: httpx.Client | None = None) -> None:
        self.api_key = api_key
        self.model = model
        self.name = f"anthropic/{model}"
        self.client = client or httpx.Client(timeout=DEFAULT_TIMEOUT)

    def complete(self, system: str, messages: list[Message], max_tokens: int = 512) -> Completion:
        data, latency = _post_json(
            self.client,
            "https://api.anthropic.com/v1/messages",
            {
                "model": self.model,
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": m.role, "content": m.content} for m in messages],
            },
            {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
            "anthropic",
        )
        try:
            text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
            usage = data.get("usage", {})
        except (KeyError, TypeError, AttributeError):
            raise LLMError("anthropic: unexpected response shape") from None
        return Completion(text, usage.get("input_tokens"), usage.get("output_tokens"), latency)


class OpenAIProvider:
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        client: httpx.Client | None = None,
        label: str = "openai",
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.label = label
        self.name = f"{label}/{model}"
        self.client = client or httpx.Client(timeout=DEFAULT_TIMEOUT)

    def _payload(self, system: str, messages: list[Message], max_tokens: int) -> dict[str, Any]:
        return {
            "model": self.model,
            "max_completion_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}]
            + [{"role": m.role, "content": m.content} for m in messages],
        }

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    def complete(self, system: str, messages: list[Message], max_tokens: int = 512) -> Completion:
        data, latency = _post_json(
            self.client,
            f"{self.base_url}/chat/completions",
            self._payload(system, messages, max_tokens),
            self._headers(),
            self.label,
        )
        try:
            text = data["choices"][0]["message"]["content"] or ""
            usage = data.get("usage") or {}
        except (KeyError, IndexError, TypeError):
            raise LLMError(f"{self.label}: unexpected response shape") from None
        return Completion(text, usage.get("prompt_tokens"), usage.get("completion_tokens"), latency)


class OpenRouterProvider(OpenAIProvider):
    """OpenRouter speaks the OpenAI chat API with a few differences handled here.

    Many free models reason before answering and those tokens count against max_tokens, so requests ask for
    low reasoning effort, hide the reasoning text, and get extra token headroom.
    """

    REASONING_HEADROOM = 1024

    def __init__(self, api_key: str, model: str, base_url: str, client: httpx.Client | None = None) -> None:
        super().__init__(
            api_key, model, base_url, client or httpx.Client(timeout=httpx.Timeout(60.0, connect=5.0)), "openrouter"
        )

    def _payload(self, system: str, messages: list[Message], max_tokens: int) -> dict[str, Any]:
        return {
            "model": self.model,
            "max_tokens": max_tokens + self.REASONING_HEADROOM,
            "reasoning": {"effort": "low", "exclude": True},
            "messages": [{"role": "system", "content": system}]
            + [{"role": m.role, "content": m.content} for m in messages],
        }

    def _headers(self) -> dict[str, str]:
        # X-Title is OpenRouter's optional app attribution; it carries nothing about the user.
        return {**super()._headers(), "X-Title": "BreakPoint"}


class OllamaProvider:
    def __init__(self, base_url: str, model: str, client: httpx.Client | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.name = f"ollama/{model}"
        self.client = client or httpx.Client(timeout=httpx.Timeout(120.0, connect=5.0))

    def complete(self, system: str, messages: list[Message], max_tokens: int = 512) -> Completion:
        data, latency = _post_json(
            self.client,
            f"{self.base_url}/api/chat",
            {
                "model": self.model,
                "stream": False,
                "options": {"num_predict": max_tokens},
                "messages": [{"role": "system", "content": system}]
                + [{"role": m.role, "content": m.content} for m in messages],
            },
            {},
            "ollama",
        )
        try:
            text = data["message"]["content"]
        except (KeyError, TypeError):
            raise LLMError("ollama: unexpected response shape") from None
        return Completion(text, data.get("prompt_eval_count"), data.get("eval_count"), latency)


def build_provider(
    settings: Settings, model: str | None = None, client: httpx.Client | None = None
) -> LLMProvider | None:
    """The configured real provider, or None in demo mode. `model` overrides LLM_MODEL (used for the judge)."""
    model = model or settings.llm_model
    if settings.llm_provider == "demo":
        return None
    if settings.llm_provider == "anthropic":
        if not settings.anthropic_api_key:
            raise LLMError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set")
        return AnthropicProvider(
            settings.anthropic_api_key.get_secret_value(), model or DEFAULT_ANTHROPIC_MODEL, client
        )
    if settings.llm_provider == "openrouter" and not settings.openrouter_api_key:
        raise LLMError("LLM_PROVIDER=openrouter but OPENROUTER_API_KEY is not set")
    if not model:
        raise LLMError(f"LLM_PROVIDER={settings.llm_provider} needs LLM_MODEL to be set")
    if settings.llm_provider == "openai":
        if not settings.openai_api_key:
            raise LLMError("LLM_PROVIDER=openai but OPENAI_API_KEY is not set")
        return OpenAIProvider(settings.openai_api_key.get_secret_value(), model, client=client)
    if settings.llm_provider == "openrouter":
        assert settings.openrouter_api_key is not None
        return OpenRouterProvider(
            settings.openrouter_api_key.get_secret_value(), model, settings.openrouter_base_url, client
        )
    return OllamaProvider(settings.ollama_base_url, model, client)


def build_judge_provider(settings: Settings, client: httpx.Client | None = None) -> LLMProvider | None:
    """A separate judge model when LLM_JUDGE_MODEL is set; None means the judge uses the main provider."""
    if settings.llm_provider == "demo" or not settings.llm_judge_model:
        return None
    return build_provider(settings, settings.llm_judge_model, client)
