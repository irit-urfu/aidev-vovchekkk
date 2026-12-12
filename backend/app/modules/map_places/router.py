"""HTTP-роутер модуля `map_places` (docs/api.md §2.4).

Красный коммит ДЗ 10: эндпоинты возвращают 501 Not Implemented.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from backend.app.modules.map_places.schemas import CustomPlaceRequest
from backend.app.shared.auth import TripMemberContext, require_trip_member
from backend.app.shared.csrf import require_csrf
from backend.app.shared.errors import AppError

router = APIRouter(prefix="/api/v1", tags=["map-places"])

_NOT_IMPLEMENTED = "Модуль карты и мест ещё не реализован"


def _not_implemented() -> AppError:
    return AppError(501, "NOT_IMPLEMENTED", _NOT_IMPLEMENTED)


@router.get("/trips/{trip_id}/pois")
def search_pois(
    trip_id: UUID,
    bbox: str = Query(...),
    member: TripMemberContext = Depends(require_trip_member()),
) -> None:
    del trip_id, bbox, member
    raise _not_implemented()


@router.get("/trips/{trip_id}/places")
def list_places(
    trip_id: UUID,
    member: TripMemberContext = Depends(require_trip_member()),
) -> None:
    del trip_id, member
    raise _not_implemented()


@router.post("/trips/{trip_id}/places", status_code=201)
def create_place(
    trip_id: UUID,
    payload: CustomPlaceRequest,
    member: TripMemberContext = Depends(require_trip_member()),
    _csrf: None = Depends(require_csrf),
) -> None:
    del trip_id, payload, member, _csrf
    raise _not_implemented()


@router.delete("/trips/{trip_id}/places/{place_id}", status_code=204)
def delete_place(
    trip_id: UUID,
    place_id: UUID,
    member: TripMemberContext = Depends(require_trip_member()),
    _csrf: None = Depends(require_csrf),
) -> None:
    del trip_id, place_id, member, _csrf
    raise _not_implemented()
