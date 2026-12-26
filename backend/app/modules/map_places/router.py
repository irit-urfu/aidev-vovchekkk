"""HTTP-роутер модуля `map_places` (docs/api.md §2.4)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from backend.app.modules.auth.rate_limiter import get_rate_limiter
from backend.app.modules.map_places import service
from backend.app.modules.map_places.overpass_client import (
    OverpassClient,
    get_overpass_client,
)
from backend.app.modules.map_places.schemas import CustomPlaceRequest
from backend.app.shared.auth import TripMemberContext, require_trip_member
from backend.app.shared.csrf import require_csrf

router = APIRouter(prefix="/api/v1", tags=["map-places"])

POI_SEARCH_LIMIT_RULE = "poi_search_ip"


def _dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(by_alias=True, mode="json")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client is not None else "unknown"


def _rate_limit_poi(
    request: Request,
    member: TripMemberContext = Depends(require_trip_member()),
) -> None:
    """Лимит поиска POI 2 запроса/мин на IP после проверки членства (НФТ-3)."""
    del member
    get_rate_limiter().check(POI_SEARCH_LIMIT_RULE, _client_ip(request))


@router.get("/trips/{trip_id}/pois")
def search_pois(
    trip_id: UUID,
    bbox: str = Query(...),
    member: TripMemberContext = Depends(require_trip_member()),
    _rate: None = Depends(_rate_limit_poi),
    client: OverpassClient = Depends(get_overpass_client),
) -> dict[str, Any]:
    del trip_id, _rate
    return _dump(service.search_pois(member, bbox, client))


@router.get("/trips/{trip_id}/places")
def list_places(
    trip_id: UUID,
    q: str | None = Query(default=None),
    member: TripMemberContext = Depends(require_trip_member()),
) -> dict[str, Any]:
    del trip_id
    return _dump(service.list_places(member, q))


@router.post("/trips/{trip_id}/places", status_code=201)
def create_place(
    trip_id: UUID,
    payload: CustomPlaceRequest,
    member: TripMemberContext = Depends(require_trip_member()),
    _csrf: None = Depends(require_csrf),
) -> dict[str, Any]:
    del trip_id, _csrf
    return _dump(service.create_custom_place(member, payload))


@router.delete("/trips/{trip_id}/places/{place_id}", status_code=204)
def delete_place(
    trip_id: UUID,
    place_id: UUID,
    member: TripMemberContext = Depends(require_trip_member()),
    _csrf: None = Depends(require_csrf),
) -> Response:
    del trip_id, _csrf
    service.delete_place(member, place_id)
    return Response(status_code=204)
