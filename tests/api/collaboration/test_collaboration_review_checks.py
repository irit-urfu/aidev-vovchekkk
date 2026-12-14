"""Дополнительные проверки кодов ошибок и целостности БД для модуля `collaboration` (п. 9.9 ревью)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient
from psycopg import Connection

from tests.api.collaboration.helpers import (
    SeedData,
    auth_cookies,
    count_pending,
    create_invite,
    csrf_headers,
    invite_status,
)


def _member_role(conn: Connection[Any], trip_id: UUID, user_id: UUID) -> str | None:
    row = conn.execute(
        "SELECT role FROM trip_members WHERE trip_id = %s AND user_id = %s",
        (trip_id, user_id),
    ).fetchone()
    return None if row is None else str(row[0])


def test_create_invite_self_forbidden_checks_code_and_db(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    resp = client.post(
        f"/api/v1/trips/{seed.trip_id}/invites",
        json={"login": "vovchekkk"},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 400
    assert resp.json()["error"] == "VALIDATION_FAILED"
    assert count_pending(db_conn, seed.trip_id) == 0


def test_accept_invite_wrong_user_checks_code_and_db(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    invite_id = create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.invitee_id,
    )
    resp = client.post(
        f"/api/v1/invites/{invite_id}/accept",
        cookies=auth_cookies(seed.outsider_token, seed.outsider_csrf),
        headers=csrf_headers(seed.outsider_csrf),
    )
    assert resp.status_code == 403
    assert resp.json()["error"] == "FORBIDDEN"
    assert invite_status(db_conn, invite_id) == "pending"
    assert _member_role(db_conn, seed.trip_id, seed.outsider_id) is None


def test_remove_member_self_forbidden_checks_code_and_db(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    resp = client.delete(
        f"/api/v1/trips/{seed.trip_id}/members/{seed.owner_id}",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 400
    assert resp.json()["error"] == "VALIDATION_FAILED"
    assert _member_role(db_conn, seed.trip_id, seed.owner_id) == "owner"


def test_leave_trip_owner_forbidden_checks_code_and_db(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    resp = client.delete(
        f"/api/v1/trips/{seed.trip_id}/members/me",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 400
    assert resp.json()["error"] == "OWNER_CANNOT_LEAVE"
    assert _member_role(db_conn, seed.trip_id, seed.owner_id) == "owner"
