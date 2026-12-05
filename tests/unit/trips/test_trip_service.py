"""Модульные тесты сервиса `trips`: изоляция внешнего геопоиска от транзакций БД.

Проверка НФТ-12 (docs/testing.md §7 `TRIP-U-05`): `service.search_cities`
не открывает транзакцию PostgreSQL — внешний HTTP-вызов Nominatim выполняется
строго вне транзакций БД.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import pytest

from backend.app.modules.trips import service
from backend.app.modules.trips.geo_client import GeoCity
from backend.app.shared.errors import AppError


class _StubGeoClient:
    """Тестовый адаптер геопоиска без сетевых вызовов."""

    def search_cities(self, query: str) -> list[GeoCity]:
        del query
        return [GeoCity(name="Rome, Italy", lat=41.8902, lon=12.4922)]


@contextmanager
def _forbidden_tx() -> Iterator[None]:
    """Транзакция БД внутри геопоиска запрещена (НФТ-12)."""
    raise AssertionError("search_cities не должен открывать транзакцию БД (НФТ-12)")
    yield  # pragma: no cover


def test_trip_u_05_geo_search_runs_outside_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service, "with_tx", _forbidden_tx)
    result = service.search_cities("Rome", _StubGeoClient())
    assert [item.name for item in result.items] == ["Rome, Italy"]
    assert result.items[0].lat == 41.8902
    assert result.items[0].lon == 12.4922


def test_trip_u_05_empty_query_rejected_without_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service, "with_tx", _forbidden_tx)
    with pytest.raises(AppError) as exc_info:
        service.search_cities("   ", _StubGeoClient())
    assert exc_info.value.status_code == 400
    assert exc_info.value.code == "VALIDATION_FAILED"
