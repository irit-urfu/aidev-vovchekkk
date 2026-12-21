"""Приёмочные проверки поиска поездок по названию (TRIP-L11-A-01..05)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi.testclient import TestClient
from psycopg import Connection

from tests.api.trips.helpers import SeedData, auth_cookies
from tests.helpers.db import create_trip, create_trip_member

SEARCH_ERROR_MESSAGE = "Запрос поиска должен содержать не более 100 символов"


def test_trip_l11_a_01_search_case_access_and_roles(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    create_trip(
        db_conn,
        owner_id=seed.owner_id,
        title="римские каникулы",
        start_date=date(2026, 7, 1),
        end_date=date(2026, 7, 2),
    )
    editor_trip_id = create_trip(
        db_conn,
        owner_id=seed.outsider_id,
        title="Выходные у Рима",
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 2),
    )
    create_trip_member(db_conn, trip_id=editor_trip_id, user_id=seed.editor_id, role="editor")
    create_trip(db_conn, owner_id=seed.owner_id, title="Отпуск в горах")
    create_trip(db_conn, owner_id=seed.outsider_id, title="Чужой Рим")

    owner_response = client.get(
        "/api/v1/trips?q=%20%D0%A0%D0%98%D0%9C%20",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
    )
    assert owner_response.status_code == 200
    owner_body = owner_response.json()
    assert owner_body["total"] == 2
    assert {item["title"] for item in owner_body["items"]} == {
        "Выходные в Риме",
        "римские каникулы",
    }
    assert {item["role"] for item in owner_body["items"]} == {"owner"}

    editor_response = client.get(
        "/api/v1/trips?q=рим",
        cookies=auth_cookies(seed.editor_token, seed.editor_csrf),
    )
    assert editor_response.status_code == 200
    editor_body = editor_response.json()
    assert editor_body["total"] == 2
    assert {item["role"] for item in editor_body["items"]} == {"editor"}
    assert "Чужой Рим" not in {item["title"] for item in editor_body["items"]}


def test_trip_l11_a_02_search_pagination_and_sorting(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    base = date(2026, 1, 1)
    for index in range(21):
        start = base + timedelta(days=20 if index == 19 else index)
        create_trip(
            db_conn,
            owner_id=seed.owner_id,
            title=f"Совпадение {index:02d}",
            start_date=start,
            end_date=start,
        )

    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    first_response = client.get("/api/v1/trips?page=1&q=совпадение", cookies=cookies)
    second_response = client.get("/api/v1/trips?page=2&q=СОВПАДЕНИЕ", cookies=cookies)

    assert first_response.status_code == 200
    first = first_response.json()
    assert first["page"] == 1
    assert first["total"] == 21
    assert len(first["items"]) == 20
    starts = [item["startDate"] for item in first["items"]]
    assert starts == sorted(starts, reverse=True)
    assert starts[0] == (base + timedelta(days=20)).isoformat()
    ids = [item["id"] for item in first["items"] if item["startDate"] == starts[0]]
    assert len(ids) == 2
    assert ids == sorted(ids)

    assert second_response.status_code == 200
    second = second_response.json()
    assert second["page"] == 2
    assert second["total"] == 21
    assert len(second["items"]) == 1
    assert second["items"][0]["title"] == "Совпадение 00"


def test_trip_l11_a_02_like_metacharacters_are_literal(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    expected_titles = {"Скидка 100%", "Маршрут А_Б", "Каталог \\ Рим"}
    for title in expected_titles:
        create_trip(db_conn, owner_id=seed.owner_id, title=title)
    create_trip(db_conn, owner_id=seed.owner_id, title="Обычная поездка")
    create_trip(db_conn, owner_id=seed.owner_id, title="Маршрут АХБ")

    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    for query, expected in (("%", "Скидка 100%"), ("_", "Маршрут А_Б"), ("\\", "Каталог \\ Рим")):
        response = client.get("/api/v1/trips", params={"q": query}, cookies=cookies)
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 1
        assert [item["title"] for item in body["items"]] == [expected]


def test_trip_l11_a_03_query_length_boundaries(
    client: TestClient, seed: SeedData
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    assert client.get("/api/v1/trips?q=я", cookies=cookies).status_code == 200
    assert client.get(f"/api/v1/trips?q={'р' * 100}", cookies=cookies).status_code == 200

    response = client.get(f"/api/v1/trips?q={'р' * 101}", cookies=cookies)
    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "VALIDATION_FAILED"
    assert body["message"] == SEARCH_ERROR_MESSAGE
    assert body["fields"] == [{"field": "q", "message": SEARCH_ERROR_MESSAGE}]


def test_trip_l11_a_04_no_matches(client: TestClient, seed: SeedData) -> None:
    response = client.get(
        "/api/v1/trips?q=НесуществующееНазвание",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
    )
    assert response.status_code == 200
    assert response.json() == {"items": [], "page": 1, "total": 0}


def test_trip_l11_a_05_blank_query_and_auth_regression(
    client: TestClient, seed: SeedData
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    ordinary = client.get("/api/v1/trips?page=1", cookies=cookies)
    blank = client.get("/api/v1/trips?page=1&q=%20%20%20", cookies=cookies)

    assert ordinary.status_code == 200
    assert blank.status_code == 200
    assert blank.json() == ordinary.json()
    assert ordinary.json()["total"] == 1

    unauthorized = client.get("/api/v1/trips?q=Рим")
    assert unauthorized.status_code == 401
    assert unauthorized.json()["error"] == "UNAUTHORIZED"
