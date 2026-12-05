"""Заглушки схем модуля `trips` (красный коммит T-010..T-012).

Реализация валидаторов и моделей добавляется в зелёном коммите.
"""

from __future__ import annotations

from datetime import date

TITLE_MESSAGE = "Название поездки должно содержать от 1 до 100 символов"
DATE_FORMAT_MESSAGE = "Некорректная дата. Укажите дату в формате ГГГГ-ММ-ДД"
DATE_ORDER_MESSAGE = "Дата окончания должна быть не раньше даты начала"
DATE_SPAN_MESSAGE = "Продолжительность поездки должна быть от 1 до 60 дней"

_NOT_IMPLEMENTED = "Валидация модуля trips ещё не реализована"


def normalize_title(value: str) -> str:
    raise NotImplementedError(_NOT_IMPLEMENTED)


def parse_trip_date(value: str) -> date:
    raise NotImplementedError(_NOT_IMPLEMENTED)


def validate_date_range(start: date, end: date) -> None:
    raise NotImplementedError(_NOT_IMPLEMENTED)


def generate_days(start: date, end: date) -> list[date]:
    raise NotImplementedError(_NOT_IMPLEMENTED)
