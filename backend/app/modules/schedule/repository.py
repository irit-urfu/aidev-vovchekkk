from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, cast
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb


@dataclass(frozen=True, slots=True)
class TripDates:
    start_date: date
    end_date: date


@dataclass(frozen=True, slots=True)
class PlaceRow:
    id: UUID
    name: str
    origin: str
    lat: float
    lon: float
    address: str | None
    is_outside_city: bool


@dataclass(frozen=True, slots=True)
class ActivityRow:
    id: UUID
    place_id: UUID
    sort_order: int
    visit_time: str | None
    place_name: str
    origin: str
    lat: float
    lon: float
    address: str | None
    is_outside_city: bool


@dataclass(frozen=True, slots=True)
class IdempotencyRecord:
    request_hash: str
    status_code: int
    response_body: dict[str, Any]
    is_active: bool


def get_trip_dates(conn: Connection[Any], trip_id: UUID) -> TripDates | None:
    row = conn.execute(
        "SELECT start_date, end_date FROM trips WHERE id = %s",
        (trip_id,),
    ).fetchone()
    if row is None:
        return None
    return TripDates(start_date=row[0], end_date=row[1])


def get_day_version(conn: Connection[Any], trip_id: UUID, day_date: date) -> int | None:
    row = conn.execute(
        "SELECT day_version FROM trip_day_states WHERE trip_id = %s AND day_date = %s",
        (trip_id, day_date),
    ).fetchone()
    return None if row is None else int(row[0])


def insert_day_state_if_absent(conn: Connection[Any], trip_id: UUID, day_date: date) -> None:
    conn.execute(
        "INSERT INTO trip_day_states (trip_id, day_date, day_version) VALUES (%s, %s, 0) "
        "ON CONFLICT (trip_id, day_date) DO NOTHING",
        (trip_id, day_date),
    )


def lock_day_version(conn: Connection[Any], trip_id: UUID, day_date: date) -> int | None:
    row = conn.execute(
        "SELECT day_version FROM trip_day_states "
        "WHERE trip_id = %s AND day_date = %s FOR UPDATE",
        (trip_id, day_date),
    ).fetchone()
    return None if row is None else int(row[0])


def increment_day_version(conn: Connection[Any], trip_id: UUID, day_date: date) -> int:
    row = conn.execute(
        "UPDATE trip_day_states SET day_version = day_version + 1 "
        "WHERE trip_id = %s AND day_date = %s RETURNING day_version",
        (trip_id, day_date),
    ).fetchone()
    if row is None:
        raise RuntimeError("Не удалось обновить версию дня")
    return int(row[0])


def count_activities(conn: Connection[Any], trip_id: UUID, day_date: date) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM activities WHERE trip_id = %s AND day_date = %s",
        (trip_id, day_date),
    ).fetchone()
    if row is None:
        return 0
    return int(row[0])


def list_activities(conn: Connection[Any], trip_id: UUID, day_date: date) -> list[ActivityRow]:
    rows = conn.execute(
        "SELECT a.id, a.place_id, a.sort_order, a.visit_time, "
        "p.name, p.origin, p.lat, p.lon, p.address, p.is_outside_city "
        "FROM activities a JOIN places p ON p.id = a.place_id "
        "WHERE a.trip_id = %s AND a.day_date = %s "
        "ORDER BY a.sort_order ASC",
        (trip_id, day_date),
    ).fetchall()
    return [_activity_row(row) for row in rows]


def get_activity(
    conn: Connection[Any], trip_id: UUID, day_date: date, activity_id: UUID
) -> ActivityRow | None:
    row = conn.execute(
        "SELECT a.id, a.place_id, a.sort_order, a.visit_time, "
        "p.name, p.origin, p.lat, p.lon, p.address, p.is_outside_city "
        "FROM activities a JOIN places p ON p.id = a.place_id "
        "WHERE a.trip_id = %s AND a.day_date = %s AND a.id = %s",
        (trip_id, day_date, activity_id),
    ).fetchone()
    return None if row is None else _activity_row(row)


def _activity_row(row: tuple[Any, ...]) -> ActivityRow:
    return ActivityRow(
        id=row[0],
        place_id=row[1],
        sort_order=int(row[2]),
        visit_time=row[3],
        place_name=row[4],
        origin=row[5],
        lat=row[6],
        lon=row[7],
        address=row[8],
        is_outside_city=bool(row[9]),
    )


def next_sort_order(conn: Connection[Any], trip_id: UUID, day_date: date) -> int:
    row = conn.execute(
        "SELECT COALESCE(MAX(sort_order), 0) + 1 FROM activities "
        "WHERE trip_id = %s AND day_date = %s",
        (trip_id, day_date),
    ).fetchone()
    if row is None:
        return 1
    return int(row[0])


def insert_activity(
    conn: Connection[Any],
    *,
    activity_id: UUID,
    trip_id: UUID,
    day_date: date,
    place_id: UUID,
    sort_order: int,
    visit_time: str | None,
) -> None:
    conn.execute(
        "INSERT INTO activities (id, trip_id, day_date, place_id, sort_order, visit_time) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (activity_id, trip_id, day_date, place_id, sort_order, visit_time),
    )


