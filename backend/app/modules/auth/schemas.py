"""Pydantic-схемы модуля `auth` (заглушка красного коммита T-002)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


def _not_implemented() -> None:
    raise NotImplementedError("Валидация модуля auth ещё не реализована")


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(_StrictRequest):
    email: str
    login: str
    password: str

    @field_validator("email")
    @classmethod
    def _validate_email(cls, _: str) -> str:
        _not_implemented()
        return ""

    @field_validator("login")
    @classmethod
    def _validate_login(cls, _: str) -> str:
        _not_implemented()
        return ""

    @model_validator(mode="after")
    def _validate_password(self) -> RegisterRequest:
        _not_implemented()
        return self


class LoginRequest(_StrictRequest):
    login: str
    password: str


class UserResponse(BaseModel):
    id: str
    login: str
    email: str
