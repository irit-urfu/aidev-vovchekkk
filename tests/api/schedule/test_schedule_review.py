from __future__ import annotations

import time
from datetime import date
from typing import Any

from fastapi.testclient import TestClient

from backend.app.shared.poi_token import sign_poi_token
from tests.api.schedule.helpers import (
    POI_SECRET,
    SeedData,
    activity_order,
    auth_cookies,
    count_activities,
    create_activities,
    create_activity,
    create_day_state,
    csrf_headers,
    day_version,
)
from tests.helpers.db import create_place, create_trip

API = "/api/v1/trips"


def _day_url(trip_id: Any, day: str) -> str:
    return f"{API}/{trip_id}/days/{day}"


def _activities_url(trip_id: Any, day: str) -> str:
    return f"{API}/{trip_id}/days/{day}/activities"


def _field_names(body: dict[str, Any]) -> set[str]:
    fields = body.get("fields")
    assert isinstance(fields, list)
    assert fields
    return {str(item["field"]) for item in fields}


def _poi_token() -> str:
    return sign_poi_token(
        {
            "osmId": "node/12345",
            "name": "Колизей",
            "lat": 41.8902,
            "lon": 12.4922,
            "address": "Рим, Piazza del Colosseo, 1",
            "isOutsideCity": False,
        },
        secret=POI_SECRET,
        issued_at=int(time.time()) - 300,
    )


def test_invalid_day_date_returns_400(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)

    out_of_range = client.get(_day_url(seed.trip_id, "2026-05-14"), cookies=cookies)
    assert out_of_range.status_code == 400
    assert out_of_range.json()["error"] == "DATE_OUT_OF_TRIP_RANGE"

    invalid_calendar = client.get(_day_url(seed.trip_id, "2026-02-30"), cookies=cookies)
    assert invalid_calendar.status_code == 400
    invalid_body = invalid_calendar.json()
    assert invalid_body["error"] == "VALIDATION_FAILED"
    assert "date" in _field_names(invalid_body)

    headers = csrf_headers(seed.owner_csrf)
    post_out_of_range = client.post(
        _activities_url(seed.trip_id, "2026-05-19"),
        json={
            "placeId": str(seed.places["colosseum"]),
            "visitTime": None,
            "expectedDayVersion": 0,
        },
        cookies=cookies,
        headers=headers,
    )
    assert post_out_of_range.status_code == 400
    assert post_out_of_range.json()["error"] == "DATE_OUT_OF_TRIP_RANGE"
    assert count_activities(db_conn, trip_id=seed.trip_id, day_date=date(2026, 5, 19)) == 0


