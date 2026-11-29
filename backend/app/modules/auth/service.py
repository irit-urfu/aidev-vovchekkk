"""Бизнес-логика модуля `auth` (заглушка красного коммита T-002)."""

from __future__ import annotations

from uuid import UUID

from backend.app.modules.auth.schemas import LoginRequest, RegisterRequest, UserResponse
from backend.app.shared.auth import AuthContext


def register(payload: RegisterRequest, client_ip: str) -> UserResponse:
    raise NotImplementedError("Регистрация ещё не реализована")


def login(payload: LoginRequest, client_ip: str) -> tuple[UserResponse, str, str]:
    raise NotImplementedError("Вход ещё не реализован")


def logout(auth: AuthContext) -> None:
    raise NotImplementedError("Выход ещё не реализован")


def get_profile(user_id: UUID) -> UserResponse:
    raise NotImplementedError("Профиль ещё не реализован")


def purge_expired_sessions() -> int:
    raise NotImplementedError("Очистка сессий ещё не реализована")


def ping_database() -> None:
    raise NotImplementedError("Проверка БД ещё не реализована")
