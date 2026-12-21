"""Интеграционный тест ФТ-36: `poiToken` из `GET /pois` принимается расписанием.

Закрывает пробел, отмеченный независимым ревью: связка «токен, выданный картой
(`map_places`), принимается добавлением активности (`schedule`)» единым тестом.
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from psycopg import Connection

from tests.api.map_places.conftest import SeedData
from tests.api.map_places.helpers import auth_cookies, csrf_headers

BBOX = "12.48,41.89,12.50,41.91"


def test_poi_token_from_search_is_accepted_by_schedule(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    search = client.get(
        f"/api/v1/trips/{seed.trip_id}/pois?bbox={BBOX}",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
    )
    assert search.status_code == 200
    items = search.json()["items"]
    assert items, "каталог POI пуст"
    token = items[0]["poiToken"]
    assert token

    response = client.post(
        f"/api/v1/trips/{seed.trip_id}/days/2026-05-16/activities",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers={**csrf_headers(seed.owner_csrf), "Idempotency-Key": "poi-int-1"},
        json={"poiToken": token, "expectedDayVersion": 1, "visitTime": "10:00"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["dayVersion"] == 2
    assert body["activity"]["origin"] == "poi"
    assert body["activity"]["placeName"] == items[0]["name"]

    place = db_conn.execute(
        "SELECT count(*) FROM places "
        "WHERE trip_id = %s AND osm_id = %s AND origin = 'poi'",
        (seed.trip_id, items[0]["osmId"]),
    ).fetchone()
    assert place is not None and place[0] == 1

    activities = db_conn.execute(
        "SELECT count(*) FROM activities WHERE trip_id = %s AND day_date = %s",
        (seed.trip_id, "2026-05-16"),
    ).fetchone()
    assert activities is not None and activities[0] == 2
