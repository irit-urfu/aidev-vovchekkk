"""Бизнес-логика модуля `auth` (ФТ-1..ФТ-8, НФТ-1..4, НФТ-10a, НФТ-24)."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from psycopg import errors as psycopg_errors

from backend.app.modules.auth import repository
from backend.app.modules.auth.hasher import get_hasher
from backend.app.modules.auth.rate_limiter import get_rate_limiter
from backend.app.modules.auth.schemas import (
    LoginRequest,
    RegisterRequest,
    UserResponse,
)
from backend.app.shared.auth import hash_session_token
from backend.app.shared.db import get_pool, with_tx
from backend.app.shared.errors import AppError

SESSION_TTL_DAYS = 7
TOKEN_BYTES = 32
READY_TIMEOUT_SECONDS = 2.0

_INVALID_CREDENTIALS_MESSAGE = "Неверный логин или пароль"
_DUPLICATE_EMAIL_MESSAGE = "Пользователь с таким email уже зарегистрирован"
_DUPLICATE_LOGIN_MESSAGE = "Пользователь с таким логином уже зарегистрирован"
_UNAUTHORIZED_MESSAGE = "Требуется вход в систему"
_SERVICE_UNAVAILABLE_MESSAGE = "Сервис временно недоступен"


def _validation_failed(field: str, message: str) -> AppError:
    return AppError(
        400,
        "VALIDATION_FAILED",
        message,
        {"fields": [{"field": field, "message": message}]},
    )


def _user_response(user: repository.UserRow) -> UserResponse:
    return UserResponse(id=str(user.id), login=user.login, email=user.email)


def register(payload: RegisterRequest, client_ip: str) -> UserResponse:
    """Создаёт учётную запись без автологина (ФТ-1..ФТ-4)."""
    get_rate_limiter().check("register_ip", client_ip)

    with with_tx() as conn:
        if repository.find_user_by_email(conn, payload.email) is not None:
            raise _validation_failed("email", _DUPLICATE_EMAIL_MESSAGE)
        if repository.find_user_by_login(conn, payload.login) is not None:
            raise _validation_failed("login", _DUPLICATE_LOGIN_MESSAGE)

    # Argon2id выполняется вне транзакции БД (НФТ-12).
    password_hash = get_hasher().hash_password(payload.password)
    user_id = uuid4()
    try:
        with with_tx() as conn:
            repository.insert_user(
                conn,
                user_id=user_id,
                login=payload.login,
                email=payload.email,
                password_hash=password_hash,
            )
    except psycopg_errors.UniqueViolation as exc:
        constraint = exc.diag.constraint_name or ""
        if "login" in constraint:
            raise _validation_failed("login", _DUPLICATE_LOGIN_MESSAGE) from None
        raise _validation_failed("email", _DUPLICATE_EMAIL_MESSAGE) from None

    return UserResponse(id=str(user_id), login=payload.login, email=payload.email)


def login(payload: LoginRequest, client_ip: str) -> tuple[UserResponse, str, str]:
    """Проверяет пароль и создаёт серверную сессию (ФТ-5, ФТ-6)."""
    limiter = get_rate_limiter()
    limiter.check("login_ip", client_ip)
    failure_key = f"{client_ip}:{payload.login.lower()}"
    limiter.ensure_allowed("login_failure", failure_key)

    with with_tx() as conn:
        user = repository.find_user_by_login(conn, payload.login)

    # Argon2id выполняется вне транзакции БД (НФТ-12).
    valid = user is not None and get_hasher().verify_password(
        user.password_hash, payload.password
    )
    if not valid or user is None:
        limiter.record("login_failure", failure_key)
        raise AppError(401, "AUTH_INVALID_CREDENTIALS", _INVALID_CREDENTIALS_MESSAGE)

    session_token = secrets.token_urlsafe(TOKEN_BYTES)
    csrf_token = secrets.token_urlsafe(TOKEN_BYTES)
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_TTL_DAYS)
    with with_tx() as conn:
        repository.insert_session(
            conn,
            session_id=uuid4(),
            user_id=user.id,
            token_hash=hash_session_token(session_token),
            expires_at=expires_at,
        )
    return _user_response(user), session_token, csrf_token


def logout(session_token: str) -> None:
    """Удаляет серверную сессию (ФТ-7)."""
    with with_tx() as conn:
        repository.delete_session(conn, hash_session_token(session_token))


def get_profile(user_id: UUID) -> UserResponse:
    """Возвращает профиль только текущего пользователя (ФТ-8, НФТ-10)."""
    with with_tx() as conn:
        user = repository.get_user_by_id(conn, user_id)
    if user is None:
        raise AppError(401, "UNAUTHORIZED", _UNAUTHORIZED_MESSAGE)
    return _user_response(user)


def purge_expired_sessions() -> int:
    """Удаляет сессии, истёкшие по сроку или по 12-часовой неактивности (НФТ-10a)."""
    with with_tx() as conn:
        return repository.purge_expired_sessions(conn)


def ping_database() -> None:
    """Проверяет доступность PostgreSQL с таймаутом 2 с (НФТ-24)."""
    with get_pool().connection(timeout=READY_TIMEOUT_SECONDS) as conn:
        conn.execute("SET LOCAL statement_timeout = 2000")
        repository.ping_database(conn)
