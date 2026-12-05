"""Приёмочные API-тесты модуля `trips` (TRIP-A-01..07, docs/testing.md §7, §9)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from fastapi.testclient import TestClient
from psycopg import Connection

from tests.api.trips.helpers import (
    SeedData,
    auth_cookies,
    create_idempotency_key,
    create_trip_invite,
    create_user_with_session,
    csrf_headers,
    trip_child_counts,
)
from tests.helpers.db import create_trip

VALID_BODY = {
    "title": "Выходные в Риме",
    "cityName": "Rome, Italy",
    "cityLat": 41.8902,
    "cityLon": 12.4922,
    "startDate": "2026-05-15",
    "endDate": "2026-05-18",
}
FOUR_DAYS = ["2026-05-15", "2026-05-16", "2026-05-17", "2026-05-18"]


def test_trip_a_01_create_trip(client: TestClient, seed: SeedData, db_conn: Connection[Any]) -> None:
    response = client.post(
        "/api/v1/trips",
        json=VALID_BODY,
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert response.status_code == 201
    body = response.json()
    assert body["version"] == 1
    assert body["role"] == "owner"
    assert body["days"] == FOUR_DAYS
    assert body["title"] == "Выходные в Риме"

    trip_row = db_conn.execute(
        "SELECT version FROM trips WHERE id = %s", (body["id"],)
    ).fetchone()
    assert trip_row is not None
    assert int(trip_row[0]) == 1
    member_row = db_conn.execute(
        "SELECT role FROM trip_members WHERE trip_id = %s AND user_id = %s",
        (body["id"], seed.owner_id),
    ).fetchone()
    assert member_row is not None
    assert member_row[0] == "owner"


def test_trip_a_02_owner_limit(client: TestClient, seed: SeedData, db_conn: Connection[Any]) -> None:
    token = "session-token-limit-owner-trips-00000001"
    csrf = "csrf-token-limit-owner-trips-00000000001"
    user_id = create_user_with_session(
        db_conn, login="limit_owner", email="limit_owner@example.com", token=token
    )
    for index in range(50):
        create_trip(
            db_conn,
            owner_id=user_id,
            title=f"Поездка {index}",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 2),
        )
    response = client.post(
        "/api/v1/trips",
        json=VALID_BODY,
        cookies=auth_cookies(token, csrf),
        headers=csrf_headers(csrf),
    )
    assert response.status_code == 409
    assert response.json()["error"] == "TRIP_LIMIT_EXCEEDED"


def test_trip_a_03_pagination_start_date_desc(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    token = "session-token-page-owner-trips-0000001"
    csrf = "csrf-token-page-owner-trips-00000000001"
    user_id = create_user_with_session(
        db_conn, login="page_owner", email="page_owner@example.com", token=token
    )
    base = date(2026, 1, 1)
    for index in range(25):
        start = base + timedelta(days=index)
        create_trip(
            db_conn,
            owner_id=user_id,
            title=f"Поездка {index}",
            start_date=start,
            end_date=start + timedelta(days=1),
        )
    create_trip(
        db_conn,
        owner_id=seed.outsider_id,
        title="Чужая поездка",
        start_date=date(2027, 1, 1),
        end_date=date(2027, 1, 2),
    )

    first = client.get("/api/v1/trips?page=1", cookies=auth_cookies(token, csrf))
    assert first.status_code == 200
    page1 = first.json()
    assert page1["page"] == 1
    assert page1["total"] == 25
    assert len(page1["items"]) == 20
    starts = [item["startDate"] for item in page1["items"]]
    assert starts == sorted(starts, reverse=True)
    assert starts[0] == (base + timedelta(days=24)).isoformat()

    second = client.get("/api/v1/trips?page=2", cookies=auth_cookies(token, csrf))
    assert second.status_code == 200
    page2 = second.json()
    assert page2["page"] == 2
    assert len(page2["items"]) == 5


def test_trip_a_04_card_access(client: TestClient, seed: SeedData) -> None:
    url = f"/api/v1/trips/{seed.trip_id}"
    owner = client.get(url, cookies=auth_cookies(seed.owner_token, seed.owner_csrf))
    assert owner.status_code == 200
    card = owner.json()
    assert card["id"] == str(seed.trip_id)
    assert card["title"] == "Выходные в Риме"
    assert card["cityName"] == "Rome, Italy"
    assert card["cityLat"] == 41.8902
    assert card["cityLon"] == 12.4922
    assert card["startDate"] == "2026-05-15"
    assert card["endDate"] == "2026-05-18"
    assert card["version"] == 1
    assert card["role"] == "owner"
    assert card["days"] == FOUR_DAYS

    editor = client.get(url, cookies=auth_cookies(seed.editor_token, seed.editor_csrf))
    assert editor.status_code == 200
    assert editor.json()["role"] == "editor"

    outsider = client.get(url, cookies=auth_cookies(seed.outsider_token, seed.outsider_csrf))
    assert outsider.status_code == 403

    missing = client.get(
        f"/api/v1/trips/{uuid.uuid4()}",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
    )
    assert missing.status_code == 404


def test_trip_a_05_rename_occ(client: TestClient, seed: SeedData) -> None:
    url = f"/api/v1/trips/{seed.trip_id}"
    updated = client.patch(
        url,
        json={"title": "Новое название", "expectedVersion": 1},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Новое название"
    assert updated.json()["version"] == 2

    stale = client.patch(
        url,
        json={"title": "Ещё название", "expectedVersion": 1},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert stale.status_code == 409
    assert stale.json()["error"] == "TRIP_VERSION_CONFLICT"

    forbidden = client.patch(
        url,
        json={"title": "Правка редактора", "expectedVersion": 2},
        cookies=auth_cookies(seed.editor_token, seed.editor_csrf),
        headers=csrf_headers(seed.editor_csrf),
    )
    assert forbidden.status_code == 403


def test_trip_a_06_delete_cascade(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    url = f"/api/v1/trips/{seed.trip_id}"
    create_trip_invite(
        db_conn, trip_id=seed.trip_id, inviter_id=seed.owner_id, invitee_id=seed.outsider_id
    )
    create_idempotency_key(db_conn, trip_id=seed.trip_id, user_id=seed.owner_id)
    before = trip_child_counts(db_conn, seed.trip_id)
    assert before["members"] >= 2
    assert before["places"] >= 1
    assert before["days"] >= 1
    assert before["activities"] >= 1
    assert before["invites"] >= 1
    assert before["idempotency"] >= 1

    forbidden = client.delete(
        url,
        cookies=auth_cookies(seed.editor_token, seed.editor_csrf),
        headers=csrf_headers(seed.editor_csrf),
    )
    assert forbidden.status_code == 403
    assert trip_child_counts(db_conn, seed.trip_id)["trips"] == 1

    deleted = client.delete(
        url,
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert deleted.status_code == 204
    assert trip_child_counts(db_conn, seed.trip_id) == {
        "trips": 0,
        "members": 0,
        "places": 0,
        "days": 0,
        "activities": 0,
        "invites": 0,
        "idempotency": 0,
    }


def test_trip_a_07_geo_cities_rate_limit(client: TestClient, seed: SeedData) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    first = client.get("/api/v1/geo/cities?q=Rome", cookies=cookies)
    assert first.status_code == 200
    items = first.json()["items"]
    assert len(items) >= 1
    assert items[0]["name"] == "Rome, Italy"
    assert items[0]["lat"] == 41.8902
    assert items[0]["lon"] == 12.4922

    for _ in range(9):
        assert client.get("/api/v1/geo/cities?q=Rome", cookies=cookies).status_code == 200

    limited = client.get("/api/v1/geo/cities?q=Rome", cookies=cookies)
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
