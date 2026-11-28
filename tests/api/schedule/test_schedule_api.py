from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.shared.poi_token import sign_poi_token
from tests.api.schedule.helpers import (
    ORIGIN,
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

API = "/api/v1/trips"


def _day_url(trip_id: Any, day: str) -> str:
    return f"{API}/{trip_id}/days/{day}"


def _activities_url(trip_id: Any, day: str) -> str:
    return f"{API}/{trip_id}/days/{day}/activities"


def _assert_no_stack(response: Any) -> None:
    body = response.text.lower()
    assert "stack" not in body
    assert "traceback" not in body


def test_sch_a_01_day_state_and_sort_order(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)

    empty = client.get(_day_url(seed.trip_id, "2026-05-15"), cookies=cookies)
    assert empty.status_code == 200
    empty_body = empty.json()
    assert empty_body["tripId"] == str(seed.trip_id)
    assert empty_body["dayDate"] == "2026-05-15"
    assert empty_body["dayVersion"] == 0
    assert empty_body["activities"] == []
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=date(2026, 5, 15)) is None

    filled = client.get(_day_url(seed.trip_id, "2026-05-16"), cookies=cookies)
    assert filled.status_code == 200
    body = filled.json()
    assert body["tripId"] == str(seed.trip_id)
    assert body["dayDate"] == "2026-05-16"
    assert body["dayVersion"] == 12

    activities = body["activities"]
    assert len(activities) == 4
    assert [item["sortOrder"] for item in activities] == [1, 2, 3, 4]
    assert [item["placeName"] for item in activities] == [
        "Колизей",
        "Римский форум",
        "Пантеон",
        "Отель Artemis",
    ]
    assert activities[1]["visitTime"] == "18:00"
    assert activities[2]["visitTime"] == "09:00"
    assert activities[1]["lat"] == activities[2]["lat"]
    assert activities[1]["lon"] == activities[2]["lon"]
    assert len({item["id"] for item in activities}) == 4
    assert activities[0]["isOutsideCity"] is False
    assert activities[3]["isOutsideCity"] is True
    assert activities[3]["visitTime"] is None


