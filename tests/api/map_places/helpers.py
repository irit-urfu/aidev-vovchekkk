"""Вспомогательные функции API-тестов модуля `map_places`."""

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
    used_place_id: UUID
    unused_place_id: UUID


def auth_cookies(session_token: str, csrf_token: str) -> dict[str, str]:
    return {SESSION_COOKIE: session_token, CSRF_COOKIE: csrf_token}


def csrf_headers(csrf_token: str) -> dict[str, str]:
    return {
        "Origin": ORIGIN,
        CSRF_HEADER: csrf_token,
        "Content-Type": "application/json",
    }


def create_day_state(
    conn: Connection[Any], *, trip_id: UUID, day_date: date, day_version: int = 1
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
    sort_order: int = 1,
) -> UUID:
    activity_id = uuid4()
    conn.execute(
        "INSERT INTO activities (id, trip_id, day_date, place_id, sort_order) "
        "VALUES (%s, %s, %s, %s, %s)",
        (activity_id, trip_id, day_date, place_id, sort_order),
    )
    return activity_id
