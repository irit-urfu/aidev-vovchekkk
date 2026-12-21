"""Дополнительные проверки БД и признака `isOutsideCity` для модуля `map_places` (п. 9.10–9.11 ревью)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient
from psycopg import Connection

from backend.app.modules.map_places.overpass_client import OverpassPoi, get_overpass_client
from tests.api.map_places.conftest import FakeOverpassClient
from tests.api.map_places.helpers import SeedData, auth_cookies, csrf_headers


def test_create_custom_place_persists_row_in_db(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    resp = client.post(
        f"/api/v1/trips/{seed.trip_id}/places",
        json={"name": "Вилла Боргезе", "lat": 41.9142, "lon": 12.4922},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    place_id = UUID(body["id"])

    row = db_conn.execute(
        "SELECT id, trip_id, origin, name, lat, lon, is_outside_city FROM places WHERE id = %s",
        (place_id,),
    ).fetchone()
    assert row is not None
    assert row[0] == place_id
    assert row[1] == seed.trip_id
    assert row[2] == "custom"
    assert row[3] == "Вилла Боргезе"
    assert float(row[4]) == 41.9142
    assert float(row[5]) == 12.4922
    assert bool(row[6]) is False


def test_search_pois_computes_is_outside_city_flag(
    client: TestClient, seed: SeedData
) -> None:
    custom_client = FakeOverpassClient(
        pois=[
            OverpassPoi(
                osm_id="node/6001",
                name="Фонтан Треви",
                lat=41.9009,
                lon=12.4833,
                address=None,
            ),
            OverpassPoi(
                osm_id="node/6002",
                name="Вилла Адриана (Тиволи)",
                lat=41.9428,
                lon=12.7745,
                address=None,
            ),
            OverpassPoi(
                osm_id="node/6003",
                name="Замок Браччано",
                lat=42.1037,
                lon=12.1769,
                address=None,
            ),
        ]
    )
    app = client.app
    app.dependency_overrides[get_overpass_client] = lambda: custom_client  # type: ignore[attr-defined]
    resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/pois?bbox=12.15,41.88,12.80,42.12",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
    )
    assert resp.status_code == 200, resp.text
    by_id = {item["osmId"]: item for item in resp.json()["items"]}
    assert by_id["node/6001"]["isOutsideCity"] is False
    assert by_id["node/6003"]["isOutsideCity"] is True
