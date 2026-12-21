"""HTTP-роутер модуля `trips` (docs/api.md §2.2)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from backend.app.modules.auth.rate_limiter import get_rate_limiter
from backend.app.modules.trips import service
from backend.app.modules.trips.geo_client import GeoClient, get_geo_client
from backend.app.modules.trips.schemas import TripCreateRequest, TripRenameRequest
from backend.app.shared.auth import (
    AuthContext,
    TripMemberContext,
    require_auth,
    require_trip_member,
)
from backend.app.shared.csrf import require_csrf

router = APIRouter(prefix="/api/v1", tags=["trips"])

GEO_CITIES_LIMIT_RULE = "geo_cities_ip"


def _dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(by_alias=True, mode="json")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client is not None else "unknown"


def _rate_limit_geo(
    request: Request,
    _auth: AuthContext = Depends(require_auth),
) -> None:
    """Лимит геопоиска 10 запросов/мин на IP; выполняется после проверки сессии (НФТ-3)."""
    del _auth
    get_rate_limiter().check(GEO_CITIES_LIMIT_RULE, _client_ip(request))


@router.get("/geo/cities")
def geo_cities(
    q: str = Query(...),
    _rate: None = Depends(_rate_limit_geo),
    geo: GeoClient = Depends(get_geo_client),
) -> dict[str, Any]:
    del _rate
    return _dump(service.search_cities(q, geo))


@router.get("/trips")
def list_trips(
    page: int = Query(default=1, ge=1),
    q: str | None = Query(default=None),
    auth: AuthContext = Depends(require_auth),
) -> dict[str, Any]:
    return _dump(service.list_trips(auth.user_id, page, q))


@router.post("/trips", status_code=201)
def create_trip(
    payload: TripCreateRequest,
    auth: AuthContext = Depends(require_auth),
    _csrf: None = Depends(require_csrf),
) -> dict[str, Any]:
    del _csrf
    return _dump(service.create_trip(auth.user_id, payload))


@router.get("/trips/{trip_id}")
def get_trip(
    trip_id: UUID,
    member: TripMemberContext = Depends(require_trip_member()),
) -> dict[str, Any]:
    del trip_id
    return _dump(service.get_trip(member))


@router.patch("/trips/{trip_id}")
def rename_trip(
    trip_id: UUID,
    payload: TripRenameRequest,
    member: TripMemberContext = Depends(require_trip_member(roles=("owner",))),
    _csrf: None = Depends(require_csrf),
) -> dict[str, Any]:
    del trip_id, _csrf
    return _dump(service.rename_trip(member, payload))


@router.delete("/trips/{trip_id}", status_code=204)
def delete_trip(
    trip_id: UUID,
    member: TripMemberContext = Depends(require_trip_member(roles=("owner",))),
    _csrf: None = Depends(require_csrf),
) -> Response:
    del trip_id, _csrf
    service.delete_trip(member)
    return Response(status_code=204)
