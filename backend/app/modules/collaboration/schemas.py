"""Pydantic-схемы и валидаторы модуля `collaboration` (ФТ-18..ФТ-27, docs/api.md §2.3).

Красный коммит ДЗ 10: валидаторы объявлены, но поведение отсутствует.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

MAX_TRIP_MEMBERS = 20
INVITE_TTL_DAYS = 30
MAX_INVITE_LOGIN_LENGTH = 30


def check_capacity(member_count: int, pending_count: int) -> None:
    """Проверяет формулу вместимости `1 + M + P <= 20` (ФТ-18, БП-3)."""
    raise NotImplementedError


def ensure_pending(status: str) -> None:
    """Проверяет, что приглашение в статусе `pending` (FSM, ФТ-19)."""
    raise NotImplementedError


class StrictRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel)


class InviteCreateRequest(StrictRequestModel):
    login: str
