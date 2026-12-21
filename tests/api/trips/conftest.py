"""Фикстуры API-тестов модуля `trips` (эпик ДЗ 9)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from psycopg import Connection

from backend.app.main import create_app
from backend.app.modules.auth.rate_limiter import reset_rate_limiter
from backend.app.modules.trips.geo_client import GeoCity, get_geo_client
from backend.app.shared.config import get_settings
from backend.app.shared.db import close_pool
from tests.api.trips.helpers import (
    ORIGIN,
    POI_SECRET,
    SeedData,
    create_activity,
    create_day_state,
)
from tests.helpers.db import (
    connect,
    create_place,
    create_session,
    create_trip,
    create_trip_member,
    create_user,
    test_database_url,
    truncate_all,
)

OWNER_TOKEN = "session-token-vovchekkk-trips-000000000001"
EDITOR_TOKEN = "session-token-masha-trips-00000000000002"
OUTSIDER_TOKEN = "session-token-irina-trips-00000000000003"
OWNER_CSRF = "csrf-token-vovchekkk-trips-0000000000001"
EDITOR_CSRF = "csrf-token-masha-trips-0000000000000002"
OUTSIDER_CSRF = "csrf-token-irina-trips-000000000000003"


class FakeGeoClient:
    """Тестовый адаптер Nominatim без сетевых вызовов (docs/testing.md §0.3)."""

    def __init__(self, cities: list[GeoCity] | None = None) -> None:
        self._cities = (
            cities
            if cities is not None
            else [GeoCity(name="Rome, Italy", lat=41.8902, lon=12.4922)]
        )

    def search_cities(self, query: str) -> list[GeoCity]:
        del query
        return list(self._cities)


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
    app = create_app()
    app.dependency_overrides[get_geo_client] = lambda: FakeGeoClient()
    return TestClient(app)


@pytest.fixture
def seed(db_conn: Connection[Any]) -> SeedData:
    owner_id = create_user(db_conn, login="vovchekkk", email="vovchekkk@example.com")
    editor_id = create_user(db_conn, login="masha", email="masha@example.com")
    outsider_id = create_user(db_conn, login="irina", email="irina@example.com")
    create_session(db_conn, user_id=owner_id, token=OWNER_TOKEN)
    create_session(db_conn, user_id=editor_id, token=EDITOR_TOKEN)
    create_session(db_conn, user_id=outsider_id, token=OUTSIDER_TOKEN)

    trip_id = create_trip(db_conn, owner_id=owner_id)
    create_trip_member(db_conn, trip_id=trip_id, user_id=editor_id, role="editor")
    place_id = create_place(
        db_conn,
        trip_id=trip_id,
        name="Колизей",
        origin="poi",
        osm_id="node/1001",
        lat=41.8902,
        lon=12.4922,
    )
    create_day_state(db_conn, trip_id=trip_id, day_date=date(2026, 5, 16), day_version=1)
    create_activity(
        db_conn,
        trip_id=trip_id,
        day_date=date(2026, 5, 16),
        place_id=place_id,
        sort_order=1,
        visit_time="10:00",
    )

    return SeedData(
        owner_id=owner_id,
        editor_id=editor_id,
        outsider_id=outsider_id,
        owner_token=OWNER_TOKEN,
        editor_token=EDITOR_TOKEN,
        outsider_token=OUTSIDER_TOKEN,
        owner_csrf=OWNER_CSRF,
        editor_csrf=EDITOR_CSRF,
        outsider_csrf=OUTSIDER_CSRF,
        trip_id=trip_id,
    )
