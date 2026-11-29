"""SQL-запросы модуля `auth` (заглушка красного коммита T-002)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from psycopg import Connection


@dataclass(frozen=True, slots=True)
class UserRow:
    id: UUID
    login: str
    email: str
    password_hash: str


def find_user_by_login(conn: Connection[Any], login: str) -> UserRow | None:
    raise NotImplementedError("Поиск пользователя по логину ещё не реализован")


def find_user_by_email(conn: Connection[Any], email: str) -> UserRow | None:
    raise NotImplementedError("Поиск пользователя по email ещё не реализован")


def get_user_by_id(conn: Connection[Any], user_id: UUID) -> UserRow | None:
    raise NotImplementedError("Чтение пользователя по id ещё не реализовано")


def insert_user(
    conn: Connection[Any],
    *,
    user_id: UUID,
    login: str,
    email: str,
    password_hash: str,
) -> None:
    raise NotImplementedError("Создание пользователя ещё не реализовано")


def insert_session(
    conn: Connection[Any],
    *,
    session_id: UUID,
    user_id: UUID,
    token_hash: str,
    expires_at: Any,
) -> None:
    raise NotImplementedError("Создание сессии ещё не реализовано")


def delete_session(conn: Connection[Any], token_hash: str) -> None:
    raise NotImplementedError("Удаление сессии ещё не реализовано")


def purge_expired_sessions(conn: Connection[Any]) -> int:
    raise NotImplementedError("Очистка сессий ещё не реализована")


def ping_database(conn: Connection[Any]) -> None:
    raise NotImplementedError("Проверка БД ещё не реализована")
