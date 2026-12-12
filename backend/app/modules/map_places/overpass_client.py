"""Клиент каталога POI (Overpass API) для модуля `map_places` (ФТ-35, НФТ-12).

Красный коммит ДЗ 10: сетевое обращение не реализовано.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from backend.app.modules.map_places.schemas import Bbox


@dataclass(frozen=True, slots=True)
class OverpassPoi:
    osm_id: str
    name: str
    lat: float
    lon: float
    address: str | None


class OverpassClient(Protocol):
    def search_pois(self, bbox: Bbox) -> list[OverpassPoi]: ...


class HttpOverpassClient:
    """Прокси-клиент Overpass API; вызывается строго вне транзакций БД (НФТ-12)."""

    def search_pois(self, bbox: Bbox) -> list[OverpassPoi]:
        del bbox
        raise NotImplementedError


def get_overpass_client() -> OverpassClient:
    return HttpOverpassClient()
