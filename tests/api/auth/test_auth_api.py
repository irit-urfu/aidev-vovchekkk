from __future__ import annotations

import hashlib
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import pytest
from argon2 import PasswordHasher as Argon2PasswordHasher
from fastapi.testclient import TestClient
from psycopg import Connection

from backend.app.modules.auth import service
from tests.api.auth.helpers import (
    CSRF_COOKIE,
    CSRF_HEADER,
    LOGOUT_URL,
    ME_URL,
    PASSWORD,
    SESSION_COOKIE,
    auth_cookies,
    csrf_headers,
    login,
    register,
    session_token,
)
from tests.helpers.db import create_session, create_user


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# AUTH-A-01 [Приёмочный] (ФТ-1, НФТ-1): регистрация без автологина.
def test_auth_a_01_register_creates_user_without_autologin(
    client: TestClient, db_conn: Connection[Any]
) -> None:
    response = register(client)
    assert response.status_code == 201

    body = response.json()
    assert body["login"] == "traveler_2026"
    assert body["email"] == "traveler@example.com"
    UUID(body["id"])

    row = db_conn.execute(
        "SELECT password_hash FROM users WHERE id = %s", (body["id"],)
    ).fetchone()
    assert row is not None
    digest = row[0]
    assert digest.startswith("$argon2id$v=19$m=19456,t=2,p=1$")
    assert PASSWORD not in digest
    Argon2PasswordHasher().verify(digest, PASSWORD)

    set_cookie = "; ".join(response.headers.get_list("set-cookie")).lower()
    assert SESSION_COOKIE.lower() not in set_cookie


# AUTH-A-02 [Приёмочный] (ФТ-2, ФТ-3): занятые email и логин.
def test_auth_a_02_rejects_duplicate_email_and_login(
    client: TestClient, db_conn: Connection[Any]
) -> None:
    assert register(client).status_code == 201

    duplicate_email = register(
        client, email="TRAVELER@EXAMPLE.COM", login="another_login"
    )
    assert duplicate_email.status_code == 400
    email_body = duplicate_email.json()
    assert email_body["error"] == "VALIDATION_FAILED"
    assert email_body["fields"][0]["field"] == "email"

    duplicate_login = register(
        client, email="other@example.com", login="TRAVELER_2026"
    )
    assert duplicate_login.status_code == 400
    login_body = duplicate_login.json()
    assert login_body["error"] == "VALIDATION_FAILED"
    assert login_body["fields"][0]["field"] == "login"

    count = db_conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    assert count == 1


# AUTH-A-03 [Приёмочный] (ФТ-5): cookie сессии и единая ошибка входа.
def test_auth_a_03_login_sets_cookie_and_uniform_error(client: TestClient) -> None:
    assert register(client).status_code == 201

    response = login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["login"] == "traveler_2026"
    assert body["user"]["email"] == "traveler@example.com"

    set_cookies = response.headers.get_list("set-cookie")
    session_header = next(
        header for header in set_cookies if header.startswith(f"{SESSION_COOKIE}=")
    )
    lowered = session_header.lower()
    assert "httponly" in lowered
    assert "secure" in lowered
    assert "samesite=lax" in lowered
    assert "path=/" in lowered
    assert any(header.startswith(f"{CSRF_COOKIE}=") for header in set_cookies)

    wrong_password = login(client, password="WrongPassword123456")
    unknown_login = login(client, login_name="nobody_here")
    assert wrong_password.status_code == 401
    assert unknown_login.status_code == 401
    assert wrong_password.json()["error"] == "AUTH_INVALID_CREDENTIALS"
    assert unknown_login.json()["error"] == "AUTH_INVALID_CREDENTIALS"
    assert wrong_password.json()["message"] == unknown_login.json()["message"]


