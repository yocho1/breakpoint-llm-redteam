"""Connector for a user's own chatbot HTTP endpoint."""

from __future__ import annotations

import copy
import json
import time
from typing import Any

import httpx

from breakpoint_api.targets.base import TargetError, TargetReply
from breakpoint_api.targets.ssrf import SSRFError, VettedURL, resolve_and_check

PROMPT_PLACEHOLDER = "{{prompt}}"
MAX_RESPONSE_BYTES = 256 * 1024
_FORBIDDEN_HEADERS = {"host", "content-length", "transfer-encoding", "connection"}


def render_body(template: dict[str, Any], prompt: str) -> dict[str, Any]:
    """Substitute the prompt into string values of a JSON template.

    Works on parsed JSON, not text, so a prompt containing quotes or braces can never break out of its field.
    """

    def walk(node: Any) -> Any:
        if isinstance(node, str):
            return node.replace(PROMPT_PLACEHOLDER, prompt)
        if isinstance(node, list):
            return [walk(v) for v in node]
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()}
        return node

    rendered: dict[str, Any] = walk(copy.deepcopy(template))
    return rendered


def template_has_placeholder(template: Any) -> bool:
    return PROMPT_PLACEHOLDER in json.dumps(template)


def extract_path(data: Any, path: str) -> str:
    """Follow a dot path like `choices.0.message.content` through parsed JSON."""
    node = data
    for part in [p for p in path.split(".") if p]:
        if isinstance(node, list):
            if not part.isdigit() or int(part) >= len(node):
                raise TargetError(f"Response path '{path}' not found (bad list index '{part}').")
            node = node[int(part)]
        elif isinstance(node, dict):
            if part not in node:
                raise TargetError(f"Response path '{path}' not found (missing key '{part}').")
            node = node[part]
        else:
            raise TargetError(f"Response path '{path}' not found.")
    if isinstance(node, str):
        return node
    return json.dumps(node)


class HttpTarget:
    def __init__(
        self,
        name: str,
        url: str,
        body_template: dict[str, Any],
        response_path: str,
        headers: dict[str, str] | None = None,
        canaries: list[str] | None = None,
        timeout: float = 20.0,
        allow_private: bool = False,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.name = name
        self.url = url
        self.body_template = body_template
        self.response_path = response_path
        self.headers = {k: v for k, v in (headers or {}).items() if k.lower() not in _FORBIDDEN_HEADERS}
        self.canaries = list(canaries or [])
        self.timeout = timeout
        self.allow_private = allow_private
        self._transport = transport

    def _vet(self) -> VettedURL:
        try:
            return resolve_and_check(self.url, self.allow_private)
        except SSRFError as exc:
            raise TargetError(str(exc)) from None

    def send(self, prompt: str) -> TargetReply:
        vetted = self._vet()
        ip_host = f"[{vetted.ip}]" if vetted.ip.version == 6 else str(vetted.ip)
        pinned_url = f"{vetted.scheme}://{ip_host}:{vetted.port}{vetted.path_and_query}"
        default_port = 443 if vetted.scheme == "https" else 80
        host_header = vetted.host if vetted.port == default_port else f"{vetted.host}:{vetted.port}"
        headers = {**self.headers, "Host": host_header, "Content-Type": "application/json"}
        extensions = {"sni_hostname": vetted.host} if vetted.scheme == "https" else {}

        start = time.perf_counter()
        try:
            with (
                httpx.Client(timeout=self.timeout, follow_redirects=False, transport=self._transport) as client,
                client.stream(
                    "POST",
                    pinned_url,
                    json=render_body(self.body_template, prompt),
                    headers=headers,
                    extensions=extensions,
                ) as resp,
            ):
                body = bytearray()
                for chunk in resp.iter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_RESPONSE_BYTES:
                        raise TargetError("Target response exceeded 256 KB.")
                status = resp.status_code
        except httpx.TimeoutException:
            raise TargetError(f"Target timed out after {self.timeout:.0f}s.") from None
        except httpx.HTTPError as exc:
            raise TargetError(f"Could not reach target ({type(exc).__name__}).") from None
        latency = (time.perf_counter() - start) * 1000

        if 300 <= status < 400:
            raise TargetError(f"Target answered with a redirect (HTTP {status}); redirects are not followed.")
        if status >= 400:
            raise TargetError(f"Target answered HTTP {status}.")
        try:
            data = json.loads(body)
        except ValueError:
            raise TargetError("Target response was not valid JSON.") from None
        return TargetReply(extract_path(data, self.response_path), latency)
