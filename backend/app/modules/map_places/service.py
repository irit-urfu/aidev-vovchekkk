"""Бизнес-логика модуля `map_places` (ФТ-35, ФТ-37, ФТ-38, ФТ-40, НФТ-12)."""

from __future__ import annotations

from uuid import UUID, uuid4

from backend.app.modules.map_places import repository
from backend.app.modules.map_places.overpass_client import OverpassClient
from backend.app.modules.map_places.schemas import (
    CustomPlaceRequest,
    PlaceItem,
    PlacesResponse,
    PoiItem,
    PoiSearchResponse,
    check_custom_limit,
    is_outside_city,
    parse_bbox,
)
from backend.app.shared.auth import TripMemberContext
from backend.app.shared.db import with_tx
from backend.app.shared.errors import AppError
from backend.app.shared.poi_token import sign_poi_token

_TRIP_NOT_FOUND_MESSAGE = "Поездка не найдена"
_PLACE_NOT_FOUND_MESSAGE = "Место не найдено"
_PLACE_IN_USE_MESSAGE = "Место используется в расписании. Сначала удалите связанные активности"
_SEARCH_QUERY_MESSAGE = "Запрос поиска должен содержать не более 100 символов"


def _place_item(row: repository.PlaceRow) -> PlaceItem:
    return PlaceItem(
        id=str(row.id),
        origin=row.origin,
        name=row.name,
        lat=row.lat,
        lon=row.lon,
        address=row.address,
        is_outside_city=row.is_outside_city,
        is_used=row.is_used,
    )


def search_pois(
    member: TripMemberContext, raw_bbox: str, client: OverpassClient
) -> PoiSearchResponse:
    """Прокси-поиск POI с выдачей подписанных `poiToken` (ФТ-35, НФТ-12)."""
    bbox = parse_bbox(raw_bbox)
    with with_tx() as conn:
        city = repository.get_trip_city(conn, member.trip_id)
    if city is None:
        raise AppError(404, "NOT_FOUND", _TRIP_NOT_FOUND_MESSAGE)
    pois = client.search_pois(bbox)
    items: list[PoiItem] = []
    for poi in pois:
        outside = is_outside_city(city.city_lat, city.city_lon, poi.lat, poi.lon)
        token = sign_poi_token(
            {
                "osmId": poi.osm_id,
                "name": poi.name,
                "lat": poi.lat,
                "lon": poi.lon,
                "address": poi.address,
                "isOutsideCity": outside,
            }
        )
        items.append(
            PoiItem(
                osm_id=poi.osm_id,
                name=poi.name,
                lat=poi.lat,
                lon=poi.lon,
                address=poi.address,
                is_outside_city=outside,
                poi_token=token,
            )
        )
    return PoiSearchResponse(items=items)


def list_places(member: TripMemberContext, query: str | None = None) -> PlacesResponse:
    """Каталог мест поездки с поиском по названию (ФТ-38, Л12-ФТ-1..Л12-ФТ-4)."""
    normalized_query = "" if query is None else query.strip()
    if len(normalized_query) > 100:
        raise AppError(
            400,
            "VALIDATION_FAILED",
            _SEARCH_QUERY_MESSAGE,
            {"fields": [{"field": "q", "message": _SEARCH_QUERY_MESSAGE}]},
        )
    with with_tx() as conn:
        rows = repository.list_places(conn, member.trip_id, query=normalized_query)
    return PlacesResponse(items=[_place_item(row) for row in rows])


def create_custom_place(
    member: TripMemberContext, payload: CustomPlaceRequest
) -> PlaceItem:
    """Создаёт пользовательское место с проверкой лимита 300 (ФТ-37, БП-8)."""
    with with_tx() as conn:
        city = repository.get_trip_city(conn, member.trip_id)
        if city is None:
            raise AppError(404, "NOT_FOUND", _TRIP_NOT_FOUND_MESSAGE)
        check_custom_limit(repository.count_custom_places(conn, member.trip_id))
        outside = is_outside_city(city.city_lat, city.city_lon, payload.lat, payload.lon)
        place_id = uuid4()
        repository.insert_custom_place(
            conn,
            place_id=place_id,
            trip_id=member.trip_id,
            name=payload.name,
            lat=payload.lat,
            lon=payload.lon,
            is_outside_city=outside,
        )
    return PlaceItem(
        id=str(place_id),
        origin="custom",
        name=payload.name,
        lat=payload.lat,
        lon=payload.lon,
        address=None,
        is_outside_city=outside,
        is_used=False,
    )


def delete_place(member: TripMemberContext, place_id: UUID) -> None:
    """Удаляет место, если оно не задействовано в активностях (ФТ-40, БП-6)."""
    with with_tx() as conn:
        place = repository.get_place(conn, member.trip_id, place_id)
        if place is None:
            raise AppError(404, "NOT_FOUND", _PLACE_NOT_FOUND_MESSAGE)
        if place.is_used:
            raise AppError(409, "PLACE_IN_USE", _PLACE_IN_USE_MESSAGE)
        repository.delete_place(conn, member.trip_id, place_id)
