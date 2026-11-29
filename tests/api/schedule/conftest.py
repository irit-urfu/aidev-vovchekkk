from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from psycopg import Connection

from backend.app.main import create_app
from backend.app.shared.config import get_settings
from backend.app.shared.db import close_pool
from tests.api.schedule.helpers import (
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

OWNER_TOKEN = "session-token-vovchekkk-0000000000000001"
EDITOR_TOKEN = "session-token-masha-00000000000000000002"
OUTSIDER_TOKEN = "session-token-irina-00000000000000000003"
OWNER_CSRF = "csrf-token-vovchekkk-000000000000000001"
EDITOR_CSRF = "csrf-token-masha-000000000000000000002"
OUTSIDER_CSRF = "csrf-token-irina-000000000000000000003"


@pytest.fixture(autouse=True)
def app_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("DATABASE_URL", test_database_url())
    monkeypatch.setenv("POI_HMAC_SECRET", POI_SECRET)
    monkeypatch.setenv("TRUSTED_ORIGIN", ORIGIN)
    get_settings.cache_clear()
    close_pool()
    try:
        yield
    finally:
        close_pool()
        get_settings.cache_clear()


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
    create_session(db_conn, user_id=owner_id, token=OWNER_TOKEN)
    create_session(db_conn, user_id=editor_id, token=EDITOR_TOKEN)
    create_session(db_conn, user_id=outsider_id, token=OUTSIDER_TOKEN)

    trip_id = create_trip(db_conn, owner_id=owner_id)
    create_trip_member(db_conn, trip_id=trip_id, user_id=editor_id, role="editor")

    places = {
        "colosseum": create_place(
            db_conn,
            trip_id=trip_id,
            name="Колизей",
            origin="poi",
            osm_id="node/1001",
            lat=41.8902,
            lon=12.4922,
            address="Рим, Piazza del Colosseo, 1",
            is_outside_city=False,
        ),
        "forum": create_place(
            db_conn,
            trip_id=trip_id,
            name="Римский форум",
            origin="poi",
            osm_id="node/1002",
            lat=41.8925,
            lon=12.4853,
            address="Рим, Via della Salara Vecchia, 5/6",
            is_outside_city=False,
        ),
        "pantheon": create_place(
            db_conn,
            trip_id=trip_id,
            name="Пантеон",
            origin="poi",
            osm_id="node/1003",
            lat=41.8925,
            lon=12.4853,
            address="Рим, Piazza della Rotonda",
            is_outside_city=False,
        ),
        "artemis": create_place(
            db_conn,
            trip_id=trip_id,
            name="Отель Artemis",
            origin="custom",
            lat=41.9028,
            lon=12.4964,
            address="Рим, Via Nazionale, 22",
            is_outside_city=True,
        ),
    }

    create_day_state(
        db_conn, trip_id=trip_id, day_date=date(2026, 5, 16), day_version=12
    )
    activities = {
        "colosseum": create_activity(
            db_conn,
            trip_id=trip_id,
            day_date=date(2026, 5, 16),
            place_id=places["colosseum"],
            sort_order=1,
            visit_time="10:00",
        ),
        "forum": create_activity(
            db_conn,
            trip_id=trip_id,
            day_date=date(2026, 5, 16),
            place_id=places["forum"],
            sort_order=2,
            visit_time="18:00",
        ),
        "pantheon": create_activity(
            db_conn,
            trip_id=trip_id,
            day_date=date(2026, 5, 16),
            place_id=places["pantheon"],
            sort_order=3,
            visit_time="09:00",
        ),
        "artemis": create_activity(
            db_conn,
            trip_id=trip_id,
            day_date=date(2026, 5, 16),
            place_id=places["artemis"],
            sort_order=4,
            visit_time=None,
        ),
    }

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
        places=places,
        activities=activities,
    )
