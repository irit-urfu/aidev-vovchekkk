"""Негативные проверки CSRF (НФТ-5) и общего лимита (НФТ-3).

Добавлены после независимого ревью; существующие тесты красного коммита не изменялись.
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from psycopg import Connection

from tests.api.auth.helpers import (
    CSRF_COOKIE,
    CSRF_HEADER,
    CSRF_TOKEN,
    LOGIN_URL,
    LOGOUT_URL,
    ME_URL,
    ORIGIN,
    REGISTER_URL,
    auth_cookies,
    login,
    register,
    session_token,
)

REGISTER_BODY = {
    "email": "traveler@example.com",
    "login": "traveler_2026",
    "password": "SuperSecretPassword123",
}


def _assert_csrf_forbidden(response: Any) -> None:
    assert response.status_code == 403
    assert response.json()["error"] == "CSRF_FORBIDDEN"
    assert "traceback" not in response.text.lower()


def test_auth_a_09_register_requires_csrf(
    client: TestClient, db_conn: Connection[Any]
) -> None:
    no_header = client.post(
        REGISTER_URL, json=REGISTER_BODY, cookies={CSRF_COOKIE: CSRF_TOKEN}
    )
    _assert_csrf_forbidden(no_header)

    no_cookie = client.post(
        REGISTER_URL, json=REGISTER_BODY, headers={CSRF_HEADER: CSRF_TOKEN}
    )
    _assert_csrf_forbidden(no_cookie)

    mismatched = client.post(
        REGISTER_URL,
        json=REGISTER_BODY,
        headers={CSRF_HEADER: "another-token"},
        cookies={CSRF_COOKIE: CSRF_TOKEN},
    )
    _assert_csrf_forbidden(mismatched)

    evil_origin = client.post(
        REGISTER_URL,
        json=REGISTER_BODY,
        headers={"Origin": "https://evil.example", CSRF_HEADER: CSRF_TOKEN},
        cookies={CSRF_COOKIE: CSRF_TOKEN},
    )
    _assert_csrf_forbidden(evil_origin)

    count = db_conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    assert count == 0


def test_auth_a_10_login_and_logout_require_csrf(client: TestClient) -> None:
    assert register(client).status_code == 201

    login_without_csrf = client.post(
        LOGIN_URL,
        json={"login": "traveler_2026", "password": "SuperSecretPassword123"},
        headers={"Origin": ORIGIN},
    )
    _assert_csrf_forbidden(login_without_csrf)

    token = session_token(login(client))
    logout_without_csrf = client.post(
        LOGOUT_URL, headers={"Origin": ORIGIN}, cookies=auth_cookies(token)
    )
    _assert_csrf_forbidden(logout_without_csrf)

    still_active = client.get(ME_URL, cookies=auth_cookies(token))
    assert still_active.status_code == 200


def test_auth_a_11_global_rate_limit(client: TestClient) -> None:
    for _ in range(120):
        response = client.get(ME_URL)
        assert response.status_code == 401

    limited = client.get(ME_URL)
    assert limited.status_code == 429
    assert limited.json()["error"] == "RATE_LIMITED"
    assert int(limited.headers["Retry-After"]) > 0
