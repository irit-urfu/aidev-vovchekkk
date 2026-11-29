from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID, uuid4

from psycopg import Connection

ORIGIN = "http://localhost:8000"
POI_SECRET = "test-poi-secret-value-0123456789"
SESSION_COOKIE = "__Host-tf_sid"
CSRF_COOKIE = "tf_csrf"
CSRF_HEADER = "X-CSRF-Token"
TRIP_START = date(2026, 5, 15)
TRIP_END = date(2026, 5, 18)


@dataclass(frozen=True, slots=True)
class SeedData:
    owner_id: UUID
    editor_id: UUID
    outsider_id: UUID
    owner_token: str
    editor_token: str
    outsider_token: str
    owner_csrf: str
    editor_csrf: str
    outsider_csrf: str
    trip_id: UUID
    places: dict[str, UUID]
    activities: dict[str, UUID]


def auth_cookies(session_token: str, csrf_token: str) -> dict[str, str]:
    return {SESSION_COOKIE: session_token, CSRF_COOKIE: csrf_token}


def csrf_headers(csrf_token: str, *, idempotency_key: str | None = None) -> dict[str, str]:
    headers = {
        "Origin": ORIGIN,
        CSRF_HEADER: csrf_token,
        "Content-Type": "application/json",
    }
    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key
    return headers


def create_day_state(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    day_date: date,
    day_version: int = 0,
) -> None:
    conn.execute(
        "INSERT INTO trip_day_states (trip_id, day_date, day_version) VALUES (%s, %s, %s)",
        (trip_id, day_date, day_version),
    )


def create_activity(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    day_date: date,
    place_id: UUID,
    sort_order: int,
    visit_time: str | None = None,
) -> UUID:
    activity_id = uuid4()
    conn.execute(
        "INSERT INTO activities (id, trip_id, day_date, place_id, sort_order, visit_time) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (activity_id, trip_id, day_date, place_id, sort_order, visit_time),
    )
    return activity_id


def create_activities(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    day_date: date,
    place_ids: list[UUID],
    start_sort: int = 1,
    visit_time: str | None = None,
) -> list[UUID]:
    rows: list[tuple[UUID, UUID, date, UUID, int, str | None]] = []
    activity_ids: list[UUID] = []
    for offset, place_id in enumerate(place_ids):
        activity_id = uuid4()
        activity_ids.append(activity_id)
        rows.append(
            (
                activity_id,
                trip_id,
                day_date,
                place_id,
                start_sort + offset,
                visit_time,
            )
        )
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO activities (id, trip_id, day_date, place_id, sort_order, visit_time) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            rows,
        )
    return activity_ids


def count_activities(conn: Connection[Any], *, trip_id: UUID, day_date: date) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM activities WHERE trip_id = %s AND day_date = %s",
        (trip_id, day_date),
    ).fetchone()
    return int(row[0])


def day_version(conn: Connection[Any], *, trip_id: UUID, day_date: date) -> int | None:
    row = conn.execute(
        "SELECT day_version FROM trip_day_states WHERE trip_id = %s AND day_date = %s",
        (trip_id, day_date),
    ).fetchone()
    return None if row is None else int(row[0])


def activity_order(
    conn: Connection[Any], *, trip_id: UUID, day_date: date
) -> list[tuple[UUID, int]]:
    rows = conn.execute(
        "SELECT id, sort_order FROM activities WHERE trip_id = %s AND day_date = %s "
        "ORDER BY sort_order ASC",
        (trip_id, day_date),
    ).fetchall()
    return [(row[0], int(row[1])) for row in rows]
