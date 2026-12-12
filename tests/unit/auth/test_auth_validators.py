from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.app.modules.auth.schemas import RegisterRequest

VALID_PASSWORD = "SuperSecretPassword123"


def _register(**overrides: object) -> RegisterRequest:
    data: dict[str, object] = {
        "email": "traveler@example.com",
        "login": "traveler_2026",
        "password": VALID_PASSWORD,
    }
    data.update(overrides)
    return RegisterRequest(**data)


# AUTH-U-01 (ФТ-2): валидация и нормализация email.
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("User@Example.COM ", "user@example.com"),
        ("  Traveler@Example.Com  ", "traveler@example.com"),
        ("a" * 64 + "@example.com", "a" * 64 + "@example.com"),
    ],
)
def test_auth_u_01_email_normalized_and_valid(raw: str, expected: str) -> None:
    assert _register(email=raw).email == expected


def test_auth_u_01_email_254_bytes_is_valid() -> None:
    local = "a" * 64
    domain = "d" * 185 + ".com"
    email = f"{local}@{domain}"
    assert len(email.encode("utf-8")) == 254
    assert _register(email=email).email == email


@pytest.mark.parametrize(
    "email",
    [
        "plainaddress",
        "@missinglocal.com",
        "a" * 65 + "@example.com",
        "a" * 64 + "@" + "d" * 186 + ".com",  # 255 байт
    ],
)
def test_auth_u_01_email_invalid(email: str) -> None:
    with pytest.raises(ValidationError):
        _register(email=email)


# AUTH-U-02 (ФТ-3): валидация логина.
@pytest.mark.parametrize("login", ["alex_99", "abc", "a" * 30])
def test_auth_u_02_login_valid(login: str) -> None:
    assert _register(login=login).login == login


@pytest.mark.parametrize("login", ["ab", "a" * 31, "alex-99", "alex.99", "алекс_99"])
def test_auth_u_02_login_invalid(login: str) -> None:
    with pytest.raises(ValidationError):
        _register(login=login)


# AUTH-U-03 (ФТ-4): валидация пароля.
@pytest.mark.parametrize(
    "password",
    [
        "P" * 12,
        "P" * 128,
        "ПарольСЭмодзи🚀2026!",
        " Пароль 1234 ",
    ],
)
def test_auth_u_03_password_valid(password: str) -> None:
    assert _register(password=password).password == password


@pytest.mark.parametrize("password", ["P" * 11, "P" * 129])
def test_auth_u_03_password_length_invalid(password: str) -> None:
    with pytest.raises(ValidationError):
        _register(password=password)


def test_auth_u_03_password_equal_login_invalid() -> None:
    with pytest.raises(ValidationError):
        _register(login="alex_99", password="alex_99")
