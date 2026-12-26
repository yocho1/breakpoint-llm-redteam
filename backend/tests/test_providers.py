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
    build_judge_provider,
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
    assert build_provider(Settings(_env_file=None, llm_provider="demo")) is None
    p = build_provider(Settings(_env_file=None, llm_provider="anthropic", anthropic_api_key="k"))  # type: ignore[arg-type]
    assert p is not None and p.name == "anthropic/claude-haiku-5-5"
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        build_provider(Settings(_env_file=None, llm_provider="anthropic", anthropic_api_key=None))
    with pytest.raises(LLMError, match="LLM_MODEL"):
        build_provider(Settings(_env_file=None, llm_provider="openai", openai_api_key="k", llm_model=""))  # type: ignore[arg-type]
    o = build_provider(Settings(_env_file=None, llm_provider="ollama", llm_model="llama3"))
    assert o is not None and o.name == "ollama/llama3"


def test_settings_normalise_postgres_url() -> None:
    assert Settings(_env_file=None, database_url="postgres://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    assert (
        Settings(_env_file=None, database_url="postgresql://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    )
    assert Settings(_env_file=None, llm_price_input_per_mtok="").llm_price_input_per_mtok is None  # type: ignore[arg-type]


def test_openrouter_request_and_parse() -> None:
    seen: dict[str, Any] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"] = str(req.url)
        seen["headers"] = dict(req.headers)
        seen["body"] = json.loads(req.content)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "hi"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 1}},
        )

    s = Settings(
        _env_file=None, llm_provider="openrouter", openrouter_api_key="or-k", llm_model="google/gemma-4-31b-it:free"
    )  # type: ignore[arg-type,call-arg]
    p = build_provider(s, client=client(handler))
    assert p is not None and p.name == "openrouter/google/gemma-4-31b-it:free"
    out = p.complete("sys", MSGS, 100)
    assert (out.text, out.input_tokens) == ("hi", 5)
    assert seen["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert seen["headers"]["authorization"] == "Bearer or-k"
    assert seen["headers"]["x-title"] == "BreakPoint"
    body = seen["body"]
    assert body["model"] == "google/gemma-4-31b-it:free"
    # OpenRouter takes max_tokens; reasoning tokens count against it, so it gets headroom and low effort.
    assert "max_completion_tokens" not in body and body["max_tokens"] >= 100
    assert body["reasoning"] == {"effort": "low", "exclude": True}


def test_openrouter_needs_key_and_model() -> None:
    with pytest.raises(LLMError, match="OPENROUTER_API_KEY"):
        build_provider(Settings(_env_file=None, llm_provider="openrouter", llm_model="m"))  # type: ignore[call-arg]
    with pytest.raises(LLMError, match="LLM_MODEL"):
        build_provider(Settings(_env_file=None, llm_provider="openrouter", openrouter_api_key="k"))  # type: ignore[arg-type,call-arg]


def test_judge_model_override() -> None:
    s = Settings(  # type: ignore[call-arg]
        _env_file=None,
        llm_provider="openrouter",
        openrouter_api_key="k",  # type: ignore[arg-type]
        llm_model="bot-model:free",
        llm_judge_model="judge-model:free",
    )
    judge = build_judge_provider(s)
    assert judge is not None and judge.name == "openrouter/judge-model:free"
    assert (
        build_judge_provider(Settings(_env_file=None, llm_provider="openrouter", openrouter_api_key="k", llm_model="m"))
        is None
    )  # type: ignore[arg-type,call-arg]


def test_services_use_separate_judge() -> None:
    from breakpoint_api.services import Services

    s = Settings(  # type: ignore[call-arg]
        _env_file=None,
        llm_provider="openrouter",
        openrouter_api_key="k",  # type: ignore[arg-type]
        llm_model="bot:free",
        llm_judge_model="judge:free",
    )
    svc = Services.from_settings(s)
    assert svc.provider_name == "openrouter/bot:free"
    assert svc.judge().name == "llm:openrouter/judge:free"


def test_retry_after_is_honoured(monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []
    monkeypatch.setattr("breakpoint_api.llm.providers.time.sleep", slept.append)
    calls = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(429, headers={"Retry-After": "4"})
        return httpx.Response(200, json={"message": {"content": "third time"}})

    assert OllamaProvider("http://o", "m", client(handler)).complete("s", MSGS).text == "third time"
    assert slept == [4.0, 4.0]


def test_retry_after_is_capped(monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []
    monkeypatch.setattr("breakpoint_api.llm.providers.time.sleep", slept.append)
    responses = iter(
        [httpx.Response(429, headers={"Retry-After": "3600"}), httpx.Response(200, json={"message": {"content": "ok"}})]
    )
    OllamaProvider("http://o", "m", client(lambda r: next(responses))).complete("s", MSGS)
    assert slept == [20.0]
