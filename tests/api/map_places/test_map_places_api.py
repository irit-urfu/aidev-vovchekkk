"""Приёмочные API-тесты модуля `map_places` (ФТ-35, ФТ-37, ФТ-38, ФТ-40, срез T-005)."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from psycopg import Connection

from backend.app.shared.poi_token import verify_poi_token
from tests.api.map_places.conftest import FakeOverpassClient
from tests.api.map_places.helpers import SeedData, auth_cookies, csrf_headers

BBOX = "12.48,41.89,12.50,41.91"


def _owner_get(client: TestClient, seed: SeedData, path: str) -> Any:
    return client.get(path, cookies=auth_cookies(seed.owner_token, seed.owner_csrf))


def test_search_pois_success(client: TestClient, seed: SeedData) -> None:
    resp = _owner_get(client, seed, f"/api/v1/trips/{seed.trip_id}/pois?bbox={BBOX}")
    assert resp.status_code == 200, resp.text
    items = resp.json()["items"]
    assert len(items) == 2
    for item in items:
        data = verify_poi_token(item["poiToken"])
        assert data.osm_id == item["osmId"]
        assert data.name == item["name"]
        assert data.lat == item["lat"]
        assert data.lon == item["lon"]


def test_search_pois_invalid_bbox(client: TestClient, seed: SeedData) -> None:
    resp = _owner_get(client, seed, f"/api/v1/trips/{seed.trip_id}/pois?bbox=1,2,3")
    assert resp.status_code == 400
    assert resp.json()["error"] == "VALIDATION_FAILED"


def test_search_pois_outsider_forbidden(client: TestClient, seed: SeedData) -> None:
    resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/pois?bbox={BBOX}",
        cookies=auth_cookies(seed.outsider_token, seed.outsider_csrf),
    )
    assert resp.status_code == 403


def test_search_pois_rate_limit(client: TestClient, seed: SeedData) -> None:
    path = f"/api/v1/trips/{seed.trip_id}/pois?bbox={BBOX}"
    assert _owner_get(client, seed, path).status_code == 200
    assert _owner_get(client, seed, path).status_code == 200
    third = _owner_get(client, seed, path)
    assert third.status_code == 429
    assert third.headers.get("Retry-After") is not None


def test_search_pois_overpass_unavailable(
    client: TestClient, seed: SeedData, fake_overpass: FakeOverpassClient
) -> None:
    fake_overpass.fail = True
    resp = _owner_get(client, seed, f"/api/v1/trips/{seed.trip_id}/pois?bbox={BBOX}")
    assert resp.status_code == 502
    assert resp.json()["error"] == "OVERPASS_UNAVAILABLE"


def test_list_places_is_used(client: TestClient, seed: SeedData) -> None:
    resp = _owner_get(client, seed, f"/api/v1/trips/{seed.trip_id}/places")
    assert resp.status_code == 200, resp.text
    by_id = {item["id"]: item for item in resp.json()["items"]}
    assert by_id[str(seed.used_place_id)]["isUsed"] is True
    assert by_id[str(seed.unused_place_id)]["isUsed"] is False
    assert by_id[str(seed.unused_place_id)]["origin"] == "custom"


def test_create_custom_place(client: TestClient, seed: SeedData) -> None:
    resp = client.post(
        f"/api/v1/trips/{seed.trip_id}/places",
        json={"name": "Вокзал Термини", "lat": 41.9010, "lon": 12.5010},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["origin"] == "custom"
    assert body["name"] == "Вокзал Термини"
    assert body["isUsed"] is False
    UUID(body["id"])


def test_create_custom_place_invalid_coords(client: TestClient, seed: SeedData) -> None:
    resp = client.post(
        f"/api/v1/trips/{seed.trip_id}/places",
        json={"name": "Точка", "lat": 91.0, "lon": 12.0},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 400


def test_create_custom_place_name_too_long(client: TestClient, seed: SeedData) -> None:
    resp = client.post(
        f"/api/v1/trips/{seed.trip_id}/places",
        json={"name": "x" * 151, "lat": 41.9, "lon": 12.5},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 400


def test_create_custom_place_limit(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    for index in range(300):
        db_conn.execute(
            "INSERT INTO places (id, trip_id, origin, name, lat, lon) "
            "VALUES (%s, %s, 'custom', %s, %s, %s)",
            (uuid4(), seed.trip_id, f"Место {index}", 41.9, 12.5),
        )
    resp = client.post(
        f"/api/v1/trips/{seed.trip_id}/places",
        json={"name": "Ещё место", "lat": 41.9, "lon": 12.5},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 409
    assert resp.json()["error"] == "CUSTOM_PLACE_LIMIT_EXCEEDED"


def test_delete_place_in_use(client: TestClient, seed: SeedData) -> None:
    resp = client.delete(
        f"/api/v1/trips/{seed.trip_id}/places/{seed.used_place_id}",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 409
    assert resp.json()["error"] == "PLACE_IN_USE"


def test_delete_unused_place(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    resp = client.delete(
        f"/api/v1/trips/{seed.trip_id}/places/{seed.unused_place_id}",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 204, resp.text
    row = db_conn.execute(
        "SELECT COUNT(*) FROM places WHERE id = %s", (seed.unused_place_id,)
    ).fetchone()
    assert row is not None and int(row[0]) == 0


def test_delete_place_not_found(client: TestClient, seed: SeedData) -> None:
    resp = client.delete(
        f"/api/v1/trips/{seed.trip_id}/places/{uuid4()}",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 404


def test_editor_can_create_custom_place(client: TestClient, seed: SeedData) -> None:
    resp = client.post(
        f"/api/v1/trips/{seed.trip_id}/places",
        json={"name": "Кафе", "lat": 41.9, "lon": 12.5},
        cookies=auth_cookies(seed.editor_token, seed.editor_csrf),
        headers=csrf_headers(seed.editor_csrf),
    )
    assert resp.status_code == 201, resp.text


def test_security_guards(client: TestClient, seed: SeedData) -> None:
    assert client.get(f"/api/v1/trips/{seed.trip_id}/places").status_code == 401
    no_csrf = client.post(
        f"/api/v1/trips/{seed.trip_id}/places",
        json={"name": "Точка", "lat": 41.9, "lon": 12.5},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"] == "CSRF_FORBIDDEN"
    extra = client.post(
        f"/api/v1/trips/{seed.trip_id}/places",
        json={"name": "Точка", "lat": 41.9, "lon": 12.5, "extra": 1},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert extra.status_code == 400
    idor = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        cookies=auth_cookies(seed.outsider_token, seed.outsider_csrf),
    )
    assert idor.status_code == 403
