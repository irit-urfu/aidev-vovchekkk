"""Модульные тесты клиента геопоиска Nominatim (TRIP-U-04, docs/testing.md §7)."""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest

from backend.app.modules.trips.geo_client import GeoCity, NominatimGeoClient
from backend.app.shared.errors import AppError


def _json_transport(payload: object) -> Callable[[str], str]:
    def _call(url: str) -> str:
        del url
        return json.dumps(payload, ensure_ascii=False)

    return _call


def test_trip_u_04_parses_nominatim_response() -> None:
    client = NominatimGeoClient(
        transport=_json_transport(
            [
                {"display_name": "Rome, Italy", "lat": "41.8902", "lon": "12.4922"},
                {"display_name": "Rome, NY, USA", "lat": "43.2128", "lon": "-75.4557"},
            ]
        )
    )
    assert client.search_cities("Rome") == [
        GeoCity(name="Rome, Italy", lat=41.8902, lon=12.4922),
        GeoCity(name="Rome, NY, USA", lat=43.2128, lon=-75.4557),
    ]


def test_trip_u_04_empty_response() -> None:
    client = NominatimGeoClient(transport=_json_transport([]))
    assert client.search_cities("Nowhere") == []


def test_trip_u_04_timeout_raises_geo_unavailable() -> None:
    def _boom(url: str) -> str:
        del url
        raise TimeoutError("timeout")

    client = NominatimGeoClient(transport=_boom)
    with pytest.raises(AppError) as exc_info:
        client.search_cities("Rome")
    assert exc_info.value.status_code == 502
    assert exc_info.value.code == "GEO_UNAVAILABLE"


def test_trip_u_04_network_error_raises_geo_unavailable() -> None:
    def _boom(url: str) -> str:
        del url
        raise OSError("network down")

    client = NominatimGeoClient(transport=_boom)
    with pytest.raises(AppError) as exc_info:
        client.search_cities("Rome")
    assert exc_info.value.code == "GEO_UNAVAILABLE"


def test_trip_u_04_invalid_json_raises_geo_unavailable() -> None:
    def _broken(url: str) -> str:
        del url
        return "<html>not json</html>"

    client = NominatimGeoClient(transport=_broken)
    with pytest.raises(AppError) as exc_info:
        client.search_cities("Rome")
    assert exc_info.value.code == "GEO_UNAVAILABLE"
