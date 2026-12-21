from __future__ import annotations

import hashlib
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg import Connection

DEFAULT_TEST_DATABASE_URL = "postgresql://postgres@localhost:5432/tripflow_test"
TEST_TABLES = (
    "idempotency_keys",
    "activities",
    "trip_day_states",
    "places",
    "trip_invites",
    "trip_members",
    "trips",
    "sessions",
    "users",
)


def test_database_url() -> str:
    return os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)


def connect() -> Connection[Any]:
    return psycopg.connect(test_database_url(), autocommit=True)


def truncate_all(conn: Connection[Any]) -> None:
    conn.execute(
        "TRUNCATE TABLE idempotency_keys, activities, trip_day_states, places, "
        "trip_invites, trip_members, trips, sessions, users RESTART IDENTITY CASCADE"
    )


def create_user(
    conn: Connection[Any],
    *,
    login: str,
    email: str,
    password_hash: str = "argon2id-test-hash",
) -> UUID:
    user_id = uuid4()
    conn.execute(
        "INSERT INTO users (id, login, email, password_hash) VALUES (%s, %s, %s, %s)",
        (user_id, login, email, password_hash),
    )
    return user_id


def create_session(
    conn: Connection[Any],
    *,
    user_id: UUID,
    token: str,
    expires_at: datetime | None = None,
) -> UUID:
    session_id = uuid4()
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    expires = expires_at or datetime.now(timezone.utc) + timedelta(days=7)
    conn.execute(
        "INSERT INTO sessions (id, user_id, token_hash, expires_at) VALUES (%s, %s, %s, %s)",
        (session_id, user_id, token_hash, expires),
    )
    return session_id


def create_trip(
    conn: Connection[Any],
    *,
    owner_id: UUID,
    title: str = "Выходные в Риме",
    city_name: str = "Rome, Italy",
    city_lat: float = 41.8902,
    city_lon: float = 12.4922,
    start_date: date = date(2026, 5, 15),
    end_date: date = date(2026, 5, 18),
) -> UUID:
    trip_id = uuid4()
    conn.execute(
        "INSERT INTO trips (id, owner_id, title, city_name, city_lat, city_lon, start_date, end_date) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        (trip_id, owner_id, title, city_name, city_lat, city_lon, start_date, end_date),
    )
    create_trip_member(conn, trip_id=trip_id, user_id=owner_id, role="owner")
    return trip_id


def create_trip_member(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    user_id: UUID,
    role: str = "editor",
) -> None:
    conn.execute(
        "INSERT INTO trip_members (trip_id, user_id, role) VALUES (%s, %s, %s)",
        (trip_id, user_id, role),
    )


def create_place(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    name: str = "Колизей",
    origin: str = "poi",
    osm_id: str | None = None,
    lat: float = 41.8902,
    lon: float = 12.4922,
    address: str | None = "Рим, Piazza del Colosseo, 1",
    is_outside_city: bool = False,
) -> UUID:
    place_id = uuid4()
    resolved_osm_id = (osm_id or f"node/{place_id.int}") if origin == "poi" else None
    conn.execute(
        "INSERT INTO places "
        "(id, trip_id, origin, osm_id, name, lat, lon, address, is_outside_city) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            place_id,
            trip_id,
            origin,
            resolved_osm_id,
            name,
            lat,
            lon,
            address,
            is_outside_city,
        ),
    )
    return place_id
