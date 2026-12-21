"""Параметризованные SQL-запросы модуля `trips` (НФТ-7)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, cast
from uuid import UUID

from psycopg import Connection


@dataclass(frozen=True, slots=True)
class TripRow:
    id: UUID
    owner_id: UUID
    title: str
    city_name: str
    city_lat: float
    city_lon: float
    start_date: date
    end_date: date
    version: int


@dataclass(frozen=True, slots=True)
class TripListRow:
    id: UUID
    title: str
    city_name: str
    start_date: date
    end_date: date
    version: int
    role: str


def _trip_row(row: tuple[Any, ...]) -> TripRow:
    return TripRow(
        id=row[0],
        owner_id=row[1],
        title=row[2],
        city_name=row[3],
        city_lat=float(row[4]),
        city_lon=float(row[5]),
        start_date=row[6],
        end_date=row[7],
        version=int(row[8]),
    )


def _trip_list_row(row: tuple[Any, ...]) -> TripListRow:
    return TripListRow(
        id=row[0],
        title=row[1],
        city_name=row[2],
        start_date=row[3],
        end_date=row[4],
        version=int(row[5]),
        role=row[6],
    )


def count_owned_trips(conn: Connection[Any], owner_id: UUID) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM trips WHERE owner_id = %s",
        (owner_id,),
    ).fetchone()
    return 0 if row is None else int(row[0])


def lock_owner(conn: Connection[Any], owner_id: UUID) -> None:
    """Сериализует создание поездок одного владельца, исключая гонку лимита 50 (БП-8)."""
    conn.execute("SELECT id FROM users WHERE id = %s FOR UPDATE", (owner_id,))


def insert_trip(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    owner_id: UUID,
    title: str,
    city_name: str,
    city_lat: float,
    city_lon: float,
    start_date: date,
    end_date: date,
) -> None:
    conn.execute(
        "INSERT INTO trips "
        "(id, owner_id, title, city_name, city_lat, city_lon, start_date, end_date, version) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1)",
        (trip_id, owner_id, title, city_name, city_lat, city_lon, start_date, end_date),
    )


def insert_trip_member(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    user_id: UUID,
    role: str,
) -> None:
    conn.execute(
        "INSERT INTO trip_members (trip_id, user_id, role) VALUES (%s, %s, %s)",
        (trip_id, user_id, role),
    )


def get_trip(conn: Connection[Any], trip_id: UUID) -> TripRow | None:
    row = conn.execute(
        "SELECT id, owner_id, title, city_name, city_lat, city_lon, "
        "start_date, end_date, version FROM trips WHERE id = %s",
        (trip_id,),
    ).fetchone()
    return None if row is None else _trip_row(row)


def get_member_role(conn: Connection[Any], trip_id: UUID, user_id: UUID) -> str | None:
    row = conn.execute(
        "SELECT role FROM trip_members WHERE trip_id = %s AND user_id = %s",
        (trip_id, user_id),
    ).fetchone()
    return None if row is None else cast(str, row[0])


def _search_pattern(query: str) -> str:
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def list_trips_for_user(
    conn: Connection[Any],
    user_id: UUID,
    *,
    query: str,
    limit: int,
    offset: int,
) -> list[TripListRow]:
    rows = conn.execute(
        "SELECT t.id, t.title, t.city_name, t.start_date, t.end_date, t.version, m.role "
        "FROM trips t JOIN trip_members m ON m.trip_id = t.id "
        "WHERE m.user_id = %s AND (%s = '' OR t.title ILIKE %s ESCAPE '\\') "
        "ORDER BY t.start_date DESC, t.id ASC "
        "LIMIT %s OFFSET %s",
        (user_id, query, _search_pattern(query), limit, offset),
    ).fetchall()
    return [_trip_list_row(row) for row in rows]


def count_trips_for_user(conn: Connection[Any], user_id: UUID, *, query: str) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM trips t JOIN trip_members m ON m.trip_id = t.id "
        "WHERE m.user_id = %s AND (%s = '' OR t.title ILIKE %s ESCAPE '\\')",
        (user_id, query, _search_pattern(query)),
    ).fetchone()
    return 0 if row is None else int(row[0])


def list_members_for_trips(
    conn: Connection[Any], trip_ids: list[UUID]
) -> dict[UUID, tuple[list[str], str | None]]:
    if not trip_ids:
        return {}
    rows = conn.execute(
        "SELECT m.trip_id, u.login, m.role "
        "FROM trip_members m JOIN users u ON u.id = m.user_id "
        "WHERE m.trip_id = ANY(%s) ORDER BY m.joined_at ASC",
        (trip_ids,),
    ).fetchall()
    result: dict[UUID, tuple[list[str], str | None]] = {}
    for row in rows:
        trip_id: UUID = row[0]
        login = str(row[1])
        role = str(row[2])
        logins, owner = result.get(trip_id, ([], None))
        logins.append(login)
        if role == "owner":
            owner = login
        result[trip_id] = (logins, owner)
    return result


def rename_trip(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    title: str,
    expected_version: int,
) -> int | None:
    row = conn.execute(
        "UPDATE trips SET title = %s, version = version + 1 "
        "WHERE id = %s AND version = %s RETURNING version",
        (title, trip_id, expected_version),
    ).fetchone()
    return None if row is None else int(row[0])


def delete_trip(conn: Connection[Any], trip_id: UUID) -> None:
    """Каскадное удаление поездки в порядке из docs/data-model.md §2 (ФТ-17, БП-9)."""
    conn.execute("DELETE FROM activities WHERE trip_id = %s", (trip_id,))
    conn.execute("DELETE FROM trip_day_states WHERE trip_id = %s", (trip_id,))
    conn.execute("DELETE FROM places WHERE trip_id = %s", (trip_id,))
    conn.execute("DELETE FROM idempotency_keys WHERE trip_id = %s", (trip_id,))
    conn.execute("DELETE FROM trip_invites WHERE trip_id = %s", (trip_id,))
    conn.execute("DELETE FROM trip_members WHERE trip_id = %s", (trip_id,))
    conn.execute("DELETE FROM trips WHERE id = %s", (trip_id,))
