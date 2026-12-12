"""Pydantic-схемы и валидаторы модуля `map_places` (ФТ-35..ФТ-40, docs/api.md §2.4).

Красный коммит ДЗ 10: поведение валидаторов отсутствует.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

MAX_CUSTOM_PLACES = 300
MAX_PLACE_NAME_LENGTH = 150
OUTSIDE_CITY_RADIUS_KM = 25.0


@dataclass(frozen=True, slots=True)
class Bbox:
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float


def parse_bbox(raw: str) -> Bbox:
    """Разбирает и валидирует `bbox=minLon,minLat,maxLon,maxLat` (ФТ-35)."""
    raise NotImplementedError


def is_outside_city(city_lat: float, city_lon: float, lat: float, lon: float) -> bool:
    """Определяет, лежит ли точка за границами города назначения (ФТ-42)."""
    raise NotImplementedError


def check_custom_limit(custom_count: int) -> None:
    """Проверяет лимит 300 пользовательских мест на поездку (ФТ-37, БП-8)."""
    raise NotImplementedError


class StrictRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel)


class CustomPlaceRequest(StrictRequestModel):
    name: str
    lat: float
    lon: float
