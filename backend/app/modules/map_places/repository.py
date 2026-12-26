"""Параметризованные SQL-запросы модуля `map_places` (НФТ-7)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from psycopg import Connection


@dataclass(frozen=True, slots=True)
class CityRow:
    city_lat: float
    city_lon: float


@dataclass(frozen=True, slots=True)
class PlaceRow:
    id: UUID
    origin: str
    name: str
    lat: float
    lon: float
    address: str | None
    is_outside_city: bool
    is_used: bool


def _place_row(row: tuple[Any, ...]) -> PlaceRow:
    return PlaceRow(
        id=row[0],
        origin=str(row[1]),
        name=str(row[2]),
        lat=float(row[3]),
        lon=float(row[4]),
        address=row[5],
        is_outside_city=bool(row[6]),
        is_used=bool(row[7]),
    )


def get_trip_city(conn: Connection[Any], trip_id: UUID) -> CityRow | None:
    row = conn.execute(
        "SELECT city_lat, city_lon FROM trips WHERE id = %s",
        (trip_id,),
    ).fetchone()
    if row is None:
        return None
    return CityRow(city_lat=float(row[0]), city_lon=float(row[1]))


def count_custom_places(conn: Connection[Any], trip_id: UUID) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM places WHERE trip_id = %s AND origin = 'custom'",
        (trip_id,),
    ).fetchone()
    return 0 if row is None else int(row[0])


def _search_pattern(query: str) -> str:
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def list_places(
    conn: Connection[Any], trip_id: UUID, *, query: str = ""
) -> list[PlaceRow]:
    rows = conn.execute(
        "SELECT p.id, p.origin, p.name, p.lat, p.lon, p.address, p.is_outside_city, "
        "EXISTS(SELECT 1 FROM activities a WHERE a.place_id = p.id) AS is_used "
        "FROM places p "
        "WHERE p.trip_id = %s AND (%s = '' OR p.name ILIKE %s ESCAPE '\\') "
        "ORDER BY p.created_at ASC",
        (trip_id, query, _search_pattern(query)),
    ).fetchall()
    return [_place_row(row) for row in rows]


def get_place(conn: Connection[Any], trip_id: UUID, place_id: UUID) -> PlaceRow | None:
    row = conn.execute(
        "SELECT p.id, p.origin, p.name, p.lat, p.lon, p.address, p.is_outside_city, "
        "EXISTS(SELECT 1 FROM activities a WHERE a.place_id = p.id) AS is_used "
        "FROM places p WHERE p.trip_id = %s AND p.id = %s",
        (trip_id, place_id),
    ).fetchone()
    return None if row is None else _place_row(row)


def insert_custom_place(
    conn: Connection[Any],
    *,
    place_id: UUID,
    trip_id: UUID,
    name: str,
    lat: float,
    lon: float,
    is_outside_city: bool,
) -> None:
    conn.execute(
        "INSERT INTO places (id, trip_id, origin, name, lat, lon, is_outside_city) "
        "VALUES (%s, %s, 'custom', %s, %s, %s, %s)",
        (place_id, trip_id, name, lat, lon, is_outside_city),
    )


def delete_place(conn: Connection[Any], trip_id: UUID, place_id: UUID) -> None:
    conn.execute(
        "DELETE FROM places WHERE trip_id = %s AND id = %s",
        (trip_id, place_id),
    )
