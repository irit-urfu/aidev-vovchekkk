"""HTTP-роутер модуля `auth` (заглушка красного коммита T-002)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(tags=["auth"])

_NOT_IMPLEMENTED: dict[str, str] = {
    "error": "NOT_IMPLEMENTED",
    "message": "Функциональность ещё не реализована",
}


def _not_implemented() -> JSONResponse:
    return JSONResponse(status_code=501, content=_NOT_IMPLEMENTED)


@router.post("/api/v1/auth/register", status_code=501)
def register() -> JSONResponse:
    return _not_implemented()


@router.post("/api/v1/auth/login", status_code=501)
def login() -> JSONResponse:
    return _not_implemented()


@router.post("/api/v1/auth/logout", status_code=501)
def logout() -> JSONResponse:
    return _not_implemented()


@router.get("/api/v1/me", status_code=501)
def me() -> JSONResponse:
    return _not_implemented()


@router.get("/health/ready", status_code=501)
def health_ready() -> JSONResponse:
    return _not_implemented()