def test_sch_a_02_add_activity_repeat_and_limit(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    headers = csrf_headers(seed.owner_csrf)
    url = _activities_url(seed.trip_id, "2026-05-15")

    first = client.post(
        url,
        json={
            "placeId": str(seed.places["colosseum"]),
            "visitTime": "10:00",
            "expectedDayVersion": 0,
        },
        cookies=cookies,
        headers=headers,
    )
    assert first.status_code == 201
    first_body = first.json()
    assert first_body["dayVersion"] == 1
    assert first_body["activity"]["sortOrder"] == 1
    assert first_body["activity"]["placeId"] == str(seed.places["colosseum"])
    assert first_body["activity"]["visitTime"] == "10:00"

    second = client.post(
        url,
        json={
            "placeId": str(seed.places["colosseum"]),
            "visitTime": "12:00",
            "expectedDayVersion": 1,
        },
        cookies=cookies,
        headers=headers,
    )
    assert second.status_code == 201
    second_body = second.json()
    assert second_body["dayVersion"] == 2
    assert second_body["activity"]["sortOrder"] == 2
    assert second_body["activity"]["id"] != first_body["activity"]["id"]
    assert count_activities(db_conn, trip_id=seed.trip_id, day_date=date(2026, 5, 15)) == 2
    place_count = db_conn.execute(
        "SELECT COUNT(*) FROM places WHERE trip_id = %s AND osm_id = %s",
        (seed.trip_id, "node/1001"),
    ).fetchone()[0]
    assert int(place_count) == 1

    limit_day = date(2026, 5, 17)
    create_day_state(db_conn, trip_id=seed.trip_id, day_date=limit_day, day_version=99)
    create_activities(
        db_conn,
        trip_id=seed.trip_id,
        day_date=limit_day,
        place_ids=[seed.places["colosseum"]] * 99,
    )
    limit_url = _activities_url(seed.trip_id, "2026-05-17")

    hundredth = client.post(
        limit_url,
        json={
            "placeId": str(seed.places["forum"]),
            "visitTime": None,
            "expectedDayVersion": 99,
        },
        cookies=cookies,
        headers=headers,
    )
    assert hundredth.status_code == 201
    hundredth_body = hundredth.json()
    assert hundredth_body["dayVersion"] == 100
    assert hundredth_body["activity"]["sortOrder"] == 100
    assert count_activities(db_conn, trip_id=seed.trip_id, day_date=limit_day) == 100

    overflow = client.post(
        limit_url,
        json={
            "placeId": str(seed.places["pantheon"]),
            "visitTime": None,
            "expectedDayVersion": 100,
        },
        cookies=cookies,
        headers=headers,
    )
    assert overflow.status_code == 409
    overflow_body = overflow.json()
    assert overflow_body["error"] == "DAY_ACTIVITY_LIMIT_EXCEEDED"
    assert overflow_body["message"] == "Достигнут максимум: 100 активностей в день"
    assert count_activities(db_conn, trip_id=seed.trip_id, day_date=limit_day) == 100


def test_sch_a_03_poi_token_and_idempotency(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    url = _activities_url(seed.trip_id, "2026-05-15")
    idempotency_key = "c9d8e7f6-4444-4000-8000-000000000004"
    token = sign_poi_token(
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
    payload = {"poiToken": token, "visitTime": "10:00", "expectedDayVersion": 0}
    headers = csrf_headers(seed.owner_csrf, idempotency_key=idempotency_key)

    created = client.post(url, json=payload, cookies=cookies, headers=headers)
    assert created.status_code == 201
    created_body = created.json()
    assert created_body["dayVersion"] == 1
    assert created_body["activity"]["sortOrder"] == 1
    assert created_body["activity"]["placeName"] == "Колизей"
    place_row = db_conn.execute(
        "SELECT origin FROM places WHERE trip_id = %s AND osm_id = %s",
        (seed.trip_id, "node/12345"),
    ).fetchone()
    assert place_row is not None
    assert place_row[0] == "poi"
    assert count_activities(db_conn, trip_id=seed.trip_id, day_date=date(2026, 5, 15)) == 1

    repeated = client.post(url, json=payload, cookies=cookies, headers=headers)
    assert repeated.status_code == 201
    repeated_body = repeated.json()
    assert repeated_body["activity"]["id"] == created_body["activity"]["id"]
    assert repeated_body["dayVersion"] == 1
    assert count_activities(db_conn, trip_id=seed.trip_id, day_date=date(2026, 5, 15)) == 1
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=date(2026, 5, 15)) == 1

    conflicting = client.post(
        url,
        json={"poiToken": token, "visitTime": "11:00", "expectedDayVersion": 1},
        cookies=cookies,
        headers=headers,
    )
    assert conflicting.status_code == 409
    assert conflicting.json()["error"] == "IDEMPOTENCY_CONFLICT"

    payload_b64, signature_b64 = token.split(".", 1)
    replacement = "A" if signature_b64[0] != "A" else "B"
    tampered_token = f"{payload_b64}.{replacement}{signature_b64[1:]}"
    invalid = client.post(
        url,
        json={
            "poiToken": tampered_token,
            "visitTime": "10:00",
            "expectedDayVersion": 1,
        },
        cookies=cookies,
        headers=csrf_headers(
            seed.owner_csrf, idempotency_key="11111111-2222-4000-8000-000000000005"
        ),
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"] == "INVALID_POI_TOKEN"


def test_sch_a_04_reorder_validation_and_conflict(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    headers = csrf_headers(seed.owner_csrf)

    day = date(2026, 5, 17)
    create_day_state(db_conn, trip_id=seed.trip_id, day_date=day, day_version=5)
    activity_a, activity_b, activity_c = create_activities(
        db_conn,
        trip_id=seed.trip_id,
        day_date=day,
        place_ids=[
            seed.places["colosseum"],
            seed.places["forum"],
            seed.places["pantheon"],
        ],
    )
    reorder_url = f"{_activities_url(seed.trip_id, '2026-05-17')}/reorder"

    reordered = client.put(
        reorder_url,
        json={
            "activityIds": [str(activity_c), str(activity_a), str(activity_b)],
            "expectedDayVersion": 5,
        },
        cookies=cookies,
        headers=headers,
    )
    assert reordered.status_code == 200
    reordered_body = reordered.json()
    assert reordered_body["tripId"] == str(seed.trip_id)
    assert reordered_body["dayDate"] == "2026-05-17"
    assert reordered_body["dayVersion"] == 6
    assert [item["sortOrder"] for item in reordered_body["activities"]] == [1, 2, 3]
    assert [item["id"] for item in reordered_body["activities"]] == [
        str(activity_c),
        str(activity_a),
        str(activity_b),
    ]
    assert activity_order(db_conn, trip_id=seed.trip_id, day_date=day) == [
        (activity_c, 1),
        (activity_a, 2),
        (activity_b, 3),
    ]

    incomplete = client.put(
        reorder_url,
        json={
            "activityIds": [str(activity_c), str(activity_a)],
            "expectedDayVersion": 6,
        },
        cookies=cookies,
        headers=headers,
    )
    assert incomplete.status_code == 400
    assert incomplete.json()["error"] == "VALIDATION_FAILED"
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=day) == 6

    other_day = date(2026, 5, 18)
    create_day_state(db_conn, trip_id=seed.trip_id, day_date=other_day, day_version=1)
    foreign_activity = create_activity(
        db_conn,
        trip_id=seed.trip_id,
        day_date=other_day,
        place_id=seed.places["artemis"],
        sort_order=1,
        visit_time=None,
    )
    foreign = client.put(
        reorder_url,
        json={
            "activityIds": [str(activity_c), str(activity_a), str(foreign_activity)],
            "expectedDayVersion": 6,
        },
        cookies=cookies,
        headers=headers,
    )
    assert foreign.status_code == 400
    assert foreign.json()["error"] == "VALIDATION_FAILED"
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=day) == 6

    race_day = date(2026, 5, 15)
    create_day_state(db_conn, trip_id=seed.trip_id, day_date=race_day, day_version=1)
    race_a, race_b, race_c = create_activities(
        db_conn,
        trip_id=seed.trip_id,
        day_date=race_day,
        place_ids=[
            seed.places["colosseum"],
            seed.places["forum"],
            seed.places["pantheon"],
        ],
    )
    race_url = f"{_activities_url(seed.trip_id, '2026-05-15')}/reorder"
    order_one = [str(race_c), str(race_a), str(race_b)]
    order_two = [str(race_b), str(race_c), str(race_a)]

    def _reorder(activity_ids: list[str]) -> Any:
        thread_client = TestClient(client.app)
        return thread_client.put(
            race_url,
            json={"activityIds": activity_ids, "expectedDayVersion": 1},
            cookies=cookies,
            headers=headers,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(_reorder, order_one), executor.submit(_reorder, order_two)]
        responses = [future.result() for future in futures]

    statuses = sorted(response.status_code for response in responses)
    assert statuses == [200, 409]

    conflict = next(response for response in responses if response.status_code == 409)
    conflict_body = conflict.json()
    assert conflict_body["error"] == "DAY_VERSION_CONFLICT"
    assert conflict_body["currentDayVersion"] == 2
    assert (
        conflict_body["message"]
        == "План дня был изменён другим участником. Обновите расписание и повторите действие"
    )

    winner = next(response for response in responses if response.status_code == 200)
    winner_ids = [item["id"] for item in winner.json()["activities"]]
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=race_day) == 2
    assert [str(item_id) for item_id, _ in activity_order(
        db_conn, trip_id=seed.trip_id, day_date=race_day
    )] == winner_ids


def test_sch_a_05_update_visit_time(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    headers = csrf_headers(seed.owner_csrf)

    day = date(2026, 5, 17)
    create_day_state(db_conn, trip_id=seed.trip_id, day_date=day, day_version=4)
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
    patch_url = f"{_activities_url(seed.trip_id, '2026-05-17')}/{activity_b}"

    updated = client.patch(
        patch_url,
        json={"visitTime": "15:30", "expectedDayVersion": 4},
        cookies=cookies,
        headers=headers,
    )
    assert updated.status_code == 200
    updated_body = updated.json()
    assert updated_body["dayVersion"] == 5
    assert updated_body["activity"]["id"] == str(activity_b)
    assert updated_body["activity"]["visitTime"] == "15:30"
    assert updated_body["activity"]["sortOrder"] == 2

    reset = client.patch(
        patch_url,
        json={"visitTime": None, "expectedDayVersion": 5},
        cookies=cookies,
        headers=headers,
    )
    assert reset.status_code == 200
    reset_body = reset.json()
    assert reset_body["dayVersion"] == 6
    assert reset_body["activity"]["visitTime"] is None
    assert reset_body["activity"]["sortOrder"] == 2

    invalid = client.patch(
        patch_url,
        json={"visitTime": "25:00", "expectedDayVersion": 6},
        cookies=cookies,
        headers=headers,
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"] == "VALIDATION_FAILED"

    stale = client.patch(
        patch_url,
        json={"visitTime": "10:00", "expectedDayVersion": 4},
        cookies=cookies,
        headers=headers,
    )
    assert stale.status_code == 409
    stale_body = stale.json()
    assert stale_body["error"] == "DAY_VERSION_CONFLICT"
    assert stale_body["currentDayVersion"] == 6
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=day) == 6


def test_sch_a_06_delete_activity_and_keep_place(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    cookies = auth_cookies(seed.owner_token, seed.owner_csrf)
    headers = csrf_headers(seed.owner_csrf)

    other_day = date(2026, 5, 15)
    create_day_state(db_conn, trip_id=seed.trip_id, day_date=other_day, day_version=1)
    other_activity = create_activity(
        db_conn,
        trip_id=seed.trip_id,
        day_date=other_day,
        place_id=seed.places["colosseum"],
        sort_order=1,
        visit_time="10:00",
    )

    day = date(2026, 5, 17)
    create_day_state(db_conn, trip_id=seed.trip_id, day_date=day, day_version=1)
    activity_a, activity_b, activity_c, activity_d = create_activities(
        db_conn,
        trip_id=seed.trip_id,
        day_date=day,
        place_ids=[
            seed.places["forum"],
            seed.places["colosseum"],
            seed.places["pantheon"],
            seed.places["artemis"],
        ],
    )

    delete_url = (
        f"{_activities_url(seed.trip_id, '2026-05-17')}/{activity_b}?expectedDayVersion=1"
    )
    deleted = client.delete(delete_url, cookies=cookies, headers=headers)
    assert deleted.status_code == 200
    deleted_body = deleted.json()
    assert deleted_body["dayVersion"] == 2
    assert [item["id"] for item in deleted_body["activities"]] == [
        str(activity_a),
        str(activity_c),
        str(activity_d),
    ]
    assert [item["sortOrder"] for item in deleted_body["activities"]] == [1, 2, 3]
    assert activity_order(db_conn, trip_id=seed.trip_id, day_date=day) == [
        (activity_a, 1),
        (activity_c, 2),
        (activity_d, 3),
    ]

    place_count = db_conn.execute(
        "SELECT COUNT(*) FROM places WHERE trip_id = %s AND id = %s",
        (seed.trip_id, seed.places["colosseum"]),
    ).fetchone()[0]
    assert int(place_count) == 1
    assert activity_order(db_conn, trip_id=seed.trip_id, day_date=other_day) == [
        (other_activity, 1)
    ]
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=other_day) == 1


def test_sch_a_07_access_control_and_payload_validation(
    client: TestClient, seed: SeedData, db_conn: Any
) -> None:
    day = date(2026, 5, 16)
    day_url = _day_url(seed.trip_id, "2026-05-16")
    post_url = _activities_url(seed.trip_id, "2026-05-16")
    patch_url = f"{post_url}/{seed.activities['forum']}"

    unauthorized = client.get(day_url)
    assert unauthorized.status_code == 401
    assert unauthorized.json()["error"] == "UNAUTHORIZED"
    _assert_no_stack(unauthorized)

    outsider = client.get(
        day_url, cookies=auth_cookies(seed.outsider_token, seed.outsider_csrf)
    )
    assert outsider.status_code == 403
    assert outsider.json()["error"] == "FORBIDDEN"
    _assert_no_stack(outsider)

    missing_trip = client.get(
        _day_url(uuid4(), "2026-05-16"),
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
    )
    assert missing_trip.status_code == 404
    assert missing_trip.json()["error"] == "NOT_FOUND"
    _assert_no_stack(missing_trip)

    no_csrf = client.post(
        post_url,
        json={
            "placeId": str(seed.places["colosseum"]),
            "visitTime": "10:00",
            "expectedDayVersion": 12,
        },
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers={"Origin": ORIGIN, "Content-Type": "application/json"},
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"] == "CSRF_FORBIDDEN"
    _assert_no_stack(no_csrf)

    extra_field = client.patch(
        patch_url,
        json={"extra": 1, "visitTime": "10:00", "expectedDayVersion": 12},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert extra_field.status_code == 400
    assert extra_field.json()["error"] == "VALIDATION_FAILED"
    _assert_no_stack(extra_field)

    assert count_activities(db_conn, trip_id=seed.trip_id, day_date=day) == 4
    assert day_version(db_conn, trip_id=seed.trip_id, day_date=day) == 12