def get_place_in_trip(
    conn: Connection[Any], trip_id: UUID, place_id: UUID
) -> PlaceRow | None:
    row = conn.execute(
        "SELECT id, name, origin, lat, lon, address, is_outside_city "
        "FROM places WHERE trip_id = %s AND id = %s",
        (trip_id, place_id),
    ).fetchone()
    return None if row is None else _place_row(row)


def find_place_by_osm(conn: Connection[Any], trip_id: UUID, osm_id: str) -> PlaceRow | None:
    row = conn.execute(
        "SELECT id, name, origin, lat, lon, address, is_outside_city "
        "FROM places WHERE trip_id = %s AND osm_id = %s AND origin = 'poi'",
        (trip_id, osm_id),
    ).fetchone()
    return None if row is None else _place_row(row)


def _place_row(row: tuple[Any, ...]) -> PlaceRow:
    return PlaceRow(
        id=row[0],
        name=row[1],
        origin=row[2],
        lat=row[3],
        lon=row[4],
        address=row[5],
        is_outside_city=bool(row[6]),
    )


def insert_poi_place(
    conn: Connection[Any],
    *,
    place_id: UUID,
    trip_id: UUID,
    osm_id: str,
    name: str,
    lat: float,
    lon: float,
    address: str | None,
    is_outside_city: bool,
) -> UUID | None:
    row = conn.execute(
        "INSERT INTO places "
        "(id, trip_id, origin, osm_id, name, lat, lon, address, is_outside_city) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (trip_id, osm_id) WHERE origin = 'poi' DO NOTHING "
        "RETURNING id",
        (
            place_id,
            trip_id,
            "poi",
            osm_id,
            name,
            lat,
            lon,
            address,
            is_outside_city,
        ),
    ).fetchone()
    if row is None:
        return None
    return cast(UUID, row[0])


def update_visit_time(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    day_date: date,
    activity_id: UUID,
    visit_time: str | None,
) -> None:
    conn.execute(
        "UPDATE activities SET visit_time = %s "
        "WHERE id = %s AND trip_id = %s AND day_date = %s",
        (visit_time, activity_id, trip_id, day_date),
    )


def delete_activity(
    conn: Connection[Any], *, trip_id: UUID, day_date: date, activity_id: UUID
) -> None:
    conn.execute(
        "DELETE FROM activities WHERE id = %s AND trip_id = %s AND day_date = %s",
        (activity_id, trip_id, day_date),
    )


def set_sort_order(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    day_date: date,
    activity_id: UUID,
    sort_order: int,
) -> None:
    conn.execute(
        "UPDATE activities SET sort_order = %s "
        "WHERE id = %s AND trip_id = %s AND day_date = %s",
        (sort_order, activity_id, trip_id, day_date),
    )


def compact_sort_order(conn: Connection[Any], trip_id: UUID, day_date: date) -> None:
    conn.execute(
        "WITH ordered AS ("
        "SELECT id, ROW_NUMBER() OVER (ORDER BY sort_order ASC) AS new_order "
        "FROM activities WHERE trip_id = %s AND day_date = %s"
        ") "
        "UPDATE activities AS target SET sort_order = ordered.new_order "
        "FROM ordered WHERE target.id = ordered.id",
        (trip_id, day_date),
    )


def get_idempotency(
    conn: Connection[Any], *, trip_id: UUID, user_id: UUID, idempotency_key: str
) -> IdempotencyRecord | None:
    row = conn.execute(
        "SELECT request_hash, status_code, response_body, expires_at > NOW() "
        "FROM idempotency_keys "
        "WHERE trip_id = %s AND user_id = %s AND idempotency_key = %s",
        (trip_id, user_id, idempotency_key),
    ).fetchone()
    if row is None:
        return None
    return IdempotencyRecord(
        request_hash=str(row[0]),
        status_code=int(row[1]),
        response_body=cast(dict[str, Any], row[2]),
        is_active=bool(row[3]),
    )


def upsert_idempotency(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    user_id: UUID,
    idempotency_key: str,
    request_hash: str,
    status_code: int,
    response_body: dict[str, Any],
) -> None:
    conn.execute(
        "INSERT INTO idempotency_keys "
        "(trip_id, user_id, idempotency_key, request_hash, status_code, response_body, expires_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, NOW() + INTERVAL '24 hours') "
        "ON CONFLICT (trip_id, user_id, idempotency_key) DO UPDATE SET "
        "request_hash = EXCLUDED.request_hash, "
        "status_code = EXCLUDED.status_code, "
        "response_body = EXCLUDED.response_body, "
        "expires_at = EXCLUDED.expires_at, "
        "created_at = NOW()",
        (
            trip_id,
            user_id,
            idempotency_key,
            request_hash,
            status_code,
            Jsonb(response_body),
        ),
    )