# AUTH-A-04 [Приёмочный] (ФТ-6): валидная сессия, 12 часов и 7 суток.
def test_auth_a_04_session_timeouts(
    client: TestClient, db_conn: Connection[Any]
) -> None:
    assert register(client).status_code == 201
    token = session_token(login(client))
    token_hash = _token_hash(token)

    before = db_conn.execute(
        "SELECT last_activity_at FROM sessions WHERE token_hash = %s", (token_hash,)
    ).fetchone()[0]

    valid = client.get(ME_URL, cookies=auth_cookies(token))
    assert valid.status_code == 200

    after = db_conn.execute(
        "SELECT last_activity_at FROM sessions WHERE token_hash = %s", (token_hash,)
    ).fetchone()[0]
    assert after > before

    db_conn.execute(
        "UPDATE sessions SET last_activity_at = NOW() - INTERVAL '12 hours 1 minute' "
        "WHERE token_hash = %s",
        (token_hash,),
    )
    idle = client.get(ME_URL, cookies=auth_cookies(token))
    assert idle.status_code == 401
    assert idle.json()["error"] == "UNAUTHORIZED"

    fresh_token = session_token(login(client))
    db_conn.execute(
        "UPDATE sessions SET expires_at = NOW() - INTERVAL '1 minute' WHERE token_hash = %s",
        (_token_hash(fresh_token),),
    )
    expired = client.get(ME_URL, cookies=auth_cookies(fresh_token))
    assert expired.status_code == 401
    assert expired.json()["error"] == "UNAUTHORIZED"


# AUTH-A-05 [Приёмочный] (ФТ-7): выход и сброс cookie.
def test_auth_a_05_logout_clears_cookie(client: TestClient) -> None:
    assert register(client).status_code == 201
    token = session_token(login(client))

    response = client.post(
        LOGOUT_URL, headers=csrf_headers(), cookies=auth_cookies(token)
    )
    assert response.status_code == 200

    cleared = [
        header
        for header in response.headers.get_list("set-cookie")
        if header.startswith(f"{SESSION_COOKIE}=")
    ]
    assert cleared
    assert "max-age=0" in cleared[0].lower()

    after = client.get(ME_URL, cookies=auth_cookies(token))
    assert after.status_code == 401


# AUTH-A-06 [Приёмочный] (ФТ-8, НФТ-10): профиль строго текущего пользователя.
def test_auth_a_06_profile_isolation(client: TestClient) -> None:
    first = register(client, email="a@test.com", login="user_a")
    second = register(client, email="b@test.com", login="user_b")
    assert first.status_code == 201
    assert second.status_code == 201
    first_id = first.json()["id"]
    second_id = second.json()["id"]

    token = session_token(login(client, login_name="user_a"))
    me = client.get(ME_URL, cookies=auth_cookies(token))
    assert me.status_code == 200
    assert me.json() == {"id": first_id, "login": "user_a", "email": "a@test.com"}
    assert second_id not in me.text


# AUTH-A-07 [Приёмочный] (НФТ-10a): очистка просроченных сессий.
def test_auth_a_07_purge_expired_sessions(db_conn: Connection[Any]) -> None:
    user_id = create_user(db_conn, login="active_user", email="active@example.com")
    active_token = "active-token-00000000000000000000001"
    expired_token = "expired-token-0000000000000000000002"
    idle_token = "idle-token-000000000000000000000003"

    create_session(db_conn, user_id=user_id, token=active_token)
    create_session(
        db_conn,
        user_id=user_id,
        token=expired_token,
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
    )
    create_session(db_conn, user_id=user_id, token=idle_token)
    db_conn.execute(
        "UPDATE sessions SET last_activity_at = NOW() - INTERVAL '13 hours' "
        "WHERE token_hash = %s",
        (_token_hash(idle_token),),
    )

    removed = service.purge_expired_sessions()
    assert removed == 2

    rows = db_conn.execute("SELECT token_hash FROM sessions").fetchall()
    assert [row[0] for row in rows] == [_token_hash(active_token)]


# AUTH-A-08 [Приёмочный] (НФТ-24): пробы работоспособности.
def test_auth_a_08_health_probes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.get("/health/live")
    timings: list[float] = []
    for _ in range(3):
        started = time.perf_counter()
        live = client.get("/health/live")
        timings.append(time.perf_counter() - started)

    assert live.status_code == 200
    assert live.json() == {"status": "ok"}
    assert min(timings) < 0.05

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ok"}

    def _database_down() -> None:
        raise RuntimeError("БД недоступна")

    monkeypatch.setattr(service, "ping_database", _database_down)
    failed = client.get("/health/ready")
    assert failed.status_code == 503
    assert failed.json()["error"] == "SERVICE_UNAVAILABLE"
