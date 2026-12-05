"""Заглушка клиента геопоиска городов Nominatim (красный коммит T-012)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

_NOT_IMPLEMENTED = "Клиент геопоиска модуля trips ещё не реализован"


@dataclass(frozen=True, slots=True)
class GeoCity:
    name: str
    lat: float
    lon: float


class GeoClient(Protocol):
    def search_cities(self, query: str) -> list[GeoCity]: ...


class NominatimGeoClient:
    def __init__(
        self,
        transport: Callable[[str], str] | None = None,
        timeout: float = 2.0,
    ) -> None:
        raise NotImplementedError(_NOT_IMPLEMENTED)

    def search_cities(self, query: str) -> list[GeoCity]:
        raise NotImplementedError(_NOT_IMPLEMENTED)


def get_geo_client() -> GeoClient:
    raise NotImplementedError(_NOT_IMPLEMENTED)
