from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

ORIGIN = "http://localhost:8000"
SESSION_COOKIE = "__Host-tf_sid"
CSRF_COOKIE = "tf_csrf"
CSRF_HEADER = "X-CSRF-Token"
CSRF_TOKEN = "csrf-token-auth-tests-0000000000000001"
PASSWORD = "SuperSecretPassword123"

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/me"


def csrf_headers() -> dict[str, str]:
    return {
        "Origin": ORIGIN,
        CSRF_HEADER: CSRF_TOKEN,
        "Content-Type": "application/json",
    }


def guest_cookies() -> dict[str, str]:
    return {CSRF_COOKIE: CSRF_TOKEN}


def auth_cookies(session_token: str) -> dict[str, str]:
    return {SESSION_COOKIE: session_token, CSRF_COOKIE: CSRF_TOKEN}


def register(
    client: TestClient,
    *,
    email: str = "traveler@example.com",
    login: str = "traveler_2026",
    password: str = PASSWORD,
) -> Any:
    return client.post(
        REGISTER_URL,
        json={"email": email, "login": login, "password": password},
        headers=csrf_headers(),
        cookies=guest_cookies(),
    )


def login(
    client: TestClient,
    *,
    login_name: str = "traveler_2026",
    password: str = PASSWORD,
) -> Any:
    return client.post(
        LOGIN_URL,
        json={"login": login_name, "password": password},
        headers=csrf_headers(),
        cookies=guest_cookies(),
    )


def session_token(response: Any) -> str:
    for header in response.headers.get_list("set-cookie"):
        if header.startswith(f"{SESSION_COOKIE}="):
            return header.split(";", 1)[0].split("=", 1)[1]
    raise AssertionError("В ответе отсутствует Set-Cookie __Host-tf_sid")
