"""Модульные тесты ограничения области Overpass-запроса и fallback при отсутствии elements."""

from __future__ import annotations

import json
import urllib.parse
from typing import Any

import pytest

from backend.app.modules.map_places import overpass_client
from backend.app.modules.map_places.overpass_client import HttpOverpassClient
from backend.app.modules.map_places.schemas import Bbox


class _FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def test_clamp_bbox_shrinks_wide_viewport_around_center() -> None:
    wide = Bbox(min_lon=12.40, min_lat=41.84, max_lon=12.58, max_lat=41.95)
    clamped = HttpOverpassClient._clamp_bbox(wide)
    assert clamped.max_lat - clamped.min_lat == pytest.approx(0.04)
    assert clamped.max_lon - clamped.min_lon == pytest.approx(0.05)
    assert (clamped.min_lat + clamped.max_lat) / 2 == pytest.approx(41.895)
    assert (clamped.min_lon + clamped.max_lon) / 2 == pytest.approx(12.49)


def test_clamp_bbox_preserves_narrow_viewport() -> None:
    narrow = Bbox(min_lon=12.48, min_lat=41.89, max_lon=12.50, max_lat=41.91)
    assert HttpOverpassClient._clamp_bbox(narrow) == narrow


def test_build_query_uses_clamped_coordinates() -> None:
    wide = Bbox(min_lon=12.40, min_lat=41.84, max_lon=12.58, max_lat=41.95)
    query = HttpOverpassClient._build_query(wide)
    assert "41.875000,12.465000,41.915000,12.515000" in query


def test_falls_back_when_json_lacks_elements_key(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def fake_urlopen(request: Any, timeout: float | None = None) -> _FakeResponse:
        calls.append(request.full_url)
        if len(calls) == 1:
            return _FakeResponse(json.dumps({"version": 0.6}).encode("utf-8"))
        return _FakeResponse(
            json.dumps(
                {
                    "elements": [
                        {
                            "type": "node",
                            "id": 7,
                            "lat": 41.89,
                            "lon": 12.49,
                            "tags": {"name": "Fontana"},
                        }
                    ]
                }
            ).encode("utf-8")
        )

    monkeypatch.setattr(overpass_client.urllib.request, "urlopen", fake_urlopen)
    pois = HttpOverpassClient().search_pois(
        Bbox(min_lon=12.48, min_lat=41.89, max_lon=12.50, max_lat=41.91)
    )
    assert [poi.name for poi in pois] == ["Fontana"]
    assert len(calls) == 2
    assert urllib.parse.urlparse(calls[0]).netloc != urllib.parse.urlparse(calls[1]).netloc
