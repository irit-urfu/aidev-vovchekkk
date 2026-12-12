"""Клиент каталога POI (Overpass API) для модуля `map_places` (ФТ-35, НФТ-12)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Protocol, cast

from backend.app.modules.map_places.schemas import Bbox
from backend.app.shared.errors import AppError

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
TIMEOUT_SECONDS = 2.0
MAX_RESULTS = 50
_UNAVAILABLE_MESSAGE = (
    "Каталог мест временно недоступен. Попробуйте позже или добавьте место вручную"
)


@dataclass(frozen=True, slots=True)
class OverpassPoi:
    osm_id: str
    name: str
    lat: float
    lon: float
    address: str | None


class OverpassClient(Protocol):
    def search_pois(self, bbox: Bbox) -> list[OverpassPoi]: ...


def _as_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _element_to_poi(element: object) -> OverpassPoi | None:
    if not isinstance(element, dict):
        return None
    item = cast(dict[str, object], element)
    osm_id = item.get("id")
    lat = _as_number(item.get("lat"))
    lon = _as_number(item.get("lon"))
    if not isinstance(osm_id, int) or lat is None or lon is None:
        return None
    tags = item.get("tags")
    if not isinstance(tags, dict):
        return None
    tag_map = cast(dict[str, object], tags)
    raw_name = tag_map.get("name")
    if not isinstance(raw_name, str) or not raw_name:
        return None
    address: str | None = None
    street = tag_map.get("addr:street")
    house = tag_map.get("addr:housenumber")
    if isinstance(street, str) and street:
        address = f"{street} {house}" if isinstance(house, str) and house else street
    node_type = item.get("type")
    prefix = node_type if isinstance(node_type, str) and node_type else "node"
    return OverpassPoi(
        osm_id=f"{prefix}/{osm_id}",
        name=raw_name,
        lat=lat,
        lon=lon,
        address=address,
    )


def _parse_elements(data: object) -> list[OverpassPoi]:
    if not isinstance(data, dict):
        return []
    elements = cast(dict[str, object], data).get("elements")
    if not isinstance(elements, list):
        return []
    pois: list[OverpassPoi] = []
    for element in cast(list[object], elements):
        poi = _element_to_poi(element)
        if poi is not None:
            pois.append(poi)
    return pois


class HttpOverpassClient:
    """Прокси-клиент Overpass API; вызывается строго вне транзакций БД (НФТ-12)."""

    def search_pois(self, bbox: Bbox) -> list[OverpassPoi]:
        area = f"{bbox.min_lat},{bbox.min_lon},{bbox.max_lat},{bbox.max_lon}"
        query = (
            "[out:json][timeout:2];("
            f'node["amenity"]({area});'
            f'node["tourism"]({area});'
            f");out center {MAX_RESULTS};"
        )
        body = urllib.parse.urlencode({"data": query}).encode("utf-8")
        try:
            with urllib.request.urlopen(
                OVERPASS_URL, data=body, timeout=TIMEOUT_SECONDS
            ) as response:
                raw = bytes(response.read())
        except (urllib.error.URLError, TimeoutError, OSError):
            raise AppError(502, "OVERPASS_UNAVAILABLE", _UNAVAILABLE_MESSAGE) from None
        try:
            data: object = json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise AppError(502, "OVERPASS_UNAVAILABLE", _UNAVAILABLE_MESSAGE) from None
        return _parse_elements(data)


def get_overpass_client() -> OverpassClient:
    return HttpOverpassClient()
