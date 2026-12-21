"""HTTP-роутер модуля `auth` (docs/api.md §1)."""

from __future__ import annotations

import logging
import secrets

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from backend.app.modules.auth import service
from backend.app.modules.auth.rate_limiter import get_rate_limiter
from backend.app.modules.auth.schemas import LoginRequest, RegisterRequest
from backend.app.shared.auth import SESSION_COOKIE, AuthContext, require_auth
from backend.app.shared.csrf import CSRF_COOKIE, require_csrf
from backend.app.shared.errors import AppError

router = APIRouter(tags=["auth"])

SESSION_MAX_AGE_SECONDS = 7 * 24 * 60 * 60
_SERVICE_UNAVAILABLE_MESSAGE = "Сервис временно недоступен"

logger = logging.getLogger(__name__)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client is not None else "unknown"


def _rate_limit_global(request: Request) -> None:
    """Общий лимит 120 запросов/мин на IP (НФТ-3)."""
    get_rate_limiter().check("global_ip", _client_ip(request))


def _set_auth_cookies(response: Response, session_token: str, csrf_token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session_token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf_token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=False,
        secure=True,
        samesite="lax",
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    """Удаляет сессию, но выдаёт свежий `tf_csrf` — гостю он нужен для входа."""
    response.delete_cookie(SESSION_COOKIE, path="/", secure=True)
    response.set_cookie(
        CSRF_COOKIE,
        secrets.token_urlsafe(32),
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=False,
        secure=True,
        samesite="lax",
        path="/",
    )


@router.post(
    "/api/v1/auth/register",
    status_code=201,
    dependencies=[Depends(_rate_limit_global)],
)
def register(
    payload: RegisterRequest,
    request: Request,
    _: None = Depends(require_csrf),
) -> dict[str, str]:
    user = service.register(payload, _client_ip(request))
    return user.model_dump()


@router.post("/api/v1/auth/login", dependencies=[Depends(_rate_limit_global)])
def login(
    payload: LoginRequest,
    request: Request,
    _: None = Depends(require_csrf),
) -> JSONResponse:
    user, session_token, csrf_token = service.login(payload, _client_ip(request))
    response = JSONResponse(content={"user": user.model_dump()})
    _set_auth_cookies(response, session_token, csrf_token)
    return response


@router.post("/api/v1/auth/logout", dependencies=[Depends(_rate_limit_global)])
def logout(
    request: Request,
    _: None = Depends(require_csrf),
    auth: AuthContext = Depends(require_auth),
) -> JSONResponse:
    del auth  # сессия уже проверена зависимостью require_auth
    session_token = request.cookies.get(SESSION_COOKIE, "")
    service.logout(session_token)
    response = JSONResponse(content={"status": "ok"})
    _clear_auth_cookies(response)
    return response


@router.get("/api/v1/me", dependencies=[Depends(_rate_limit_global)])
def me(auth: AuthContext = Depends(require_auth)) -> dict[str, str]:
    return service.get_profile(auth.user_id).model_dump()


@router.get("/health/ready")
def health_ready() -> dict[str, str]:
    try:
        service.ping_database()
    except Exception:
        logger.exception("Readiness-проверка БД не прошла")
        raise AppError(
            503, "SERVICE_UNAVAILABLE", _SERVICE_UNAVAILABLE_MESSAGE
        ) from None
    return {"status": "ok"}
