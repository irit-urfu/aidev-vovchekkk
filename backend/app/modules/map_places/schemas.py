"""Pydantic-схемы и валидаторы модуля `map_places` (ФТ-35..ФТ-40, docs/api.md §2.4)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, field_validator
from pydantic.alias_generators import to_camel

from backend.app.shared.errors import AppError

MAX_CUSTOM_PLACES = 300
MAX_PLACE_NAME_LENGTH = 150
OUTSIDE_CITY_RADIUS_KM = 25.0

_BBOX_MESSAGE = "Некорректные границы области карты (bbox)"
_LIMIT_MESSAGE = "Достигнут максимум: 300 пользовательских мест в поездке"
_NAME_MESSAGE = "Название места должно содержать от 1 до 150 символов"
_COORD_MESSAGE = "Некорректные координаты места"


@dataclass(frozen=True, slots=True)
class Bbox:
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float


def parse_bbox(raw: str) -> Bbox:
    """Разбирает и валидирует `bbox=minLon,minLat,maxLon,maxLat` (ФТ-35)."""
    parts = raw.split(",")
    if len(parts) != 4:
        raise AppError(400, "VALIDATION_FAILED", _BBOX_MESSAGE)
    try:
        min_lon, min_lat, max_lon, max_lat = (float(part) for part in parts)
    except ValueError:
        raise AppError(400, "VALIDATION_FAILED", _BBOX_MESSAGE) from None
    if not (
        -180.0 <= min_lon <= 180.0
        and -180.0 <= max_lon <= 180.0
        and -90.0 <= min_lat <= 90.0
        and -90.0 <= max_lat <= 90.0
    ):
        raise AppError(400, "VALIDATION_FAILED", _BBOX_MESSAGE)
    if min_lon >= max_lon or min_lat >= max_lat:
        raise AppError(400, "VALIDATION_FAILED", _BBOX_MESSAGE)
    return Bbox(
        min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat
    )


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(a))


def is_outside_city(city_lat: float, city_lon: float, lat: float, lon: float) -> bool:
    """Точка считается вне города, если удалена от центра более чем на радиус (ФТ-42)."""
    return haversine_km(city_lat, city_lon, lat, lon) > OUTSIDE_CITY_RADIUS_KM


def check_custom_limit(custom_count: int) -> None:
    """Проверяет лимит 300 пользовательских мест на поездку (ФТ-37, БП-8)."""
    if custom_count >= MAX_CUSTOM_PLACES:
        raise AppError(409, "CUSTOM_PLACE_LIMIT_EXCEEDED", _LIMIT_MESSAGE)


class StrictRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel)


class ResponseModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)


class CustomPlaceRequest(StrictRequestModel):
    name: str
    lat: float
    lon: float

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        stripped = value.strip()
        if not 1 <= len(stripped) <= MAX_PLACE_NAME_LENGTH:
            raise ValueError(_NAME_MESSAGE)
        return stripped

    @field_validator("lat")
    @classmethod
    def _lat(cls, value: float) -> float:
        if not -90.0 <= value <= 90.0:
            raise ValueError(_COORD_MESSAGE)
        return value

    @field_validator("lon")
    @classmethod
    def _lon(cls, value: float) -> float:
        if not -180.0 <= value <= 180.0:
            raise ValueError(_COORD_MESSAGE)
        return value


class PoiItem(ResponseModel):
    osm_id: str
    name: str
    lat: float
    lon: float
    address: str | None
    is_outside_city: bool
    poi_token: str


class PoiSearchResponse(ResponseModel):
    items: list[PoiItem]


class PlaceItem(ResponseModel):
    id: str
    origin: str
    name: str
    lat: float
    lon: float
    address: str | None
    is_outside_city: bool
    is_used: bool


class PlacesResponse(ResponseModel):
    items: list[PlaceItem]
