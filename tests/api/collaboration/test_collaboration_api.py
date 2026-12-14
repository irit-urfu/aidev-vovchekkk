"""Приёмочные API-тесты модуля `collaboration` (ФТ-18..ФТ-27, срез T-004)."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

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
from tests.helpers.db import create_trip, create_user


def _invite(
    client: TestClient,
    seed: SeedData,
    login: str,
    *,
    token: str | None = None,
    csrf: str | None = None,
) -> Any:
    return client.post(
        f"/api/v1/trips/{seed.trip_id}/invites",
        json={"login": login},
        cookies=auth_cookies(token or seed.owner_token, csrf or seed.owner_csrf),
        headers=csrf_headers(csrf or seed.owner_csrf),
    )


def test_create_invite_success(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    resp = _invite(client, seed, "petya")
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "pending"
    assert body["inviteeLogin"] == "petya"
    assert body["tripId"] == str(seed.trip_id)
    assert count_pending(db_conn, seed.trip_id) == 1


def test_create_invite_unknown_login(client: TestClient, seed: SeedData) -> None:
    resp = _invite(client, seed, "ghost")
    assert resp.status_code == 404
    assert resp.json()["error"] == "USER_NOT_FOUND"


def test_create_invite_self_forbidden(client: TestClient, seed: SeedData) -> None:
    resp = _invite(client, seed, "vovchekkk")
    assert resp.status_code == 400


def test_create_invite_existing_member(client: TestClient, seed: SeedData) -> None:
    resp = _invite(client, seed, "masha")
    assert resp.status_code == 409
    assert resp.json()["error"] == "ALREADY_MEMBER_OR_PENDING"


def test_create_invite_pending_duplicate(client: TestClient, seed: SeedData) -> None:
    assert _invite(client, seed, "petya").status_code == 201
    resp = _invite(client, seed, "petya")
    assert resp.status_code == 409
    assert resp.json()["error"] == "ALREADY_MEMBER_OR_PENDING"


def test_create_invite_capacity_exceeded(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    # owner + editor (2) + 18 pending (другому пользователю) = 20 -> лимит исчерпан.
    bulk_id = create_user(db_conn, login="bulk_user", email="bulk@example.com")
    for _ in range(18):
        create_invite(
            db_conn,
            trip_id=seed.trip_id,
            inviter_id=seed.owner_id,
            invitee_id=bulk_id,
        )
    resp = _invite(client, seed, "petya")
    assert resp.status_code == 409
    assert resp.json()["error"] == "MEMBER_LIMIT_EXCEEDED"


def test_create_invite_requires_owner(client: TestClient, seed: SeedData) -> None:
    resp = _invite(
        client,
        seed,
        "petya",
        token=seed.editor_token,
        csrf=seed.editor_csrf,
    )
    assert resp.status_code == 403


def test_create_invite_rate_limit(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    """21-е приглашение за сутки от владельца отклоняется с 429 (НФТ-3)."""
    trip_ids = [create_trip(db_conn, owner_id=seed.owner_id) for _ in range(21)]
    statuses = []
    for trip_id in trip_ids:
        resp = client.post(
            f"/api/v1/trips/{trip_id}/invites",
            json={"login": "petya"},
            cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
            headers=csrf_headers(seed.owner_csrf),
        )
        statuses.append(resp.status_code)
    assert statuses[:20] == [201] * 20
    assert statuses[20] == 429


def test_list_members_owner(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.invitee_id,
    )
    resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/members",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert {m["login"] for m in body["members"]} == {"vovchekkk", "masha"}
    assert body["invites"] is not None
    assert body["invites"][0]["inviteeLogin"] == "petya"


def test_list_members_editor_hides_invites(client: TestClient, seed: SeedData) -> None:
    resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/members",
        cookies=auth_cookies(seed.editor_token, seed.editor_csrf),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert {m["login"] for m in body["members"]} == {"vovchekkk", "masha"}
    assert body["invites"] is None


def test_list_members_outsider_forbidden(client: TestClient, seed: SeedData) -> None:
    resp = client.get(
        f"/api/v1/trips/{seed.trip_id}/members",
        cookies=auth_cookies(seed.outsider_token, seed.outsider_csrf),
    )
    assert resp.status_code == 403


def test_list_incoming_invites(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.invitee_id,
    )
    resp = client.get(
        "/api/v1/invites",
        cookies=auth_cookies(seed.invitee_token, seed.invitee_csrf),
    )
    assert resp.status_code == 200, resp.text
    items = resp.json()["items"]
    assert len(items) == 1
    item = items[0]
    assert item["tripId"] == str(seed.trip_id)
    assert item["tripTitle"] == "Выходные в Риме"
    assert item["city"] == "Rome, Italy"
    assert item["startDate"] == "2026-05-15"
    assert item["endDate"] == "2026-05-18"
    assert item["ownerLogin"] == "vovchekkk"

    # Посторонний пользователь не видит чужих приглашений.
    other = client.get(
        "/api/v1/invites",
        cookies=auth_cookies(seed.outsider_token, seed.outsider_csrf),
    )
    assert other.json()["items"] == []


def test_list_incoming_invites_unauthorized(client: TestClient, seed: SeedData) -> None:
    assert client.get("/api/v1/invites").status_code == 401


def test_accept_invite_success(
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
        cookies=auth_cookies(seed.invitee_token, seed.invitee_csrf),
        headers=csrf_headers(seed.invitee_csrf),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "accepted"
    assert invite_status(db_conn, invite_id) == "accepted"
    # Принятый участник получает доступ к поездке.
    access = client.get(
        f"/api/v1/trips/{seed.trip_id}",
        cookies=auth_cookies(seed.invitee_token, seed.invitee_csrf),
    )
    assert access.status_code == 200
    assert access.json()["role"] == "editor"


def test_accept_invite_wrong_user(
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


def test_accept_invite_not_pending(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    invite_id = create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.invitee_id,
        status="revoked",
    )
    resp = client.post(
        f"/api/v1/invites/{invite_id}/accept",
        cookies=auth_cookies(seed.invitee_token, seed.invitee_csrf),
        headers=csrf_headers(seed.invitee_csrf),
    )
    assert resp.status_code == 409
    assert resp.json()["error"] == "INVITE_NOT_PENDING"


def test_reject_invite(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    invite_id = create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.invitee_id,
    )
    resp = client.post(
        f"/api/v1/invites/{invite_id}/reject",
        cookies=auth_cookies(seed.invitee_token, seed.invitee_csrf),
        headers=csrf_headers(seed.invitee_csrf),
    )
    assert resp.status_code == 200
    assert invite_status(db_conn, invite_id) == "rejected"


def test_revoke_invite(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    invite_id = create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.invitee_id,
    )
    # Редактор не может отозвать приглашение.
    denied = client.post(
        f"/api/v1/invites/{invite_id}/revoke",
        cookies=auth_cookies(seed.editor_token, seed.editor_csrf),
        headers=csrf_headers(seed.editor_csrf),
    )
    assert denied.status_code == 403

    ok = client.post(
        f"/api/v1/invites/{invite_id}/revoke",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert ok.status_code == 200
    assert invite_status(db_conn, invite_id) == "revoked"


def test_remove_member(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.editor_id,
        status="accepted",
    )
    resp = client.delete(
        f"/api/v1/trips/{seed.trip_id}/members/{seed.editor_id}",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 204, resp.text
    # Исключённый участник немедленно теряет доступ.
    access = client.get(
        f"/api/v1/trips/{seed.trip_id}",
        cookies=auth_cookies(seed.editor_token, seed.editor_csrf),
    )
    assert access.status_code == 403
    # Связанное приглашение переведено в revoked.
    row = db_conn.execute(
        "SELECT status FROM trip_invites WHERE trip_id = %s AND invitee_id = %s",
        (seed.trip_id, seed.editor_id),
    ).fetchone()
    assert row is not None and row[0] == "revoked"


def test_remove_member_self_forbidden(client: TestClient, seed: SeedData) -> None:
    resp = client.delete(
        f"/api/v1/trips/{seed.trip_id}/members/{seed.owner_id}",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 400


def test_remove_member_not_found(client: TestClient, seed: SeedData) -> None:
    resp = client.delete(
        f"/api/v1/trips/{seed.trip_id}/members/{uuid4()}",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 404


def test_leave_trip(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.editor_id,
        status="accepted",
    )
    resp = client.delete(
        f"/api/v1/trips/{seed.trip_id}/members/me",
        cookies=auth_cookies(seed.editor_token, seed.editor_csrf),
        headers=csrf_headers(seed.editor_csrf),
    )
    assert resp.status_code == 204, resp.text
    access = client.get(
        f"/api/v1/trips/{seed.trip_id}",
        cookies=auth_cookies(seed.editor_token, seed.editor_csrf),
    )
    assert access.status_code == 403


def test_leave_trip_owner_forbidden(client: TestClient, seed: SeedData) -> None:
    resp = client.delete(
        f"/api/v1/trips/{seed.trip_id}/members/me",
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert resp.status_code == 400


def test_expired_invite_not_listed_and_not_accepted(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    invite_id = create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.invitee_id,
        expires_in_days=-1,
    )
    listed = client.get(
        "/api/v1/invites",
        cookies=auth_cookies(seed.invitee_token, seed.invitee_csrf),
    )
    assert listed.json()["items"] == []
    accepted = client.post(
        f"/api/v1/invites/{invite_id}/accept",
        cookies=auth_cookies(seed.invitee_token, seed.invitee_csrf),
        headers=csrf_headers(seed.invitee_csrf),
    )
    assert accepted.status_code == 409
    assert accepted.json()["error"] == "INVITE_NOT_PENDING"


def test_security_guards(client: TestClient, seed: SeedData) -> None:
    # Без сессии.
    assert client.get(f"/api/v1/trips/{seed.trip_id}/members").status_code == 401
    # Без CSRF-токена.
    no_csrf = client.post(
        f"/api/v1/trips/{seed.trip_id}/invites",
        json={"login": "petya"},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"] == "CSRF_FORBIDDEN"
    # Неизвестное поле.
    extra = client.post(
        f"/api/v1/trips/{seed.trip_id}/invites",
        json={"login": "petya", "extra": 1},
        cookies=auth_cookies(seed.owner_token, seed.owner_csrf),
        headers=csrf_headers(seed.owner_csrf),
    )
    assert extra.status_code == 400
    # IDOR: посторонний не видит состав поездки.
    idor = client.get(
        f"/api/v1/trips/{seed.trip_id}/members",
        cookies=auth_cookies(seed.outsider_token, seed.outsider_csrf),
    )
    assert idor.status_code == 403


def test_reinvite_after_revoke_creates_new_record(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    old_id = create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.invitee_id,
        status="revoked",
    )
    resp = _invite(client, seed, "petya")
    assert resp.status_code == 201, resp.text
    # Старая запись сохранена для аудита, создана новая.
    assert invite_status(db_conn, old_id) == "revoked"
    assert count_pending(db_conn, seed.trip_id) == 1
    assert resp.json()["id"] != str(old_id)


def test_invite_login_is_case_insensitive(client: TestClient, seed: SeedData) -> None:
    resp = _invite(client, seed, "PETYA")
    assert resp.status_code == 201, resp.text
    assert resp.json()["inviteeLogin"] == "petya"


def test_list_incoming_invites_includes_expires_at(
    client: TestClient, seed: SeedData, db_conn: Connection[Any]
) -> None:
    create_invite(
        db_conn,
        trip_id=seed.trip_id,
        inviter_id=seed.owner_id,
        invitee_id=seed.invitee_id,
    )
    resp = client.get(
        "/api/v1/invites",
        cookies=auth_cookies(seed.invitee_token, seed.invitee_csrf),
    )
    assert resp.status_code == 200, resp.text
    items = resp.json()["items"]
    assert len(items) == 1
    assert isinstance(items[0]["expiresAt"], str) and items[0]["expiresAt"]
