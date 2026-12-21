"""Модульные тесты HTTP-клиента Overpass: фолбэк зеркал и User-Agent (ФТ-35, НФТ-25)."""

from __future__ import annotations

import json
import urllib.error
from typing import Any

import pytest

from backend.app.modules.map_places import overpass_client
from backend.app.modules.map_places.overpass_client import HttpOverpassClient
from backend.app.modules.map_places.schemas import Bbox
from backend.app.shared.errors import AppError

BBOX = Bbox(min_lon=12.47, min_lat=41.89, max_lon=12.52, max_lat=41.92)


class _FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def _payload() -> bytes:
    return json.dumps(
        {
            "elements": [
                {
                    "type": "node",
                    "id": 42,
                    "lat": 41.9,
                    "lon": 12.5,
                    "tags": {"name": "Test POI"},
                }
            ]
        }
    ).encode("utf-8")


def _patch_urlopen(monkeypatch: pytest.MonkeyPatch, handler: Any) -> None:
    monkeypatch.setattr(overpass_client.urllib.request, "urlopen", handler)


def test_falls_back_to_next_mirror_on_network_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_urlopen(request: Any, timeout: float | None = None) -> _FakeResponse:
        calls.append(request.full_url)
        if len(calls) == 1:
            raise urllib.error.URLError("первое зеркало недоступно")
        return _FakeResponse(_payload())

    _patch_urlopen(monkeypatch, fake_urlopen)
    pois = HttpOverpassClient().search_pois(BBOX)
    assert [poi.name for poi in pois] == ["Test POI"]
    assert calls == list(overpass_client.OVERPASS_URLS[:2])


def test_falls_back_when_mirror_returns_html_error_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_urlopen(request: Any, timeout: float | None = None) -> _FakeResponse:
        calls.append(request.full_url)
        if len(calls) == 1:
            return _FakeResponse(b"<html>Error: runtime error: osm3s_osm_base</html>")
        return _FakeResponse(_payload())

    _patch_urlopen(monkeypatch, fake_urlopen)
    pois = HttpOverpassClient().search_pois(BBOX)
    assert [poi.name for poi in pois] == ["Test POI"]
    assert len(calls) == 2


def test_raises_unavailable_when_all_mirrors_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_urlopen(request: Any, timeout: float | None = None) -> _FakeResponse:
        raise urllib.error.URLError("down")

    _patch_urlopen(monkeypatch, fake_urlopen)
    with pytest.raises(AppError) as exc:
        HttpOverpassClient().search_pois(BBOX)
    assert exc.value.status_code == 502
    assert exc.value.code == "OVERPASS_UNAVAILABLE"


def test_sends_user_agent_header(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, str] = {}

    def fake_urlopen(request: Any, timeout: float | None = None) -> _FakeResponse:
        captured.update({key.lower(): value for key, value in request.header_items()})
        return _FakeResponse(_payload())

    _patch_urlopen(monkeypatch, fake_urlopen)
    HttpOverpassClient().search_pois(BBOX)
    assert captured.get("user-agent") == overpass_client.USER_AGENT
