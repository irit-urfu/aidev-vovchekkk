"""Модульные тесты валидаторов модуля `trips` (TRIP-U-01..03, docs/testing.md §7)."""

from __future__ import annotations

from datetime import date

import pytest

from backend.app.modules.trips.schemas import (
    generate_days,
    normalize_title,
    parse_trip_date,
    validate_date_range,
)


def test_trip_u_01_valid_range_four_days() -> None:
    start = parse_trip_date("2026-05-15")
    end = parse_trip_date("2026-05-18")
    validate_date_range(start, end)
    assert (end - start).days == 3


def test_trip_u_01_exactly_sixty_days_valid() -> None:
    start = parse_trip_date("2026-06-01")
    end = parse_trip_date("2026-07-30")
    validate_date_range(start, end)
    assert (end - start).days == 59


def test_trip_u_01_single_day_valid() -> None:
    start = parse_trip_date("2026-05-10")
    validate_date_range(start, start)


def test_trip_u_01_start_after_end_rejected() -> None:
    start = parse_trip_date("2026-05-18")
    end = parse_trip_date("2026-05-15")
    with pytest.raises(ValueError):
        validate_date_range(start, end)


def test_trip_u_01_sixty_one_days_rejected() -> None:
    start = parse_trip_date("2026-06-01")
    end = parse_trip_date("2026-07-31")
    with pytest.raises(ValueError):
        validate_date_range(start, end)


def test_trip_u_01_invalid_calendar_date_rejected() -> None:
    with pytest.raises(ValueError):
        parse_trip_date("2026-02-30")


def test_trip_u_01_invalid_format_rejected() -> None:
    with pytest.raises(ValueError):
        parse_trip_date("10.05.2026")
    with pytest.raises(ValueError):
        parse_trip_date("2026/05/10")


def test_trip_u_02_generates_continuous_days() -> None:
    start = parse_trip_date("2026-05-15")
    end = parse_trip_date("2026-05-18")
    assert generate_days(start, end) == [
        date(2026, 5, 15),
        date(2026, 5, 16),
        date(2026, 5, 17),
        date(2026, 5, 18),
    ]


def test_trip_u_02_single_day_range() -> None:
    day = parse_trip_date("2026-06-01")
    assert generate_days(day, day) == [date(2026, 6, 1)]


def test_trip_u_03_title_boundaries_valid() -> None:
    assert normalize_title("A") == "A"
    assert normalize_title("x" * 100) == "x" * 100


def test_trip_u_03_title_trims_whitespace() -> None:
    assert normalize_title("  Выходные в Риме  ") == "Выходные в Риме"


def test_trip_u_03_title_invalid_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_title("")
    with pytest.raises(ValueError):
        normalize_title("   ")
    with pytest.raises(ValueError):
        normalize_title("x" * 101)
