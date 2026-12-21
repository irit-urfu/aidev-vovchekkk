"""Клиент геопоиска городов Nominatim (ФТ-9, НФТ-3, НФТ-12, НФТ-25)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol, cast

from backend.app.shared.errors import AppError

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
GEO_TIMEOUT_SECONDS = 2.0
GEO_RESULT_LIMIT = 5
GEO_USER_AGENT = "TripFlow/0.1 (educational project)"

GEO_UNAVAILABLE_MESSAGE = (
    "Сервис поиска городов временно недоступен. Введите город вручную"
)


@dataclass(frozen=True, slots=True)
class GeoCity:
    name: str
    lat: float
    lon: float


class GeoClient(Protocol):
    def search_cities(self, query: str) -> list[GeoCity]: ...


def _default_transport(url: str, timeout: float) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": GEO_USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = response.read()
    return bytes(data).decode("utf-8")


def _parse_cities(payload: object) -> list[GeoCity]:
    if not isinstance(payload, list):
        raise AppError(502, "GEO_UNAVAILABLE", GEO_UNAVAILABLE_MESSAGE)
    cities: list[GeoCity] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        record = cast(dict[str, object], item)
        name = record.get("display_name")
        lat_raw = record.get("lat")
        lon_raw = record.get("lon")
        if not isinstance(name, str) or not name.strip():
            continue
        if isinstance(lat_raw, bool) or isinstance(lon_raw, bool):
            continue
        if not isinstance(lat_raw, (int, float, str)):
            continue
        if not isinstance(lon_raw, (int, float, str)):
            continue
        try:
            lat = float(lat_raw)
            lon = float(lon_raw)
        except (TypeError, ValueError):
            continue
        if not -90.0 <= lat <= 90.0 or not -180.0 <= lon <= 180.0:
            continue
        cities.append(GeoCity(name=name.strip(), lat=lat, lon=lon))
    return cities


class NominatimGeoClient:
    """Прокси к Nominatim API с изолированным транспортом (для тестов — мок)."""

    def __init__(
        self,
        transport: Callable[[str], str] | None = None,
        timeout: float = GEO_TIMEOUT_SECONDS,
    ) -> None:
        self._transport = transport
        self._timeout = timeout

    def _fetch(self, url: str) -> str:
        if self._transport is not None:
            return self._transport(url)
        return _default_transport(url, self._timeout)

    def search_cities(self, query: str) -> list[GeoCity]:
        params = urllib.parse.urlencode(
            {
                "q": query,
                "format": "json",
                "limit": GEO_RESULT_LIMIT,
                "addressdetails": 0,
            }
        )
        url = f"{NOMINATIM_URL}?{params}"
        try:
            raw = self._fetch(url)
            payload = json.loads(raw)
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
            raise AppError(502, "GEO_UNAVAILABLE", GEO_UNAVAILABLE_MESSAGE) from None
        return _parse_cities(payload)


_default_client = NominatimGeoClient()


def get_geo_client() -> GeoClient:
    return _default_client