def test_poi_token_without_idempotency_key_returns_validation_failed(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    response = client.post(
        _activities_url(seed.trip_id, "2026-05-15"),
        json={"poiToken": _poi_token(), "visitTime": "10:00", "expectedDayVersion": 0},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "VALIDATION_FAILED"
    assert "Idempotency-Key" in _field_names(body)
    assert count_activities(db_conn, trip_id=seed.trip_id, day_date=date(2026, 5, 15)) == 0
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=date(2026, 5, 15)) is None


def test_delete_first_last_and_single_activity_compacts_order(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    headers = csrf_headers(seed.owner_csrf)
    day = date(2026, 5, 17)
    create_day_state(db_conn, trip_id=seed.trip_id, day_date=day, day_version=1)
    activity_a, activity_b, activity_c, activity_d = create_activities(
        db_conn,
        trip_id=seed.trip_id,
        day_date=day,
        place_ids=[
            seed.places["colosseum"],
            seed.places["forum"],
            seed.places["pantheon"],
            seed.places["artemis"],
        ],
    )

    def _delete(activity_id: Any, expected_version: int) -> Any:
        url = f"{_activities_url(seed.trip_id, '2026-05-17')}/{activity_id}"
        return client.delete(
            f"{url}?expectedDayVersion={expected_version}",
            cookies=cookies,
            headers=headers,
        )

    first = _delete(activity_a, 1)
    assert first.status_code == 200
    first_body = first.json()
    assert first_body["dayVersion"] == 2
    assert [item["id"] for item in first_body["activities"]] == [
        str(activity_b),
        str(activity_c),
        str(activity_d),
    ]
    assert [item["sortOrder"] for item in first_body["activities"]] == [1, 2, 3]

    last = _delete(activity_d, 2)
    assert last.status_code == 200
    last_body = last.json()
    assert last_body["dayVersion"] == 3
    assert [item["id"] for item in last_body["activities"]] == [
        str(activity_b),
        str(activity_c),
    ]
    assert [item["sortOrder"] for item in last_body["activities"]] == [1, 2]

    single = _delete(activity_b, 3)
    assert single.status_code == 200
    single_body = single.json()
    assert single_body["dayVersion"] == 4
    assert [item["id"] for item in single_body["activities"]] == [str(activity_c)]
    assert [item["sortOrder"] for item in single_body["activities"]] == [1]

    empty = _delete(activity_c, 4)
    assert empty.status_code == 200
    empty_body = empty.json()
    assert empty_body["dayVersion"] == 5
    assert empty_body["activities"] == []
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=day) == 5


def test_delete_stale_day_version_returns_conflict(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    headers = csrf_headers(seed.owner_csrf)
    day = date(2026, 5, 18)
    create_day_state(db_conn, trip_id=seed.trip_id, day_date=day, day_version=1)
    activity_id = create_activity(
        db_conn,
        trip_id=seed.trip_id,
        day_date=day,
        place_id=seed.places["artemis"],
        sort_order=1,
        visit_time=None,
    )

    response = client.delete(
        f"{_activities_url(seed.trip_id, '2026-05-18')}/{activity_id}?expectedDayVersion=5",
        cookies=cookies,
        headers=headers,
    )
    assert response.status_code == 409
    body = response.json()
    assert body["error"] == "DAY_VERSION_CONFLICT"
    assert body["currentDayVersion"] == 1
    assert activity_order(db_conn, trip_id=seed.trip_id, day_date=day) == [(activity_id, 1)]
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=day) == 1


def test_editor_can_manage_schedule_and_outsider_forbidden(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    editor_cookies = auth_cookies(seed.editor_token, seed.editor_csrf)
    editor_headers = csrf_headers(seed.editor_csrf)

    viewed = client.get(_day_url(seed.trip_id, "2026-05-16"), cookies=editor_cookies)
    assert viewed.status_code == 200

    created = client.post(
        _activities_url(seed.trip_id, "2026-05-15"),
        json={
            "placeId": str(seed.places["colosseum"]),
            "visitTime": "09:00",
            "expectedDayVersion": 0,
        },
        cookies=editor_cookies,
        headers=editor_headers,
    )
    assert created.status_code == 201

    patch_url = f"{_activities_url(seed.trip_id, '2026-05-16')}/{seed.activities['forum']}"
    patched = client.patch(
        patch_url,
        json={"visitTime": "12:00", "expectedDayVersion": 12},
        cookies=editor_cookies,
        headers=editor_headers,
    )
    assert patched.status_code == 200
    assert patched.json()["dayVersion"] == 13

    deleted = client.delete(
        f"{_activities_url(seed.trip_id, '2026-05-16')}/{seed.activities['pantheon']}"
        "?expectedDayVersion=13",
        cookies=editor_cookies,
        headers=editor_headers,
    )
    assert deleted.status_code == 200
    assert deleted.json()["dayVersion"] == 14

    outsider_cookies = auth_cookies(seed.outsider_token, seed.outsider_csrf)
    outsider_headers = csrf_headers(seed.outsider_csrf)
    outsider_post = client.post(
        _activities_url(seed.trip_id, "2026-05-17"),
        json={
            "placeId": str(seed.places["colosseum"]),
            "visitTime": None,
            "expectedDayVersion": 0,
        },
        cookies=outsider_cookies,
        headers=outsider_headers,
    )
    assert outsider_post.status_code == 403
    assert outsider_post.json()["error"] == "FORBIDDEN"

    outsider_patch = client.patch(
        patch_url,
        json={"visitTime": "12:00", "expectedDayVersion": 14},
        cookies=outsider_cookies,
        headers=outsider_headers,
    )
    assert outsider_patch.status_code == 403

    outsider_delete = client.delete(
        f"{_activities_url(seed.trip_id, '2026-05-16')}/{seed.activities['forum']}"
        "?expectedDayVersion=14",
        cookies=outsider_cookies,
        headers=outsider_headers,
    )
    assert outsider_delete.status_code == 403


def test_lazy_day_state_only_for_mutated_day(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    trip_id = create_trip(
        db_conn,
        owner_id=seed.owner_id,
        title="Летняя поездка",
        start_date=date(2026, 7, 1),
        end_date=date(2026, 7, 5),
    )
    place_id = create_place(
        db_conn,
        trip_id=trip_id,
        name="Пантеон",
        origin="poi",
        osm_id="node/7001",
        lat=41.8986,
        lon=12.4768,
        address="Рим, Piazza della Rotonda",
        is_outside_city=False,
    )
    before = db_conn.execute(
        "SELECT COUNT(*) FROM trip_day_states WHERE trip_id = %s",
        (trip_id,),
    ).fetchone()[0]
    assert int(before) == 0

    response = client.post(
        _activities_url(trip_id, "2026-07-03"),
        json={"placeId": str(place_id), "visitTime": None, "expectedDayVersion": 0},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert response.status_code == 201
    assert response.json()["dayVersion"] == 1

    rows = db_conn.execute(
        "SELECT day_date, day_version FROM trip_day_states WHERE trip_id = %s "
        "ORDER BY day_date ASC",
        (trip_id,),
    ).fetchall()
    assert [(row[0], int(row[1])) for row in rows] == [(date(2026, 7, 3), 1)]


def test_place_from_other_trip_returns_place_not_found(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    other_trip_id = create_trip(
        db_conn,
        owner_id=seed.owner_id,
        title="Другая поездка",
        start_date=date(2026, 6, 1),
        end_date=date(2026, 6, 2),
    )
    foreign_place_id = create_place(
        db_conn,
        trip_id=other_trip_id,
        name="Чужое место",
        origin="poi",
        osm_id="node/9001",
        lat=41.9000,
        lon=12.4900,
        address="Рим, Via del Corso, 1",
        is_outside_city=False,
    )

    response = client.post(
        _activities_url(seed.trip_id, "2026-05-15"),
        json={
            "placeId": str(foreign_place_id),
            "visitTime": None,
            "expectedDayVersion": 0,
        },
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert response.status_code == 404
    assert response.json()["error"] == "PLACE_NOT_FOUND"
    assert count_activities(db_conn, trip_id=seed.trip_id, day_date=date(2026, 5, 15)) == 0


def test_validation_failed_contains_fields_and_keeps_db(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    headers = csrf_headers(seed.owner_csrf)
    day = date(2026, 5, 16)
    patch_url = f"{_activities_url(seed.trip_id, '2026-05-16')}/{seed.activities['forum']}"

    invalid_time = client.patch(
        patch_url,
        json={"visitTime": "25:00", "expectedDayVersion": 12},
        cookies=cookies,
        headers=headers,
    )
    assert invalid_time.status_code == 400
    invalid_body = invalid_time.json()
    assert invalid_body["error"] == "VALIDATION_FAILED"
    assert "visitTime" in _field_names(invalid_body)
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=day) == 12
    stored_time = db_conn.execute(
        "SELECT visit_time FROM activities WHERE id = %s",
        (seed.activities["forum"],),
    ).fetchone()
    assert stored_time is not None
    assert stored_time[0] == "18:00"

    extra_field = client.patch(
        patch_url,
        json={"visitTime": "10:00", "expectedDayVersion": 12, "extra": 1},
        cookies=cookies,
        headers=headers,
    )
    assert extra_field.status_code == 400
    extra_body = extra_field.json()
    assert extra_body["error"] == "VALIDATION_FAILED"
    assert _field_names(extra_body)
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=day) == 12

    reorder_url = f"{_activities_url(seed.trip_id, '2026-05-16')}/reorder"
    duplicates = client.put(
        reorder_url,
        json={
            "activityIds": [
                str(seed.activities["forum"]),
                str(seed.activities["forum"]),
                str(seed.activities["pantheon"]),
                str(seed.activities["artemis"]),
            ],
            "expectedDayVersion": 12,
        },
        cookies=cookies,
        headers=headers,
    )
    assert duplicates.status_code == 400
    duplicates_body = duplicates.json()
    assert duplicates_body["error"] == "VALIDATION_FAILED"
    assert "activityIds" in _field_names(duplicates_body)
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=day) == 12
    assert [order for _, order in activity_order(
        db_conn, trip_id=seed.trip_id, day_date=day
    )] == [1, 2, 3, 4]


def test_reorder_duplicate_activity_ids_returns_validation_failed(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    headers = csrf_headers(seed.owner_csrf)
    day = date(2026, 5, 16)

    response = client.put(
        f"{_activities_url(seed.trip_id, '2026-05-16')}/reorder",
        json={
            "activityIds": [
                str(seed.activities["colosseum"]),
                str(seed.activities["forum"]),
                str(seed.activities["forum"]),
                str(seed.activities["pantheon"]),
            ],
            "expectedDayVersion": 12,
        },
        cookies=cookies,
        headers=headers,
    )
    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "VALIDATION_FAILED"
    assert "activityIds" in _field_names(body)
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=day) == 12
    assert [order for _, order in activity_order(
        db_conn, trip_id=seed.trip_id, day_date=day
    )] == [1, 2, 3, 4]
