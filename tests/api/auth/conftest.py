from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from psycopg import Connection

from backend.app.main import create_app
from backend.app.modules.auth.rate_limiter import reset_rate_limiter
from backend.app.shared.config import get_settings
from backend.app.shared.db import close_pool
from tests.api.auth.helpers import ORIGIN
from tests.helpers.db import connect, test_database_url, truncate_all

POI_SECRET = "test-poi-secret-value-0123456789"


@pytest.fixture(autouse=True)
def app_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("DATABASE_URL", test_database_url())
    monkeypatch.setenv("POI_HMAC_SECRET", POI_SECRET)
    monkeypatch.setenv("TRUSTED_ORIGIN", ORIGIN)
    get_settings.cache_clear()
    close_pool()
    reset_rate_limiter()
    try:
        yield
    finally:
        close_pool()
        get_settings.cache_clear()
        reset_rate_limiter()


@pytest.fixture(autouse=True)
def db_conn() -> Iterator[Connection[Any]]:
    conn = connect()
    truncate_all(conn)
    try:
        yield conn
    finally:
        truncate_all(conn)
        conn.close()


@pytest.fixture
def client(app_env: None) -> TestClient:
    return TestClient(create_app())
