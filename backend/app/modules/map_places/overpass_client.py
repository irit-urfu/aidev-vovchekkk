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

# Список зеркал Overpass API: пробуем по порядку, пока одно не ответит (ФТ-35, НФТ-25).
# osm.ch/osm.jp намеренно не включены — они содержат только региональные данные.
OVERPASS_URLS: tuple[str, ...] = (
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)
TIMEOUT_SECONDS = 8.0
_OVERPASS_QUERY_TIMEOUT = 7
_MAX_SPAN_LAT = 0.04
_MAX_SPAN_LON = 0.05
MAX_RESULTS = 50
USER_AGENT = "TripFlow/0.1 (educational project; Overpass API client)"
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
        body = urllib.parse.urlencode({"data": self._build_query(bbox)}).encode("utf-8")
        for url in OVERPASS_URLS:
            try:
                raw = self._fetch(url, body)
            except (urllib.error.URLError, TimeoutError, OSError):
                continue
            try:
                data: object = json.loads(raw.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            if isinstance(data, dict) and (
                "elements" not in data
                or (not data.get("elements") and "remark" in data)
            ):
                continue
            return _parse_elements(data)
        raise AppError(502, "OVERPASS_UNAVAILABLE", _UNAVAILABLE_MESSAGE)

    @staticmethod
    def _clamp_bbox(bbox: Bbox) -> Bbox:
        """Ограничивает слишком широкую область zoom 13 вокруг центра, чтобы Overpass не падал по таймауту."""
        lat_span = bbox.max_lat - bbox.min_lat
        lon_span = bbox.max_lon - bbox.min_lon
        if lat_span <= _MAX_SPAN_LAT and lon_span <= _MAX_SPAN_LON:
            return bbox
        center_lat = (bbox.min_lat + bbox.max_lat) / 2.0
        center_lon = (bbox.min_lon + bbox.max_lon) / 2.0
        half_lat = min(lat_span, _MAX_SPAN_LAT) / 2.0
        half_lon = min(lon_span, _MAX_SPAN_LON) / 2.0
        return Bbox(
            min_lon=center_lon - half_lon,
            min_lat=center_lat - half_lat,
            max_lon=center_lon + half_lon,
            max_lat=center_lat + half_lat,
        )

    @classmethod
    def _build_query(cls, bbox: Bbox) -> str:
        bounded = cls._clamp_bbox(bbox)
        area = (
            f"{bounded.min_lat:.6f},{bounded.min_lon:.6f},"
            f"{bounded.max_lat:.6f},{bounded.max_lon:.6f}"
        )
        return (
            f"[out:json][timeout:{_OVERPASS_QUERY_TIMEOUT}];("
            f'node({area})["tourism"]["name"];'
            f'node({area})["amenity"]["name"];'
            f");out center {MAX_RESULTS};"
        )

    @staticmethod
    def _fetch(url: str, body: bytes) -> bytes:
        request = urllib.request.Request(url, data=body)
        request.add_header("User-Agent", USER_AGENT)
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return bytes(response.read())


def get_overpass_client() -> OverpassClient:
    return HttpOverpassClient()
