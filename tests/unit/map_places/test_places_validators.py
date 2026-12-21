"""Модульные тесты модуля `map_places` (ФТ-35, ФТ-37, ФТ-42, НФТ-12)."""

from __future__ import annotations

from contextlib import contextmanager
from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest

from backend.app.modules.map_places import repository, service
from backend.app.modules.map_places.schemas import (
    MAX_CUSTOM_PLACES,
    OUTSIDE_CITY_RADIUS_KM,
    check_custom_limit,
    is_outside_city,
    parse_bbox,
)
from backend.app.shared.auth import TripMemberContext
from backend.app.shared.errors import AppError


def test_parse_bbox_valid() -> None:
    bbox = parse_bbox("12.48,41.89,12.50,41.91")
    assert (bbox.min_lon, bbox.min_lat, bbox.max_lon, bbox.max_lat) == (
        12.48,
        41.89,
        12.50,
        41.91,
    )


@pytest.mark.parametrize(
    "raw",
    ["1,2,3", "a,b,c,d", "12,41,12,41", "200,0,1,1", "12,41,12,95", "", "1,2,3,4,5"],
)
def test_parse_bbox_invalid(raw: str) -> None:
    with pytest.raises(AppError) as exc:
        parse_bbox(raw)
    assert exc.value.status_code == 400


def test_is_outside_city() -> None:
    assert is_outside_city(41.8902, 12.4922, 41.8905, 12.4925) is False
    assert is_outside_city(41.8902, 12.4922, 42.5, 13.5) is True


@pytest.mark.parametrize("count", [0, 100, MAX_CUSTOM_PLACES - 1])
def test_check_custom_limit_ok(count: int) -> None:
    check_custom_limit(count)


def test_check_custom_limit_exceeded() -> None:
    with pytest.raises(AppError) as exc:
        check_custom_limit(MAX_CUSTOM_PLACES)
    assert exc.value.status_code == 409
    assert exc.value.code == "CUSTOM_PLACE_LIMIT_EXCEEDED"


def test_constants() -> None:
    assert MAX_CUSTOM_PLACES == 300
    assert OUTSIDE_CITY_RADIUS_KM > 0


def test_search_pois_calls_overpass_outside_tx(monkeypatch: pytest.MonkeyPatch) -> None:
    """Overpass вызывается вне транзакции БД (НФТ-12)."""
    state = {"in_tx": False}

    @contextmanager
    def fake_tx() -> Iterator[Any]:
        state["in_tx"] = True
        try:
            yield object()
        finally:
            state["in_tx"] = False

    monkeypatch.setattr(service, "with_tx", fake_tx)
    monkeypatch.setattr(
        repository,
        "get_trip_city",
        lambda conn, trip_id: repository.CityRow(city_lat=41.8902, city_lon=12.4922),
    )
    seen: dict[str, bool] = {}

    class _Client:
        def search_pois(self, bbox: object) -> list[Any]:
            del bbox
            seen["in_tx"] = state["in_tx"]
            return []

    member = TripMemberContext(trip_id=uuid4(), user_id=uuid4(), role="owner")
    service.search_pois(member, "12.4,41.8,12.6,42.0", _Client())
    assert seen["in_tx"] is False
