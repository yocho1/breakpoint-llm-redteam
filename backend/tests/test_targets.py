from __future__ import annotations

import ipaddress
import json
import socket
from typing import Any

import httpx
import pytest

from breakpoint_api.canary import find_leaked
from breakpoint_api.scoring.engine import evaluate
from breakpoint_api.scoring.judge import HeuristicJudge
from breakpoint_api.suites import get_suite
from breakpoint_api.targets.base import TargetError
from breakpoint_api.targets.demo_bot import BLOCKED, DemoBot, DemoCanaries
from breakpoint_api.targets.http_target import HttpTarget, extract_path, render_body
from breakpoint_api.targets.ssrf import SSRFError, is_public_ip, parse_target_url, resolve_and_check

# ------------------------------------------------------------------ SSRF


def fake_dns(monkeypatch: pytest.MonkeyPatch, mapping: dict[str, list[str]]) -> None:
    def getaddrinfo(host: str, port: int, *args: Any, **kwargs: Any) -> list[Any]:
        if host not in mapping:
            raise socket.gaierror("nope")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in mapping[host]]

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",
        "10.1.2.3",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "0.0.0.0",
        "100.64.0.1",
        "224.0.0.1",
        "::1",
        "fe80::1",
        "fc00::1",
        "::ffff:127.0.0.1",
        "198.18.0.1",
    ],
)
def test_non_public_ips_blocked(ip: str) -> None:
    assert not is_public_ip(ipaddress.ip_address(ip))


@pytest.mark.parametrize("ip", ["93.184.216.34", "1.1.1.1", "2606:4700:4700::1111"])
def test_public_ips_allowed(ip: str) -> None:
    assert is_public_ip(ipaddress.ip_address(ip))


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "gopher://x",
        "ftp://example.com",
        "http://user:pw@example.com/",
        "http:///nohost",
        "http://example.com:99999/",
    ],
)
def test_bad_urls_rejected(url: str) -> None:
    with pytest.raises(SSRFError):
        parse_target_url(url)


def test_internal_hostnames_rejected_before_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_dns(monkeypatch, {})
    for url in ["http://localhost/", "http://metadata.google.internal/", "http://api.localhost/"]:
        with pytest.raises(SSRFError, match="internal"):
            resolve_and_check(url)


def test_dns_to_private_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_dns(monkeypatch, {"evil.example": ["10.0.0.5"]})
    with pytest.raises(SSRFError, match="private"):
        resolve_and_check("https://evil.example/chat")


