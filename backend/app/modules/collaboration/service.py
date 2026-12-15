"""Бизнес-логика модуля `collaboration` (ФТ-18..ФТ-27, БП-2, БП-3, БП-4)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from backend.app.modules.collaboration import repository
from backend.app.modules.collaboration.schemas import (
    INVITE_TTL_DAYS,
    MAX_TRIP_MEMBERS,
    IncomingInviteItem,
    IncomingInvitesResponse,
    InviteCreateRequest,
    InviteResponse,
    InviteStatusResponse,
    MemberItem,
    MembersResponse,
    PendingInviteItem,
    check_capacity,
    ensure_pending,
)
from backend.app.shared.auth import AuthContext, TripMemberContext
from backend.app.shared.db import with_tx
from backend.app.shared.errors import AppError

_USER_NOT_FOUND_MESSAGE = "Пользователь с таким логином не найден"
_SELF_INVITE_MESSAGE = "Нельзя пригласить самого себя"
_ALREADY_MEMBER_MESSAGE = "Пользователь уже состоит в поездке или уже приглашён"
_INVITE_NOT_FOUND_MESSAGE = "Приглашение не найдено"
_FORBIDDEN_MESSAGE = "Недостаточно прав для этого действия"
_OWNER_CANNOT_LEAVE_MESSAGE = "Владелец не может покинуть поездку. Удалите поездку целиком"
_CANNOT_REMOVE_OWNER_MESSAGE = "Нельзя исключить владельца поездки"
_MEMBER_NOT_FOUND_MESSAGE = "Участник не найден"


def _is_expired(expires_at: datetime) -> bool:
    return expires_at <= datetime.now(timezone.utc)


def create_invite(owner: TripMemberContext, payload: InviteCreateRequest) -> InviteResponse:
    """Создаёт приглашение по логину с проверкой вместимости (ФТ-18, ФТ-20, БП-3)."""
    with with_tx() as conn:
        target = repository.find_user_by_login(conn, payload.login)
        if target is None:
            raise AppError(404, "USER_NOT_FOUND", _USER_NOT_FOUND_MESSAGE)
        if target.id == owner.user_id:
            raise AppError(400, "VALIDATION_FAILED", _SELF_INVITE_MESSAGE)
        if repository.is_member(conn, owner.trip_id, target.id):
            raise AppError(409, "ALREADY_MEMBER_OR_PENDING", _ALREADY_MEMBER_MESSAGE)
        if repository.find_pending_invite_for(conn, owner.trip_id, target.id) is not None:
            raise AppError(409, "ALREADY_MEMBER_OR_PENDING", _ALREADY_MEMBER_MESSAGE)
        member_count = repository.count_members(conn, owner.trip_id)
        pending_count = repository.count_pending_invites(conn, owner.trip_id)
        check_capacity(member_count, pending_count + 1)
        invite_id = uuid4()
        repository.insert_invite(
            conn,
            invite_id=invite_id,
            trip_id=owner.trip_id,
            inviter_id=owner.user_id,
            invitee_id=target.id,
            ttl_days=INVITE_TTL_DAYS,
        )
    return InviteResponse(
        id=str(invite_id),
        trip_id=str(owner.trip_id),
        invitee_login=target.login,
        status="pending",
    )


def list_members(member: TripMemberContext) -> MembersResponse:
    """Состав поездки; активные приглашения видны только владельцу (ФТ-24)."""
    with with_tx() as conn:
        repository.expire_stale_invites_for_trip(conn, member.trip_id)
        rows = repository.list_members(conn, member.trip_id)
        invites = None
        if member.role == "owner":
            pending = repository.list_pending_invites(conn, member.trip_id)
            invites = [
                PendingInviteItem(id=str(row.id), invitee_login=row.invitee_login, status=row.status)
                for row in pending
            ]
    return MembersResponse(
        members=[
            MemberItem(user_id=str(row.user_id), login=row.login, role=row.role)
            for row in rows
        ],
        invites=invites,
    )


def list_incoming_invites(user: AuthContext) -> IncomingInvitesResponse:
    """Список входящих активных приглашений текущего пользователя (ФТ-24a, ФТ-19)."""
    with with_tx() as conn:
        repository.expire_stale_invites(conn, invitee_id=user.user_id)
        rows = repository.list_incoming_invites(conn, user.user_id)
    return IncomingInvitesResponse(
        items=[
            IncomingInviteItem(
                invite_id=str(row.invite_id),
                trip_id=str(row.trip_id),
                trip_title=row.trip_title,
                city=row.city,
                start_date=row.start_date,
                end_date=row.end_date,
                owner_login=row.owner_login,
                expires_at=row.expires_at,
            )
            for row in rows
        ]
    )


def _resolve_invite(conn: Any, invite_id: UUID) -> repository.InviteRow:
    invite = repository.get_invite_for_update(conn, invite_id)
    if invite is None:
        raise AppError(404, "NOT_FOUND", _INVITE_NOT_FOUND_MESSAGE)
    return invite


def accept_invite(user: AuthContext, invite_id: UUID) -> InviteStatusResponse:
    """Принимает приглашение и добавляет участника с ролью `editor` (ФТ-21, ФТ-19)."""
    with with_tx() as conn:
        invite = _resolve_invite(conn, invite_id)
        if invite.invitee_id != user.user_id:
            raise AppError(403, "FORBIDDEN", _FORBIDDEN_MESSAGE)
        if invite.status == "pending" and _is_expired(invite.expires_at):
            repository.update_invite_status(conn, invite_id, "expired")
            raise AppError(409, "INVITE_NOT_PENDING", "Приглашение истекло")
        ensure_pending(invite.status)
        if repository.count_members(conn, invite.trip_id) + 1 > MAX_TRIP_MEMBERS:
            raise AppError(409, "MEMBER_LIMIT_EXCEEDED", "Лимит участников поездки исчерпан")
        repository.insert_member(
            conn, trip_id=invite.trip_id, user_id=user.user_id, role="editor"
        )
        repository.update_invite_status(conn, invite_id, "accepted")
    return InviteStatusResponse(id=str(invite_id), status="accepted")


def reject_invite(user: AuthContext, invite_id: UUID) -> InviteStatusResponse:
    """Отклоняет приглашение (ФТ-22, ФТ-19)."""
    with with_tx() as conn:
        invite = _resolve_invite(conn, invite_id)
        if invite.invitee_id != user.user_id:
            raise AppError(403, "FORBIDDEN", _FORBIDDEN_MESSAGE)
        if invite.status == "pending" and _is_expired(invite.expires_at):
            repository.update_invite_status(conn, invite_id, "expired")
            raise AppError(409, "INVITE_NOT_PENDING", "Приглашение истекло")
        ensure_pending(invite.status)
        repository.update_invite_status(conn, invite_id, "rejected")
    return InviteStatusResponse(id=str(invite_id), status="rejected")


def revoke_invite(user: AuthContext, invite_id: UUID) -> InviteStatusResponse:
    """Отзывает приглашение владельцем поездки (ФТ-23, ФТ-19)."""
    with with_tx() as conn:
        invite = _resolve_invite(conn, invite_id)
        if repository.get_member_role(conn, invite.trip_id, user.user_id) != "owner":
            raise AppError(403, "FORBIDDEN", _FORBIDDEN_MESSAGE)
        if invite.status == "pending" and _is_expired(invite.expires_at):
            repository.update_invite_status(conn, invite_id, "expired")
            raise AppError(409, "INVITE_NOT_PENDING", "Приглашение истекло")
        ensure_pending(invite.status)
        repository.update_invite_status(conn, invite_id, "revoked")
    return InviteStatusResponse(id=str(invite_id), status="revoked")


def remove_member(owner: TripMemberContext, target_user_id: UUID) -> None:
    """Исключает участника владельцем, переводя его приглашение в `revoked` (ФТ-25)."""
    if target_user_id == owner.user_id:
        raise AppError(400, "VALIDATION_FAILED", _CANNOT_REMOVE_OWNER_MESSAGE)
    with with_tx() as conn:
        if not repository.is_member(conn, owner.trip_id, target_user_id):
            raise AppError(404, "NOT_FOUND", _MEMBER_NOT_FOUND_MESSAGE)
        repository.delete_member(conn, owner.trip_id, target_user_id)
        repository.revoke_accepted_invites(
            conn, trip_id=owner.trip_id, invitee_id=target_user_id
        )


def leave_trip(member: TripMemberContext) -> None:
    """Добровольный выход редактора; владельцу запрещён (ФТ-26)."""
    if member.role == "owner":
        raise AppError(400, "OWNER_CANNOT_LEAVE", _OWNER_CANNOT_LEAVE_MESSAGE)
    with with_tx() as conn:
        repository.delete_member(conn, member.trip_id, member.user_id)
        repository.revoke_accepted_invites(
            conn, trip_id=member.trip_id, invitee_id=member.user_id
        )
