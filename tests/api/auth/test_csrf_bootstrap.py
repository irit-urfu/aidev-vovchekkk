"""Регрессия дефекта, найденного E2E (`T-009`): выдача cookie `tf_csrf` анонимному гостю.

Без выдачи `tf_csrf` первая мутация анонимного пользователя (регистрация/вход)
из браузера падала с `403 CSRF_FORBIDDEN`, так как cookie ставилась только при
успешном входе. Сервер должен выдавать `tf_csrf` при отсутствии её у клиента.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.api.auth.helpers import CSRF_COOKIE, CSRF_HEADER, ORIGIN, REGISTER_URL


def _issued_csrf(response: object) -> str:
    headers = response.headers.get_list("set-cookie")  # type: ignore[attr-defined]
    for header in headers:
        if header.startswith(f"{CSRF_COOKIE}="):
            return header.split(";", 1)[0].split("=", 1)[1]
    raise AssertionError("Сервер не выдал cookie tf_csrf анонимному клиенту")


def test_anonymous_request_issues_csrf_cookie(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert _issued_csrf(response)


def test_first_registration_succeeds_with_issued_csrf(client: TestClient) -> None:
    token = _issued_csrf(client.get("/health/live"))
    response = client.post(
        REGISTER_URL,
        json={
            "email": "bootstrap@example.com",
            "login": "bootstrap_user",
            "password": "SuperSecretPassword123",
        },
        headers={"Origin": ORIGIN, CSRF_HEADER: token, "Content-Type": "application/json"},
        cookies={CSRF_COOKIE: token},
    )
    assert response.status_code == 201, response.text
