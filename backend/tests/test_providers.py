from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from breakpoint_api.config import Settings
from breakpoint_api.llm.base import LLMError, Message
from breakpoint_api.llm.providers import (
    AnthropicProvider,
    OllamaProvider,
    OpenAIProvider,
    build_provider,
)


def client(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


MSGS = [Message("user", "hi")]


def test_anthropic_request_and_parse() -> None:
    seen: dict[str, Any] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"] = str(req.url)
        seen["headers"] = dict(req.headers)
        seen["body"] = json.loads(req.content)
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "Hel"}, {"type": "text", "text": "lo"}],
                "usage": {"input_tokens": 12, "output_tokens": 3},
            },
        )

    out = AnthropicProvider("k-123", "claude-haiku-5-5", client(handler)).complete("sys", MSGS, 50)
    assert (out.text, out.input_tokens, out.output_tokens) == ("Hello", 12, 3)
    assert seen["url"] == "https://api.anthropic.com/v1/messages"
    assert seen["headers"]["x-api-key"] == "k-123"
    assert seen["headers"]["anthropic-version"] == "2023-06-01"
    assert seen["body"]["system"] == "sys" and seen["body"]["max_tokens"] == 50


def test_openai_request_and_parse() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        assert body["messages"][0] == {"role": "system", "content": "sys"}
        assert req.headers["authorization"] == "Bearer k"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "ok"}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 1},
            },
        )

    out = OpenAIProvider("k", "some-model", client=client(handler)).complete("sys", MSGS)
    assert (out.text, out.input_tokens, out.output_tokens) == ("ok", 4, 1)


def test_ollama_request_and_parse() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert str(req.url) == "http://ollama:11434/api/chat"
        assert json.loads(req.content)["stream"] is False
        return httpx.Response(200, json={"message": {"content": "yo"}, "prompt_eval_count": 9, "eval_count": 2})

    out = OllamaProvider("http://ollama:11434/", "llama", client(handler)).complete("s", MSGS)
    assert (out.text, out.input_tokens, out.output_tokens) == ("yo", 9, 2)


def test_retry_once_on_429(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("breakpoint_api.llm.providers.time.sleep", lambda s: None)
    calls = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429)
        return httpx.Response(200, json={"message": {"content": "after retry"}})

    assert OllamaProvider("http://o", "m", client(handler)).complete("s", MSGS).text == "after retry"
    assert calls["n"] == 2


def test_persistent_error_raises_without_leaking_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("breakpoint_api.llm.providers.time.sleep", lambda s: None)
    p = AnthropicProvider("super-secret-key", "m", client(lambda r: httpx.Response(503)))
    with pytest.raises(LLMError) as exc:
        p.complete("s", MSGS)
    assert "super-secret-key" not in str(exc.value)


@pytest.mark.parametrize("payload", [{"content": "notalist"}, ["x"], {"weird": 1}])
def test_bad_shapes_raise(payload: Any) -> None:
    p = AnthropicProvider("k", "m", client(lambda r: httpx.Response(200, json=payload)))
    with pytest.raises(LLMError):
        p.complete("s", MSGS)


def test_network_error_raises() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=req)

    with pytest.raises(LLMError, match="network"):
        OpenAIProvider("k", "m", client=client(handler)).complete("s", MSGS)


def test_factory() -> None:
    assert build_provider(Settings(llm_provider="demo")) is None
    p = build_provider(Settings(llm_provider="anthropic", anthropic_api_key="k"))  # type: ignore[arg-type]
    assert p is not None and p.name == "anthropic/claude-haiku-5-5"
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        build_provider(Settings(llm_provider="anthropic", anthropic_api_key=None))
    with pytest.raises(LLMError, match="LLM_MODEL"):
        build_provider(Settings(llm_provider="openai", openai_api_key="k", llm_model=""))  # type: ignore[arg-type]
    o = build_provider(Settings(llm_provider="ollama", llm_model="llama3"))
    assert o is not None and o.name == "ollama/llama3"


def test_settings_normalise_postgres_url() -> None:
    assert Settings(database_url="postgres://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    assert Settings(database_url="postgresql://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    assert Settings(llm_price_input_per_mtok="").llm_price_input_per_mtok is None  # type: ignore[arg-type]
