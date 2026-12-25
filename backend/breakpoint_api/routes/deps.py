"""Shared request dependencies."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from breakpoint_api.db import Database
from breakpoint_api.jobs import JobRunner
from breakpoint_api.ratelimit import RateLimiter
from breakpoint_api.services import Services


@dataclass
class AppState:
    db: Database
    services: Services
    jobs: JobRunner
    run_limiter: RateLimiter
    chat_limiter: RateLimiter


def state(request: Request) -> AppState:
    app_state: AppState = request.app.state.bp
    return app_state


def session(request: Request) -> Iterator[Session]:
    with state(request).db.session() as s:
        yield s


def client_key(request: Request) -> str:
    # Render (and most PaaS) put the real client IP first in X-Forwarded-For. Without a trusted proxy in
    # front, that header is attacker-controlled, so it is only read when explicitly enabled.
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded and state(request).services.settings.trust_proxy_headers:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce(limiter: RateLimiter, request: Request) -> None:
    key = client_key(request)
    if not limiter.allow(key):
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a minute and try again.",
            headers={"Retry-After": str(limiter.retry_after(key))},
        )
