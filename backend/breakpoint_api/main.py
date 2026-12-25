"""FastAPI application factory."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from breakpoint_api.config import Settings, get_settings
from breakpoint_api.db import Database
from breakpoint_api.jobs import JobRunner, recover_interrupted_runs
from breakpoint_api.logging_setup import configure_logging, request_id_var
from breakpoint_api.ratelimit import RateLimiter
from breakpoint_api.routes.api import router
from breakpoint_api.routes.deps import AppState
from breakpoint_api.services import Services

log = logging.getLogger("breakpoint_api.http")


def create_app(settings: Settings | None = None, inline_jobs: bool = False) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        bp: AppState = app.state.bp
        bp.db.create_all()
        recovered = recover_interrupted_runs(bp.db)
        log.info(
            "startup",
            extra={"demo_mode": bp.services.demo_mode, "provider": bp.services.provider_name, "recovered": recovered},
        )
        yield
        bp.jobs.shutdown()

    app = FastAPI(
        title="BreakPoint API",
        version="0.1.0",
        description="Security and reliability testing for LLM chatbots.",
        lifespan=lifespan,
    )
    app.state.bp = AppState(
        db=Database(settings.database_url),
        services=Services.from_settings(settings),
        jobs=JobRunner(settings.max_concurrent_runs, inline=inline_jobs),
        run_limiter=RateLimiter(settings.run_rate_limit_per_minute),
        chat_limiter=RateLimiter(settings.chat_rate_limit_per_minute),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
        expose_headers=["Content-Disposition", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        rid = request.headers.get("x-request-id", "")
        rid = rid if rid.isalnum() and len(rid) <= 64 else uuid.uuid4().hex[:16]
        token = request_id_var.set(rid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        response.headers["X-Content-Type-Options"] = "nosniff"
        # Logged without query string: never log user-supplied values.
        log.info(
            "request",
            extra={
                "request_id": rid,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - start) * 1000, 1),
            },
        )
        return response

    app.include_router(router)
    return app


def app_factory() -> FastAPI:  # uvicorn --factory entry point
    return create_app()
