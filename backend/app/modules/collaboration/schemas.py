"""Pydantic-схемы и валидаторы модуля `collaboration` (ФТ-18..ФТ-27, docs/api.md §2.3)."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, field_validator
from pydantic.alias_generators import to_camel

from backend.app.shared.errors import AppError

MAX_TRIP_MEMBERS = 20
INVITE_TTL_DAYS = 30
MAX_INVITE_LOGIN_LENGTH = 30

_CAPACITY_MESSAGE = (
    "В поездке может быть не более 20 участников вместе с активными приглашениями"
)
_NOT_PENDING_MESSAGE = "Приглашение уже неактивно"
_LOGIN_MESSAGE = "Логин должен содержать от 1 до 30 символов"


def check_capacity(member_count: int, pending_count: int) -> None:
    """Проверяет формулу вместимости `1 + M + P <= 20` (ФТ-18, БП-3)."""
    if member_count + pending_count > MAX_TRIP_MEMBERS:
        raise AppError(409, "MEMBER_LIMIT_EXCEEDED", _CAPACITY_MESSAGE)


def ensure_pending(status: str) -> None:
    """Проверяет, что приглашение в статусе `pending` (FSM, ФТ-19)."""
    if status != "pending":
        raise AppError(409, "INVITE_NOT_PENDING", _NOT_PENDING_MESSAGE)


class StrictRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel)


class ResponseModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)


class InviteCreateRequest(StrictRequestModel):
    login: str

    @field_validator("login")
    @classmethod
    def _login(cls, value: str) -> str:
        stripped = value.strip()
        if not 1 <= len(stripped) <= MAX_INVITE_LOGIN_LENGTH:
            raise ValueError(_LOGIN_MESSAGE)
        return stripped


class InviteResponse(ResponseModel):
    id: str
    trip_id: str
    invitee_login: str
    status: str


class MemberItem(ResponseModel):
    user_id: str
    login: str
    role: str


class PendingInviteItem(ResponseModel):
    id: str
    invitee_login: str
    status: str


class MembersResponse(ResponseModel):
    members: list[MemberItem]
    invites: list[PendingInviteItem] | None


class IncomingInviteItem(ResponseModel):
    invite_id: str
    trip_id: str
    trip_title: str
    city: str
    start_date: date
    end_date: date
    owner_login: str
    expires_at: datetime


class IncomingInvitesResponse(ResponseModel):
    items: list[IncomingInviteItem]


class InviteStatusResponse(ResponseModel):
    id: str
    status: str
