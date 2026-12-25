from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from breakpoint_api.config import Settings
from breakpoint_api.main import create_app


def make_settings(**overrides: object) -> Settings:
    # TEST_DATABASE_URL lets CI run the same tests against PostgreSQL.
    base: dict[str, object] = {
        "database_url": os.environ.get("TEST_DATABASE_URL", "sqlite://"),
        "llm_provider": "demo",
        "run_rate_limit_per_minute": 100,
        "chat_rate_limit_per_minute": 100,
        "log_level": "WARNING",
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)  # type: ignore[call-arg]


@pytest.fixture
def client() -> Iterator[TestClient]:
    app = create_app(make_settings(), inline_jobs=True)
    with TestClient(app) as c:
        yield c
    # Clean tables so the Postgres-backed CI run starts each test empty.
    from breakpoint_api.db import Base

    Base.metadata.drop_all(app.state.bp.db.engine)
