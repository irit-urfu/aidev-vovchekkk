"""Вспомогательные функции и фикстуры API-тестов модуля `trips`."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID, uuid4

from psycopg import Connection
from psycopg.types.json import Jsonb

from tests.helpers.db import create_session, create_user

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


def auth_cookies(session_token: str, csrf_token: str) -> dict[str, str]:
    return {SESSION_COOKIE: session_token, CSRF_COOKIE: csrf_token}


def csrf_headers(csrf_token: str) -> dict[str, str]:
    return {
        "Origin": ORIGIN,
        CSRF_HEADER: csrf_token,
        "Content-Type": "application/json",
    }


def create_user_with_session(
    conn: Connection[Any],
    *,
    login: str,
    email: str,
    token: str,
) -> UUID:
    user_id = create_user(conn, login=login, email=email)
    create_session(conn, user_id=user_id, token=token)
    return user_id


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


def create_trip_invite(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    inviter_id: UUID,
    invitee_id: UUID,
    status: str = "pending",
) -> UUID:
    invite_id = uuid4()
    conn.execute(
        "INSERT INTO trip_invites (id, trip_id, inviter_id, invitee_id, status, expires_at) "
        "VALUES (%s, %s, %s, %s, %s, NOW() + INTERVAL '30 days')",
        (invite_id, trip_id, inviter_id, invitee_id, status),
    )
    return invite_id


def create_idempotency_key(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    user_id: UUID,
    idempotency_key: str = "cascade-key",
) -> None:
    conn.execute(
        "INSERT INTO idempotency_keys "
        "(trip_id, user_id, idempotency_key, request_hash, status_code, response_body, expires_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, NOW() + INTERVAL '24 hours')",
        (trip_id, user_id, idempotency_key, "0" * 64, 201, Jsonb({})),
    )


def trip_child_counts(conn: Connection[Any], trip_id: UUID) -> dict[str, int]:
    def _count(sql: str) -> int:
        row = conn.execute(sql, (trip_id,)).fetchone()
        return 0 if row is None else int(row[0])

    return {
        "trips": _count("SELECT COUNT(*) FROM trips WHERE id = %s"),
        "members": _count("SELECT COUNT(*) FROM trip_members WHERE trip_id = %s"),
        "places": _count("SELECT COUNT(*) FROM places WHERE trip_id = %s"),
        "days": _count("SELECT COUNT(*) FROM trip_day_states WHERE trip_id = %s"),
        "activities": _count("SELECT COUNT(*) FROM activities WHERE trip_id = %s"),
        "invites": _count("SELECT COUNT(*) FROM trip_invites WHERE trip_id = %s"),
        "idempotency": _count("SELECT COUNT(*) FROM idempotency_keys WHERE trip_id = %s"),
    }
