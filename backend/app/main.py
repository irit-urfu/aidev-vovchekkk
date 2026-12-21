from __future__ import annotations

import json
import secrets
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import RequestResponseEndpoint

from backend.app.modules.auth.router import router as auth_router
from backend.app.modules.collaboration.router import router as collaboration_router
from backend.app.modules.map_places.router import router as map_places_router
from backend.app.modules.schedule.router import router as schedule_router
from backend.app.modules.trips.router import router as trips_router
from backend.app.shared.csrf import CSRF_COOKIE
from backend.app.shared.db import close_pool
from backend.app.shared.errors import AppError, app_error_response, register_exception_handlers
from backend.app.shared.json_depth import check_body_size, check_json_depth

CSRF_COOKIE_MAX_AGE_SECONDS = 7 * 24 * 60 * 60


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    close_pool()


def create_app() -> FastAPI:
    app = FastAPI(title="TripFlow API", version="0.1.0", lifespan=lifespan)
    register_exception_handlers(app)

    @app.middleware("http")
    async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
        request.state.request_id = str(uuid.uuid4())
        body = await request.body()
        try:
            check_body_size(len(body))
            if body and request.headers.get("content-type", "").startswith("application/json"):
                payload: object = json.loads(body)
                check_json_depth(payload)
        except json.JSONDecodeError:
            pass
        except AppError as exc:
            return app_error_response(request, exc)
        response = await call_next(request)
        response.headers["X-Request-Id"] = request.state.request_id
        if CSRF_COOKIE not in request.cookies:
            response.set_cookie(
                CSRF_COOKIE,
                secrets.token_urlsafe(32),
                max_age=CSRF_COOKIE_MAX_AGE_SECONDS,
                httponly=False,
                secure=True,
                samesite="lax",
                path="/",
            )
        return response

    app.include_router(auth_router)
    app.include_router(collaboration_router)
    app.include_router(map_places_router)
    app.include_router(schedule_router)
    app.include_router(trips_router)

    @app.get("/health/live")
    def health_live() -> dict[str, str]:
        return {"status": "ok"}

    _mount_spa(app)
    return app


def _mount_spa(app: FastAPI) -> None:
    """Раздаёт собранную статику SPA (единый origin с API), если она есть."""
    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="spa")


app = create_app()
