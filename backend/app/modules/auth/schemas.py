"""Pydantic-схемы и валидаторы модуля `auth` (срез T-002)."""

from __future__ import annotations

import re
from typing import Self

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

LOGIN_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,30}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128
MAX_EMAIL_BYTES = 254
MAX_LOCAL_PART_BYTES = 64

EMAIL_MESSAGE = "Некорректный email"
LOGIN_MESSAGE = (
    "Логин должен содержать от 3 до 30 символов: латиница, цифры и подчёркивание"
)
PASSWORD_LENGTH_MESSAGE = "Пароль должен содержать от 12 до 128 символов"
PASSWORD_LOGIN_MESSAGE = "Пароль не должен совпадать с логином"


def normalize_email(value: str) -> str:
    """Обрезает пробелы, приводит к нижнему регистру и проверяет лимиты (ФТ-2)."""
    normalized = value.strip().lower()
    local, separator, domain = normalized.partition("@")
    domain_labels = domain.split(".")
    if (
        not separator
        or not local
        or not domain
        or not EMAIL_PATTERN.fullmatch(normalized)
        or len(normalized.encode("utf-8")) > MAX_EMAIL_BYTES
        or any(not label for label in domain_labels)
    ):
        raise ValueError(EMAIL_MESSAGE)
    try:
        local_bytes = local.encode("ascii")
    except UnicodeEncodeError:
        raise ValueError(EMAIL_MESSAGE) from None
    if len(local_bytes) > MAX_LOCAL_PART_BYTES:
        raise ValueError(EMAIL_MESSAGE)
    return normalized


def validate_login(value: str) -> str:
    """Проверяет логин по шаблону `^[A-Za-z0-9_]{3,30}$` (ФТ-3)."""
    if not LOGIN_PATTERN.fullmatch(value):
        raise ValueError(LOGIN_MESSAGE)
    return value


def validate_password(password: str, login: str) -> str:
    """Проверяет длину пароля и запрет совпадения с логином без нормализации (ФТ-4)."""
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError(PASSWORD_LENGTH_MESSAGE)
    if password == login:
        raise ValueError(PASSWORD_LOGIN_MESSAGE)
    return password


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str
    login: str
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("login")
    @classmethod
    def _login(cls, value: str) -> str:
        return validate_login(value)

    @model_validator(mode="after")
    def _password(self) -> Self:
        validate_password(self.password, self.login)
        return self


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login: str
    password: str


class UserResponse(BaseModel):
    id: str
    login: str
    email: str