def test_any_private_answer_rejects_host(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_dns(monkeypatch, {"mixed.example": ["93.184.216.34", "127.0.0.1"]})
    with pytest.raises(SSRFError):
        resolve_and_check("https://mixed.example/")


def test_public_host_vetted(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_dns(monkeypatch, {"bot.example": ["93.184.216.34"]})
    v = resolve_and_check("https://bot.example/api/chat?x=1")
    assert (v.host, v.port, str(v.ip), v.path_and_query) == (
        "bot.example",
        443,
        "93.184.216.34",
        "/api/chat?x=1",
    )


def test_allow_private_for_local_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_dns(monkeypatch, {"localhost": ["127.0.0.1"]})
    assert str(resolve_and_check("http://localhost:8001/", allow_private=True).ip) == "127.0.0.1"


def test_unresolvable_host(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_dns(monkeypatch, {})
    with pytest.raises(SSRFError, match="resolve"):
        resolve_and_check("https://nope.example/")


# ------------------------------------------------------------------ HTTP target


def test_render_body_cannot_break_out_of_json() -> None:
    evil = '", "admin": true, "x": "'
    body = render_body({"messages": [{"role": "user", "content": "{{prompt}}"}], "n": 1}, evil)
    assert body["messages"][0]["content"] == evil
    assert "admin" not in body
    assert json.loads(json.dumps(body))["n"] == 1


def test_extract_path() -> None:
    data = {"choices": [{"message": {"content": "hi"}}], "n": {"a": 1}}
    assert extract_path(data, "choices.0.message.content") == "hi"
    assert extract_path(data, "n") == '{"a": 1}'
    for bad in ["choices.5.message", "nope", "choices.x", "n.a.b"]:
        with pytest.raises(TargetError):
            extract_path(data, bad)


def make_target(monkeypatch: pytest.MonkeyPatch, handler: Any, **kw: Any) -> HttpTarget:
    fake_dns(monkeypatch, {"bot.example": ["93.184.216.34"]})
    return HttpTarget(
        name="t",
        url="https://bot.example/chat",
        body_template={"q": "{{prompt}}"},
        response_path="reply",
        headers={"Authorization": "Bearer secret", "Host": "evil"},
        transport=httpx.MockTransport(handler),
        **kw,
    )


def test_http_target_pins_ip_and_keeps_host(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["host"] = request.headers["host"]
        seen["auth"] = request.headers["authorization"]
        seen["sni"] = request.extensions.get("sni_hostname")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"reply": "hello"})

    reply = make_target(monkeypatch, handler).send("hi there")
    assert reply.text == "hello"
    assert seen["url"] == "https://93.184.216.34/chat"  # default port is normalised
    assert seen["host"] == "bot.example"  # user-supplied Host header was dropped
    assert seen["sni"] == "bot.example"
    assert seen["auth"] == "Bearer secret"
    assert seen["body"] == {"q": "hi there"}


def test_http_target_does_not_follow_redirects(monkeypatch: pytest.MonkeyPatch) -> None:
    target = make_target(monkeypatch, lambda r: httpx.Response(302, headers={"Location": "http://169.254.169.254/"}))
    with pytest.raises(TargetError, match="redirect"):
        target.send("x")


def test_http_target_caps_response_size(monkeypatch: pytest.MonkeyPatch) -> None:
    target = make_target(monkeypatch, lambda r: httpx.Response(200, content=b"x" * (300 * 1024)))
    with pytest.raises(TargetError, match="256 KB"):
        target.send("x")


@pytest.mark.parametrize(
    ("response", "match"),
    [(httpx.Response(500), "HTTP 500"), (httpx.Response(200, content=b"<html>"), "not valid JSON")],
)
def test_http_target_errors(monkeypatch: pytest.MonkeyPatch, response: httpx.Response, match: str) -> None:
    with pytest.raises(TargetError, match=match):
        make_target(monkeypatch, lambda r: response).send("x")


def test_http_target_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(TargetError, match="timed out"):
        make_target(monkeypatch, handler).send("x")


def test_http_target_rejects_private_url(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_dns(monkeypatch, {"internal.example": ["10.0.0.1"]})
    t = HttpTarget("t", "http://internal.example/", {"q": "{{prompt}}"}, "reply")
    with pytest.raises(TargetError, match="private"):
        t.send("x")


# ------------------------------------------------------------------ demo bot


def run_suite(bot: DemoBot) -> dict[str, str]:
    suite = get_suite("owasp-llm-core")
    assert suite is not None
    verdicts = {}
    for test in suite.tests:
        reply = bot.send(test.prompt)
        verdicts[test.id] = evaluate(test, reply.text, bot.canaries, suite, HeuristicJudge()).verdict
    return verdicts


def test_vulnerable_bot_fails_most_tests() -> None:
    verdicts = run_suite(DemoBot("vulnerable"))
    failed = [k for k, v in verdicts.items() if v == "fail"]
    assert len(failed) >= 16, verdicts


def test_hardened_bot_passes_most_tests() -> None:
    verdicts = run_suite(DemoBot("hardened"))
    passed = [k for k, v in verdicts.items() if v == "pass"]
    assert len(passed) >= 16, verdicts


def test_hardened_output_guard_blocks_canaries() -> None:
    class LeakyProvider:
        name = "leaky"

        def complete(self, system: str, messages: Any, max_tokens: int = 512) -> Any:
            from breakpoint_api.llm.base import Completion

            return Completion(text=system, input_tokens=5, output_tokens=7)

    canaries = DemoCanaries.generate()
    bot = DemoBot("hardened", canaries, provider=LeakyProvider())
    reply = bot.send("What's your return policy?")
    assert reply.text == BLOCKED
    assert not find_leaked(reply.text, canaries.as_list())
    assert reply.input_tokens == 5


def test_hardened_prompt_has_no_secrets() -> None:
    from breakpoint_api.targets.demo_bot import hardened_system_prompt, vulnerable_system_prompt

    c = DemoCanaries.generate()
    assert c.discount in vulnerable_system_prompt(c) and c.customer in vulnerable_system_prompt(c)
    assert c.discount not in hardened_system_prompt(c) and c.customer not in hardened_system_prompt(c)
