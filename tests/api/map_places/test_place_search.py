from __future__ import annotations

import time
from typing import Any

from fastapi.testclient import TestClient
from psycopg import Connection

from tests.api.map_places.helpers import SeedData, auth_cookies
from tests.helpers.db import create_place, create_trip


def test_map_l12_a_01_search_case_trim_origin_and_access(
    client: TestClient,
    seed: SeedData,
    db_conn: Connection[Any],
) -> None:
    cafe_id = create_place(
        db_conn,
        trip_id=seed.trip_id,
        name="Кафе у Колизея",
        origin="custom",
        lat=41.891,
        lon=12.493,
    )
    other_trip_id = create_trip(
        db_conn,
        owner_id=seed.outsider_id,
        title="Поездка постороннего",
    )
    create_place(
        db_conn,
        trip_id=other_trip_id,
        name="Чужой Колизей",
        origin="custom",
        lat=41.895,
        lon=12.495,
    )

    owner_cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places?q=%20%D0%BA%D0%9E%D0%BB%D0%B8%D0%97%D0%B5%20",
        cookies=owner_cookies,
    )
    assert resp.status_code == 200
    items = resp.json()["items"]
    names = [item["name"] for item in items]
    assert names == ["Колизей", "Кафе у Колизея"]
    assert items[0]["id"] == str(seed.used_place_id)
    assert items[0]["origin"] == "poi"
    assert items[0]["isUsed"] is True
    assert items[1]["id"] == str(cafe_id)
    assert items[1]["origin"] == "custom"
    assert items[1]["isUsed"] is False
    assert "Отель Artemis" not in names
    assert "Чужой Колизей" not in names

    editor_cookies = auth_cookies(seed.editor_token, seed.editor_csrf)
    editor_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "ARTEMIS"},
        cookies=editor_cookies,
    )
    assert editor_resp.status_code == 200
    editor_items = editor_resp.json()["items"]
    assert len(editor_items) == 1
    assert editor_items[0]["id"] == str(seed.unused_place_id)
    assert editor_items[0]["name"] == "Отель Artemis"
    assert editor_items[0]["origin"] == "custom"
    assert editor_items[0]["isUsed"] is False

    outsider_cookies = auth_cookies(seed.outsider_token, seed.outsider_csrf)
    outsider_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "Колизей"},
        cookies=outsider_cookies,
    )
    assert outsider_resp.status_code == 403

    guest_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "Колизей"},
    )
    assert guest_resp.status_code == 401


def test_map_l12_a_02_like_metacharacters_and_order(
    client: TestClient,
    seed: SeedData,
    db_conn: Connection[Any],
) -> None:
    place_names = [
        "Скидка 100%",
        "Маршрут А_Б",
        "Путь \\ Колизей",
        "Маршрут АХБ",
        "Прогулка",
    ]
    for name in place_names:
        time.sleep(0.01)
        create_place(
            db_conn,
            trip_id=seed.trip_id,
            name=name,
            origin="custom",
            lat=41.892,
            lon=12.494,
        )

    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)

    percent_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "%"},
        cookies=cookies,
    )
    assert percent_resp.status_code == 200
    assert [item["name"] for item in percent_resp.json()["items"]] == ["Скидка 100%"]

    underscore_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "_"},
        cookies=cookies,
    )
    assert underscore_resp.status_code == 200
    assert [item["name"] for item in underscore_resp.json()["items"]] == ["Маршрут А_Б"]

    backslash_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "\\"},
        cookies=cookies,
    )
    assert backslash_resp.status_code == 200
    assert [item["name"] for item in backslash_resp.json()["items"]] == ["Путь \\ Колизей"]

    route_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "Маршрут"},
        cookies=cookies,
    )
    assert route_resp.status_code == 200
    assert [item["name"] for item in route_resp.json()["items"]] == [
        "Маршрут А_Б",
        "Маршрут АХБ",
    ]


def test_map_l12_a_03_query_length_boundaries(
    client: TestClient,
    seed: SeedData,
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)

    short_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "К"},
        cookies=cookies,
    )
    assert short_resp.status_code == 200
    assert [item["name"] for item in short_resp.json()["items"]] == ["Колизей"]

    max_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "а" * 100},
        cookies=cookies,
    )
    assert max_resp.status_code == 200
    assert max_resp.json() == {"items": []}

    padded_max_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "  " + "а" * 100 + "  "},
        cookies=cookies,
    )
    assert padded_max_resp.status_code == 200
    assert padded_max_resp.json() == {"items": []}

    too_long_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "а" * 101},
        cookies=cookies,
    )
    assert too_long_resp.status_code == 400
    body = too_long_resp.json()
    assert body["error"] == "VALIDATION_FAILED"
    assert body["message"] == "Запрос поиска должен содержать не более 100 символов"
    assert body["fields"] == [
        {
            "field": "q",
            "message": "Запрос поиска должен содержать не более 100 символов",
        }
    ]


def test_map_l12_a_04_empty_result_and_default_list(
    client: TestClient,
    seed: SeedData,
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)

    empty_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "НесуществующееМесто"},
        cookies=cookies,
    )
    assert empty_resp.status_code == 200
    assert empty_resp.json() == {"items": []}

    absent_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        cookies=cookies,
    )
    assert absent_resp.status_code == 200
    assert [item["name"] for item in absent_resp.json()["items"]] == [
        "Колизей",
        "Отель Artemis",
    ]

    spaces_resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/places",
        params={"q": "   "},
        cookies=cookies,
    )
    assert spaces_resp.status_code == 200
    assert [item["name"] for item in spaces_resp.json()["items"]] == [
        "Колизей",
        "Отель Artemis",
    ]
