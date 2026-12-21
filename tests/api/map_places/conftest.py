"""Фикстуры API-тестов модуля `map_places` (срез T-005)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from psycopg import Connection

from backend.app.main import create_app
from backend.app.modules.auth.rate_limiter import reset_rate_limiter
from backend.app.modules.map_places.overpass_client import OverpassPoi, get_overpass_client
from backend.app.shared.config import get_settings
from backend.app.shared.db import close_pool
from backend.app.shared.errors import AppError
from tests.api.map_places.helpers import (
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

OWNER_TOKEN = "session-token-vovchekkk-map-0000000000001"
EDITOR_TOKEN = "session-token-masha-map-000000000000002"
OUTSIDER_TOKEN = "session-token-irina-map-00000000000003"
OWNER_CSRF = "csrf-token-vovchekkk-map-000000000000001"
EDITOR_CSRF = "csrf-token-masha-map-0000000000000002"
OUTSIDER_CSRF = "csrf-token-irina-map-000000000000003"


class FakeOverpassClient:
    """Тестовый адаптер Overpass без сетевых вызовов (docs/testing.md §0.3)."""

    def __init__(self, pois: list[OverpassPoi] | None = None) -> None:
        self._pois = (
            pois
            if pois is not None
            else [
                OverpassPoi(
                    osm_id="node/5001",
                    name="Колизей",
                    lat=41.8902,
                    lon=12.4922,
                    address="Рим, Piazza del Colosseo, 1",
                ),
                OverpassPoi(
                    osm_id="node/5002",
                    name="Пантеон",
                    lat=41.8986,
                    lon=12.4768,
                    address="Рим, Piazza della Rotonda",
                ),
            ]
        )
        self.fail = False

    def search_pois(self, bbox: object) -> list[OverpassPoi]:
        del bbox
        if self.fail:
            raise AppError(502, "OVERPASS_UNAVAILABLE", "Каталог мест временно недоступен")
        return list(self._pois)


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
def fake_overpass() -> FakeOverpassClient:
    return FakeOverpassClient()


@pytest.fixture
def client(app_env: None, fake_overpass: FakeOverpassClient) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_overpass_client] = lambda: fake_overpass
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

    used_place_id = create_place(
        db_conn,
        trip_id=trip_id,
        name="Колизей",
        origin="poi",
        osm_id="node/1001",
        lat=41.8902,
        lon=12.4922,
    )
    unused_place_id = create_place(
        db_conn,
        trip_id=trip_id,
        name="Отель Artemis",
        origin="custom",
        lat=41.9028,
        lon=12.4964,
    )
    create_day_state(db_conn, trip_id=trip_id, day_date=date(2026, 5, 16))
    create_activity(
        db_conn,
        trip_id=trip_id,
        day_date=date(2026, 5, 16),
        place_id=used_place_id,
        sort_order=1,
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
        used_place_id=used_place_id,
        unused_place_id=unused_place_id,
    )
