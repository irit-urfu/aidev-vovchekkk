"""Параметризованные SQL-запросы модуля `auth` (НФТ-7)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection


@dataclass(frozen=True, slots=True)
class UserRow:
    id: UUID
    login: str
    email: str
    password_hash: str


def _user_row(row: tuple[Any, ...]) -> UserRow:
    return UserRow(
        id=row[0],
        login=row[1],
        email=row[2],
        password_hash=row[3],
    )


def find_user_by_login(conn: Connection[Any], login: str) -> UserRow | None:
    row = conn.execute(
        "SELECT id, login, email, password_hash FROM users "
        "WHERE LOWER(login) = LOWER(%s)",
        (login,),
    ).fetchone()
    return None if row is None else _user_row(row)


def find_user_by_email(conn: Connection[Any], email: str) -> UserRow | None:
    row = conn.execute(
        "SELECT id, login, email, password_hash FROM users "
        "WHERE LOWER(email) = LOWER(%s)",
        (email,),
    ).fetchone()
    return None if row is None else _user_row(row)


def get_user_by_id(conn: Connection[Any], user_id: UUID) -> UserRow | None:
    row = conn.execute(
        "SELECT id, login, email, password_hash FROM users WHERE id = %s",
        (user_id,),
    ).fetchone()
    return None if row is None else _user_row(row)


def insert_user(
    conn: Connection[Any],
    *,
    user_id: UUID,
    login: str,
    email: str,
    password_hash: str,
) -> None:
    conn.execute(
        "INSERT INTO users (id, login, email, password_hash) VALUES (%s, %s, %s, %s)",
        (user_id, login, email, password_hash),
    )


def insert_session(
    conn: Connection[Any],
    *,
    session_id: UUID,
    user_id: UUID,
    token_hash: str,
    expires_at: datetime,
) -> None:
    conn.execute(
        "INSERT INTO sessions (id, user_id, token_hash, expires_at) "
        "VALUES (%s, %s, %s, %s)",
        (session_id, user_id, token_hash, expires_at),
    )


def delete_session(conn: Connection[Any], token_hash: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))


def purge_expired_sessions(conn: Connection[Any]) -> int:
    rows = conn.execute(
        "DELETE FROM sessions "
        "WHERE expires_at < NOW() OR last_activity_at < NOW() - INTERVAL '12 hours' "
        "RETURNING id"
    ).fetchall()
    return len(rows)


def ping_database(conn: Connection[Any]) -> None:
    conn.execute("SELECT 1").fetchone()
