"""Дополнительные проверки по замечаниям независимого ревью (ДЗ 9, эпик trips)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any

from fastapi.testclient import TestClient
from psycopg import Connection

from tests.api.trips.helpers import (
    SeedData,
    auth_cookies,
    create_user_with_session,
    csrf_headers,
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


def _owned_count(conn: Connection[Any], user_id: Any) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM trips WHERE owner_id = %s", (user_id,)
    ).fetchone()
    return 0 if row is None else int(row[0])


def test_trip_a_08_owner_limit_is_race_safe(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    token = "session-token-race-owner-trips-0000001"
    csrf = "csrf-token-race-owner-trips-00000000001"
    user_id = create_user_with_session(
        db_conn, login="race_owner", email="race_owner@example.com", token=token
    )
    for index in range(49):
        create_trip(
            db_conn,
            owner_id=user_id,
            title=f"Поездка {index}",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 2),
        )
    cookies = auth_cookies(token, csrf)
    headers = csrf_headers(csrf)

    def _create() -> Any:
        thread_client = TestClient(client.app)
        return thread_client.post(
            "/api/v1/trips", json=VALID_BODY, cookies=cookies, headers=headers
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(_create), executor.submit(_create)]
        responses = [future.result() for future in futures]

    statuses = sorted(response.status_code for response in responses)
    assert statuses == [201, 409]
    conflict = next(response for response in responses if response.status_code == 409)
    assert conflict.json()["error"] == "TRIP_LIMIT_EXCEEDED"
    assert _owned_count(db_conn, user_id) == 50


def test_trip_page_below_one_returns_400(client: TestClient, seed: SeedData) -> None:
    response = client.get(
        "/api/v1/trips?page=0",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
    )
    assert response.status_code == 400
    assert response.json()["error"] == "VALIDATION_FAILED"


def test_trip_empty_list_returns_empty_page(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    token = "session-token-empty-owner-trips-000001"
    csrf = "csrf-token-empty-owner-trips-0000000001"
    create_user_with_session(
        db_conn, login="empty_owner", email="empty_owner@example.com", token=token
    )
    response = client.get("/api/v1/trips?page=1", cookies=auth_cookies(token, csrf))
    assert response.status_code == 200
    body = response.json()
    assert body["items"] == []
    assert body["total"] == 0


def test_geo_empty_query_returns_400(client: TestClient, seed: SeedData) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    for query in ("", "%20%20"):
        response = client.get(f"/api/v1/geo/cities?q={query}", cookies=cookies)
        assert response.status_code == 400
        assert response.json()["error"] == "VALIDATION_FAILED"


def test_create_trip_invalid_dates_returns_400(
    client: TestClient, seed: SeedData
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    headers = csrf_headers(seed.owner_csrf)
    invalid_cases = [
        {"startDate": "2026-05-18", "endDate": "2026-05-15"},
        {"startDate": "2026-06-01", "endDate": "2026-07-31"},
        {"startDate": "2026-02-30", "endDate": "2026-03-01"},
    ]
    for case in invalid_cases:
        body = {**VALID_BODY, **case}
        response = client.post(
            "/api/v1/trips", json=body, cookies=cookies, headers=headers
        )
        assert response.status_code == 400
        assert response.json()["error"] == "VALIDATION_FAILED"


def test_create_trip_unknown_field_rejected(
    client: TestClient, seed: SeedData
) -> None:
    body = {**VALID_BODY, "extraField": 1}
    response = client.post(
        "/api/v1/trips",
        json=body,
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert response.status_code == 400
    assert response.json()["error"] == "VALIDATION_FAILED"
