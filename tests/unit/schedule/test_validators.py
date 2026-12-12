from __future__ import annotations

from datetime import date

import pytest

from backend.app.shared.errors import AppError
from backend.app.shared.poi_token import sign_poi_token, verify_poi_token

POI_SECRET = "unit-test-poi-secret-0123456789"
TRIP_START = date(2026, 5, 15)
TRIP_END = date(2026, 5, 18)
NOW = 1_800_000_000


@pytest.mark.parametrize("value", ["00:00", "10:00", "23:59", None])
def test_sch_u_01_valid_visit_time(value: str | None) -> None:
    from backend.app.modules.schedule.schemas import validate_visit_time

    assert validate_visit_time(value) == value


@pytest.mark.parametrize("value", ["24:00", "12:60", "9:00", "10-00"])
def test_sch_u_01_invalid_visit_time(value: str) -> None:
    from backend.app.modules.schedule.schemas import validate_visit_time

    with pytest.raises(AppError) as error:
        validate_visit_time(value)
    assert error.value.status_code == 400
    assert error.value.code == "VALIDATION_FAILED"


@pytest.mark.parametrize("value", ["2026-05-15", "2026-05-18"])
def test_sch_u_02_valid_day_date(value: str) -> None:
    from backend.app.modules.schedule.schemas import validate_day_date

    assert validate_day_date(value, TRIP_START, TRIP_END) == date.fromisoformat(value)


@pytest.mark.parametrize("value", ["2026-05-14", "2026-05-19"])
def test_sch_u_02_day_date_out_of_trip_range(value: str) -> None:
    from backend.app.modules.schedule.schemas import validate_day_date

    with pytest.raises(AppError) as error:
        validate_day_date(value, TRIP_START, TRIP_END)
    assert error.value.status_code == 400
    assert error.value.code == "DATE_OUT_OF_TRIP_RANGE"


def test_sch_u_02_invalid_calendar_date() -> None:
    from backend.app.modules.schedule.schemas import validate_day_date

    with pytest.raises(AppError) as error:
        validate_day_date("2026-02-30", TRIP_START, TRIP_END)
    assert error.value.status_code == 400
    assert error.value.code == "VALIDATION_FAILED"


def _signed_token(issued_at: int) -> str:
    return sign_poi_token(
        {
            "osmId": "node/1001",
            "name": "Колизей",
            "lat": 41.8902,
            "lon": 12.4922,
            "address": "Рим, Piazza del Colosseo, 1",
            "isOutsideCity": False,
        },
        secret=POI_SECRET,
        issued_at=issued_at,
    )


def test_sch_u_03_valid_poi_token() -> None:
    data = verify_poi_token(_signed_token(NOW - 300), secret=POI_SECRET, now=NOW)
    assert data.osm_id == "node/1001"
    assert data.name == "Колизей"
    assert data.lat == pytest.approx(41.8902)
    assert data.lon == pytest.approx(12.4922)
    assert data.address == "Рим, Piazza del Colosseo, 1"
    assert data.is_outside_city is False


def test_sch_u_03_tampered_poi_token() -> None:
    payload_b64, signature_b64 = _signed_token(NOW - 300).split(".", 1)
    replacement = "A" if signature_b64[0] != "A" else "B"
    tampered = f"{payload_b64}.{replacement}{signature_b64[1:]}"
    with pytest.raises(AppError) as error:
        verify_poi_token(tampered, secret=POI_SECRET, now=NOW)
    assert error.value.status_code == 400
    assert error.value.code == "INVALID_POI_TOKEN"


def test_sch_u_03_expired_poi_token() -> None:
    with pytest.raises(AppError) as error:
        verify_poi_token(_signed_token(NOW - 86460), secret=POI_SECRET, now=NOW)
    assert error.value.status_code == 400
    assert error.value.code == "INVALID_POI_TOKEN"
