"""Фикстуры API-тестов модуля `collaboration` (срез T-004)."""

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
from tests.api.collaboration.helpers import ORIGIN, POI_SECRET, SeedData
from tests.helpers.db import (
    connect,
    create_session,
    create_trip,
    create_trip_member,
    create_user,
    test_database_url,
    truncate_all,
)

OWNER_TOKEN = "session-token-vovchekkk-collab-000000000001"
EDITOR_TOKEN = "session-token-masha-collab-00000000000002"
OUTSIDER_TOKEN = "session-token-irina-collab-0000000000003"
INVITEE_TOKEN = "session-token-petya-collab-0000000000004"
OWNER_CSRF = "csrf-token-vovchekkk-collab-000000000001"
EDITOR_CSRF = "csrf-token-masha-collab-000000000000002"
OUTSIDER_CSRF = "csrf-token-irina-collab-000000000000003"
INVITEE_CSRF = "csrf-token-petya-collab-000000000000004"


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


@pytest.fixture
def seed(db_conn: Connection[Any]) -> SeedData:
    owner_id = create_user(db_conn, login="vovchekkk", email="vovchekkk@example.com")
    editor_id = create_user(db_conn, login="masha", email="masha@example.com")
    outsider_id = create_user(db_conn, login="irina", email="irina@example.com")
    invitee_id = create_user(db_conn, login="petya", email="petya@example.com")
    create_session(db_conn, user_id=owner_id, token=OWNER_TOKEN)
    create_session(db_conn, user_id=editor_id, token=EDITOR_TOKEN)
    create_session(db_conn, user_id=outsider_id, token=OUTSIDER_TOKEN)
    create_session(db_conn, user_id=invitee_id, token=INVITEE_TOKEN)

    trip_id = create_trip(db_conn, owner_id=owner_id)
    create_trip_member(db_conn, trip_id=trip_id, user_id=editor_id, role="editor")

    return SeedData(
        owner_id=owner_id,
        editor_id=editor_id,
        outsider_id=outsider_id,
        invitee_id=invitee_id,
        owner_token=OWNER_TOKEN,
        editor_token=EDITOR_TOKEN,
        outsider_token=OUTSIDER_TOKEN,
        invitee_token=INVITEE_TOKEN,
        owner_csrf=OWNER_CSRF,
        editor_csrf=EDITOR_CSRF,
        outsider_csrf=OUTSIDER_CSRF,
        invitee_csrf=INVITEE_CSRF,
        trip_id=trip_id,
    )
