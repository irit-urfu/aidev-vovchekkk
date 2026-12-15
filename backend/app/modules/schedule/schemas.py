from __future__ import annotations

import re
from datetime import date
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

from backend.app.shared.errors import AppError

VISIT_TIME_PATTERN = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
DAY_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_VISIT_TIME_MESSAGE = "Некорректное время посещения. Укажите время в формате ЧЧ:ММ"
_DAY_DATE_FORMAT_MESSAGE = "Некорректная дата. Укажите дату в формате ГГГГ-ММ-ДД"
_DAY_DATE_RANGE_MESSAGE = "Дата вне диапазона дат поездки"
_SOURCE_MESSAGE = "Укажите ровно одно из полей: placeId или poiToken"


def validation_failed(field: str, message: str) -> AppError:
    """Формирует `400 VALIDATION_FAILED` с массивом `fields` по `docs/api.md` §0."""
    return AppError(
        400,
        "VALIDATION_FAILED",
        message,
        {"fields": [{"field": field, "message": message}]},
    )


def validate_visit_time(value: str | None) -> str | None:
    """Проверяет время посещения в формате `HH:mm` (00:00–23:59) без конвертации часового пояса."""
    if value is None:
        return None
    if not VISIT_TIME_PATTERN.fullmatch(value):
        raise validation_failed("visitTime", _VISIT_TIME_MESSAGE)
    return value


def validate_day_date(value: str, start_date: date, end_date: date) -> date:
    """Проверяет дату дня `YYYY-MM-DD` и её попадание в диапазон дат поездки."""
    if not DAY_DATE_PATTERN.fullmatch(value):
        raise validation_failed("date", _DAY_DATE_FORMAT_MESSAGE)
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise validation_failed("date", _DAY_DATE_FORMAT_MESSAGE) from None
    if parsed < start_date or parsed > end_date:
        raise AppError(400, "DATE_OUT_OF_TRIP_RANGE", _DAY_DATE_RANGE_MESSAGE)
    return parsed


class StrictRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel)


class AddActivityRequest(StrictRequestModel):
    place_id: UUID | None = None
    poi_token: str | None = None
    visit_time: str | None = None
    expected_day_version: int = Field(ge=0)

    @model_validator(mode="after")
    def _exactly_one_source(self) -> Self:
        if (self.place_id is None) == (self.poi_token is None):
            raise ValueError(_SOURCE_MESSAGE)
        return self


class ReorderActivitiesRequest(StrictRequestModel):
    expected_day_version: int = Field(ge=1)
    activity_ids: list[UUID] = Field(min_length=1)


class UpdateActivityRequest(StrictRequestModel):
    expected_day_version: int = Field(ge=1)
    visit_time: str | None


class ActivityItem(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    id: UUID
    place_id: UUID
    sort_order: int
    visit_time: str | None
    place_name: str
    origin: str
    lat: float
    lon: float
    address: str | None
    is_outside_city: bool


class DayResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    trip_id: UUID
    day_date: date
    day_version: int
    activities: list[ActivityItem]


class ActivityMutationResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    day_version: int
    activity: ActivityItem
