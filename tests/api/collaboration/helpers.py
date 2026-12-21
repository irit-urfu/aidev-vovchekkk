"""Вспомогательные функции API-тестов модуля `collaboration`."""

from __future__ import annotations

from dataclasses import dataclass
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
    invitee_id: UUID
    owner_token: str
    editor_token: str
    outsider_token: str
    invitee_token: str
    owner_csrf: str
    editor_csrf: str
    outsider_csrf: str
    invitee_csrf: str
    trip_id: UUID


def auth_cookies(session_token: str, csrf_token: str) -> dict[str, str]:
    return {SESSION_COOKIE: session_token, CSRF_COOKIE: csrf_token}


def csrf_headers(csrf_token: str) -> dict[str, str]:
    return {
        "Origin": ORIGIN,
        CSRF_HEADER: csrf_token,
        "Content-Type": "application/json",
    }


def create_invite(
    conn: Connection[Any],
    *,
    trip_id: UUID,
    inviter_id: UUID,
    invitee_id: UUID,
    status: str = "pending",
    expires_in_days: int = 30,
) -> UUID:
    invite_id = uuid4()
    conn.execute(
        "INSERT INTO trip_invites "
        "(id, trip_id, inviter_id, invitee_id, status, expires_at) "
        "VALUES (%s, %s, %s, %s, %s, NOW() + (%s || ' days')::interval)",
        (invite_id, trip_id, inviter_id, invitee_id, status, str(expires_in_days)),
    )
    return invite_id


def count_pending(conn: Connection[Any], trip_id: UUID) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM trip_invites WHERE trip_id = %s AND status = 'pending'",
        (trip_id,),
    ).fetchone()
    return 0 if row is None else int(row[0])


def invite_status(conn: Connection[Any], invite_id: UUID) -> str | None:
    row = conn.execute(
        "SELECT status FROM trip_invites WHERE id = %s",
        (invite_id,),
    ).fetchone()
    return None if row is None else str(row[0])
