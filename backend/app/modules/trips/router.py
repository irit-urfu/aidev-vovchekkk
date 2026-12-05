"""Заглушка роутера модуля `trips` (красный коммит T-010..T-012).

Все операции возвращают `501 Not Implemented` до реализации.
"""

from __future__ import annotations

from fastapi import APIRouter, Response

router = APIRouter(prefix="/api/v1", tags=["trips"])


@router.get("/geo/cities")
def geo_cities(q: str | None = None) -> Response:
    return Response(status_code=501)


@router.get("/trips")
def list_trips() -> Response:
    return Response(status_code=501)


@router.post("/trips")
def create_trip() -> Response:
    return Response(status_code=501)


@router.get("/trips/{trip_id}")
def get_trip(trip_id: str) -> Response:
    return Response(status_code=501)


@router.patch("/trips/{trip_id}")
def rename_trip(trip_id: str) -> Response:
    return Response(status_code=501)


@router.delete("/trips/{trip_id}")
def delete_trip(trip_id: str) -> Response:
    return Response(status_code=501)
