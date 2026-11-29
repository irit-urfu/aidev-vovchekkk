from __future__ import annotations

import json
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.shared.errors import AppError
from backend.app.shared.json_depth import (
    MAX_JSON_DEPTH,
    check_body_size,
    check_json_depth,
    json_depth,
)
from backend.app.shared.poi_token import sign_poi_token, verify_poi_token
from tests.helpers.db import TEST_TABLES, connect

POI_SECRET = "test-poi-secret-value-0123456789"


def _nested_payload(levels: int) -> dict[str, Any]:
    root: dict[str, Any] = {}
    current = root
    for _ in range(max(levels - 1, 0)):
        child: dict[str, Any] = {}
        current["next"] = child
        current = child
    return root


def test_health_live() -> None:
    client = TestClient(create_app())
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-Id"]


def test_json_depth_limits() -> None:
    assert json_depth({"a": 1}) == 1
    assert json_depth(_nested_payload(MAX_JSON_DEPTH)) == MAX_JSON_DEPTH
    check_json_depth(_nested_payload(MAX_JSON_DEPTH))
    with pytest.raises(AppError) as error:
        check_json_depth(_nested_payload(MAX_JSON_DEPTH + 1))
    assert error.value.code == "VALIDATION_FAILED"


def test_json_body_limits_in_middleware() -> None:
    app = create_app()

    @app.post("/_test/echo")
    def echo(payload: dict[str, Any]) -> dict[str, Any]:
        return payload

    client = TestClient(app)
    too_large = json.dumps({"value": "x" * (33 * 1024)}).encode("utf-8")
    response = client.post(
        "/_test/echo",
        content=too_large,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json()["error"] == "VALIDATION_FAILED"

    too_deep = json.dumps(_nested_payload(MAX_JSON_DEPTH + 1)).encode("utf-8")
    response = client.post(
        "/_test/echo",
        content=too_deep,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json()["error"] == "VALIDATION_FAILED"

    check_body_size(32 * 1024)


def test_poi_token_roundtrip() -> None:
    token = sign_poi_token(
        {
            "osmId": "node/123",
            "name": "Колизей",
            "lat": 41.8902,
            "lon": 12.4922,
            "address": "Рим, Piazza del Colosseo, 1",
            "isOutsideCity": False,
        },
        secret=POI_SECRET,
        issued_at=1_000_000,
    )
    data = verify_poi_token(token, secret=POI_SECRET, now=1_000_100)
    assert data.osm_id == "node/123"
    assert data.name == "Колизей"
    assert data.lat == pytest.approx(41.8902)
    assert data.lon == pytest.approx(12.4922)
    assert data.address == "Рим, Piazza del Colosseo, 1"
    assert data.is_outside_city is False


def test_poi_token_rejects_expired_and_tampered() -> None:
    token = sign_poi_token(
        {"osmId": "node/1", "name": "Пантеон", "lat": 41.8986, "lon": 12.4768},
        secret=POI_SECRET,
        issued_at=1_000_000,
    )
    with pytest.raises(AppError) as expired:
        verify_poi_token(token, secret=POI_SECRET, now=1_000_000 + 86401)
    assert expired.value.code == "INVALID_POI_TOKEN"

    with pytest.raises(AppError) as tampered:
        verify_poi_token(token, secret="another-secret-value-0123456789", now=1_000_100)
    assert tampered.value.code == "INVALID_POI_TOKEN"


def test_database_schema_has_all_tables() -> None:
    try:
        conn = connect()
    except psycopg.OperationalError:
        pytest.skip("Тестовая БД недоступна")
    try:
        rows = conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
        ).fetchall()
    finally:
        conn.close()
    existing = {str(row[0]) for row in rows}
    assert set(TEST_TABLES) <= existing
