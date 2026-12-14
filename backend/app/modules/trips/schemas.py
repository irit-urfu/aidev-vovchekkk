"""Pydantic-схемы и валидаторы модуля `trips` (ФТ-9..ФТ-14, docs/api.md §2.2)."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

MIN_TITLE_LENGTH = 1
MAX_TITLE_LENGTH = 100
MAX_CITY_NAME_LENGTH = 200
MAX_TRIP_DAYS = 60
MAX_TRIP_SPAN_DAYS = MAX_TRIP_DAYS - 1

TITLE_MESSAGE = "Название поездки должно содержать от 1 до 100 символов"
CITY_NAME_MESSAGE = "Название города должно содержать от 1 до 200 символов"
CITY_COORD_MESSAGE = "Некорректные координаты города"
DATE_FORMAT_MESSAGE = "Некорректная дата. Укажите дату в формате ГГГГ-ММ-ДД"
DATE_ORDER_MESSAGE = "Дата окончания должна быть не раньше даты начала"
DATE_SPAN_MESSAGE = "Продолжительность поездки должна быть от 1 до 60 дней"


def normalize_title(value: str) -> str:
    """Проверяет название поездки (1..100 символов) и обрезает краевые пробелы (ФТ-9)."""
    stripped = value.strip()
    if not MIN_TITLE_LENGTH <= len(stripped) <= MAX_TITLE_LENGTH:
        raise ValueError(TITLE_MESSAGE)
    return stripped


def normalize_city_name(value: str) -> str:
    """Проверяет название города (1..200 символов) и обрезает краевые пробелы (ФТ-9)."""
    stripped = value.strip()
    if not 1 <= len(stripped) <= MAX_CITY_NAME_LENGTH:
        raise ValueError(CITY_NAME_MESSAGE)
    return stripped


def parse_trip_date(value: str) -> date:
    """Разбирает дату строго в формате `YYYY-MM-DD` (ФТ-10)."""
    if not DATE_PATTERN.fullmatch(value):
        raise ValueError(DATE_FORMAT_MESSAGE)
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(DATE_FORMAT_MESSAGE) from None


def validate_date_range(start: date, end: date) -> None:
    """Проверяет `start <= end` и длительность 1..60 календарных дней (ФТ-10, БП-1)."""
    if start > end:
        raise ValueError(DATE_ORDER_MESSAGE)
    if (end - start).days > MAX_TRIP_SPAN_DAYS:
        raise ValueError(DATE_SPAN_MESSAGE)


def generate_days(start: date, end: date) -> list[date]:
    """Формирует непрерывный список календарных дат `[start, end]` (ФТ-11)."""
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def _validate_city_coords(lat: float, lon: float) -> None:
    if not -90.0 <= lat <= 90.0 or not -180.0 <= lon <= 180.0:
        raise ValueError(CITY_COORD_MESSAGE)


class StrictRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel)


class TripCreateRequest(StrictRequestModel):
    title: str
    city_name: str
    city_lat: float
    city_lon: float
    start_date: str
    end_date: str

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        return normalize_title(value)

    @field_validator("city_name")
    @classmethod
    def _city_name(cls, value: str) -> str:
        return normalize_city_name(value)

    @field_validator("start_date", "end_date")
    @classmethod
    def _date_format(cls, value: str) -> str:
        parse_trip_date(value)
        return value

    @model_validator(mode="after")
    def _validate(self) -> Self:
        _validate_city_coords(self.city_lat, self.city_lon)
        start = parse_trip_date(self.start_date)
        end = parse_trip_date(self.end_date)
        validate_date_range(start, end)
        return self


class TripRenameRequest(StrictRequestModel):
    title: str
    expected_version: int = Field(ge=1)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        return normalize_title(value)


class TripCard(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    id: str
    title: str
    city_name: str
    city_lat: float
    city_lon: float
    start_date: date
    end_date: date
    version: int
    role: str
    days: list[date]


class TripListItem(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    id: str
    title: str
    city_name: str
    start_date: date
    end_date: date
    version: int
    role: str
    member_logins: list[str] = Field(default_factory=list)
    owner_login: str | None = None


class TripListResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    items: list[TripListItem]
    page: int
    total: int


class GeoCityItem(BaseModel):
    name: str
    lat: float
    lon: float


class GeoCityResponse(BaseModel):
    items: list[GeoCityItem]
