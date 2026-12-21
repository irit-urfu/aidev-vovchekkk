from __future__ import annotations

import secrets

from fastapi import Request

from backend.app.shared.config import get_settings
from backend.app.shared.errors import AppError

CSRF_COOKIE = "tf_csrf"
CSRF_HEADER = "x-csrf-token"
MUTATION_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def require_csrf(request: Request) -> None:
    if request.method.upper() not in MUTATION_METHODS:
        return
    settings = get_settings()
    origin = request.headers.get("origin")
    if origin is None or origin.rstrip("/") != settings.trusted_origin.rstrip("/"):
        raise AppError(403, "CSRF_FORBIDDEN", "Запрос отклонён: неверный источник запроса")
    cookie_token = request.cookies.get(CSRF_COOKIE)
    header_token = request.headers.get(CSRF_HEADER)
    if not cookie_token or not header_token:
        raise AppError(403, "CSRF_FORBIDDEN", "Запрос отклонён: отсутствует CSRF-токен")
    if not secrets.compare_digest(cookie_token, header_token):
        raise AppError(403, "CSRF_FORBIDDEN", "Запрос отклонён: неверный CSRF-токен")
