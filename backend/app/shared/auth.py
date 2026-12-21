from __future__ import annotations

import hashlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, Request

from backend.app.shared.db import with_tx
from backend.app.shared.errors import AppError

SESSION_COOKIE = "__Host-tf_sid"
ROLES: tuple[str, ...] = ("owner", "editor")


@dataclass(frozen=True, slots=True)
class AuthContext:
    user_id: UUID
    login: str


@dataclass(frozen=True, slots=True)
class TripMemberContext:
    trip_id: UUID
    user_id: UUID
    role: str


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def require_auth(request: Request) -> AuthContext:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise AppError(401, "UNAUTHORIZED", "Требуется вход в систему")
    token_hash = hash_session_token(token)
    with with_tx() as conn:
        row = conn.execute(
            "SELECT s.id, s.user_id, u.login "
            "FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = %s "
            "AND s.expires_at > NOW() "
            "AND s.last_activity_at > NOW() - INTERVAL '12 hours'",
            (token_hash,),
        ).fetchone()
        if row is None:
            raise AppError(401, "UNAUTHORIZED", "Сессия истекла. Войдите в систему заново")
        session_id, user_id, login = row
        conn.execute(
            "UPDATE sessions SET last_activity_at = NOW() WHERE id = %s",
            (session_id,),
        )
    return AuthContext(user_id=user_id, login=login)


def _trip_id_from_path(request: Request) -> UUID:
    raw_trip_id = request.path_params.get("trip_id") or request.path_params.get("id")
    try:
        return UUID(str(raw_trip_id))
    except (TypeError, ValueError):
        raise AppError(404, "NOT_FOUND", "Поездка не найдена") from None


def require_trip_member(
    roles: Sequence[str] | None = None,
) -> Callable[..., TripMemberContext]:
    allowed_roles = tuple(roles) if roles is not None else ROLES

    def dependency(
        request: Request,
        auth: AuthContext = Depends(require_auth),
    ) -> TripMemberContext:
        trip_id = _trip_id_from_path(request)
        with with_tx() as conn:
            row = conn.execute(
                "SELECT role FROM trip_members WHERE trip_id = %s AND user_id = %s",
                (trip_id, auth.user_id),
            ).fetchone()
            if row is None:
                trip_exists = conn.execute(
                    "SELECT 1 FROM trips WHERE id = %s",
                    (trip_id,),
                ).fetchone()
                if trip_exists is None:
                    raise AppError(404, "NOT_FOUND", "Поездка не найдена")
                raise AppError(403, "FORBIDDEN", "Нет доступа к этой поездке")
            role = row[0]
        if role not in allowed_roles:
            raise AppError(403, "FORBIDDEN", "Недостаточно прав для этого действия")
        return TripMemberContext(trip_id=trip_id, user_id=auth.user_id, role=role)

    return dependency
