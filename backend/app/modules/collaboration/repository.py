"""Параметризованные SQL-запросы модуля `collaboration` (НФТ-7)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, cast
from uuid import UUID

from psycopg import Connection


@dataclass(frozen=True, slots=True)
class UserRow:
    id: UUID
    login: str


@dataclass(frozen=True, slots=True)
class MemberRow:
    user_id: UUID
    login: str
    role: str


@dataclass(frozen=True, slots=True)
class PendingInviteRow:
    id: UUID
    invitee_login: str
    status: str


@dataclass(frozen=True, slots=True)
class IncomingInviteRow:
    invite_id: UUID
    trip_id: UUID
    trip_title: str
    city: str
    start_date: date
    end_date: date
    owner_login: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class InviteRow:
    id: UUID
    trip_id: UUID
    inviter_id: UUID
    invitee_id: UUID
    status: str
    expires_at: datetime


def find_user_by_login(conn: Connection[Any], login: str) -> UserRow | None:
    row = conn.execute(
        "SELECT id, login FROM users WHERE LOWER(login) = LOWER(%s)",
        (login,),
    ).fetchone()
    if row is None:
        return None
    return UserRow(id=row[0], login=str(row[1]))


def get_member_role(conn: Connection[Any], trip_id: UUID, user_id: UUID) -> str | None:
    row = conn.execute(
        "SELECT role FROM trip_members WHERE trip_id = %s AND user_id = %s",
        (trip_id, user_id),
    ).fetchone()
    return None if row is None else cast(str, row[0])


def is_member(conn: Connection[Any], trip_id: UUID, user_id: UUID) -> bool:
    return get_member_role(conn, trip_id, user_id) is not None


def count_members(conn: Connection[Any], trip_id: UUID) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM trip_members WHERE trip_id = %s",
        (trip_id,),
    ).fetchone()
    return 0 if row is None else int(row[0])


def count_pending_invites(conn: Connection[Any], trip_id: UUID) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM trip_invites WHERE trip_id = %s AND status = 'pending'",
        (trip_id,),
    ).fetchone()
    return 0 if row is None else int(row[0])


def find_pending_invite_for(
    conn: Connection[Any], trip_id: UUID, invitee_id: UUID
) -> UUID | None:
    row = conn.execute(
        "SELECT id FROM trip_invites "
        "WHERE trip_id = %s AND invitee_id = %s AND status = 'pending'",
        (trip_id, invitee_id),
    ).fetchone()
    return None if row is None else cast(UUID, row[0])


def insert_invite(
    conn: Connection[Any],
    *,
    invite_id: UUID,
    trip_id: UUID,
    inviter_id: UUID,
    invitee_id: UUID,
    ttl_days: int,
) -> None:
    conn.execute(
        "INSERT INTO trip_invites (id, trip_id, inviter_id, invitee_id, status, expires_at) "
        "VALUES (%s, %s, %s, %s, 'pending', NOW() + (%s || ' days')::interval)",
        (invite_id, trip_id, inviter_id, invitee_id, str(ttl_days)),
    )


def expire_stale_invites(conn: Connection[Any], *, invitee_id: UUID) -> None:
    conn.execute(
        "UPDATE trip_invites SET status = 'expired', updated_at = NOW() "
        "WHERE invitee_id = %s AND status = 'pending' AND expires_at < NOW()",
        (invitee_id,),
    )


def expire_stale_invites_for_trip(conn: Connection[Any], trip_id: UUID) -> None:
    conn.execute(
        "UPDATE trip_invites SET status = 'expired', updated_at = NOW() "
        "WHERE trip_id = %s AND status = 'pending' AND expires_at < NOW()",
        (trip_id,),
    )


def list_members(conn: Connection[Any], trip_id: UUID) -> list[MemberRow]:
    rows = conn.execute(
        "SELECT m.user_id, u.login, m.role "
        "FROM trip_members m JOIN users u ON u.id = m.user_id "
        "WHERE m.trip_id = %s ORDER BY m.joined_at ASC",
        (trip_id,),
    ).fetchall()
    return [
        MemberRow(user_id=row[0], login=str(row[1]), role=str(row[2])) for row in rows
    ]


def list_pending_invites(conn: Connection[Any], trip_id: UUID) -> list[PendingInviteRow]:
    rows = conn.execute(
        "SELECT i.id, u.login, i.status "
        "FROM trip_invites i JOIN users u ON u.id = i.invitee_id "
        "WHERE i.trip_id = %s AND i.status = 'pending' ORDER BY i.created_at ASC",
        (trip_id,),
    ).fetchall()
    return [
        PendingInviteRow(id=row[0], invitee_login=str(row[1]), status=str(row[2]))
        for row in rows
    ]


def list_incoming_invites(
    conn: Connection[Any], invitee_id: UUID
) -> list[IncomingInviteRow]:
    rows = conn.execute(
        "SELECT i.id, i.trip_id, t.title, t.city_name, t.start_date, t.end_date, u.login, i.expires_at "
        "FROM trip_invites i "
        "JOIN trips t ON t.id = i.trip_id "
        "JOIN users u ON u.id = i.inviter_id "
        "WHERE i.invitee_id = %s AND i.status = 'pending' "
        "ORDER BY i.created_at DESC",
        (invitee_id,),
    ).fetchall()
    return [
        IncomingInviteRow(
            invite_id=row[0],
            trip_id=row[1],
            trip_title=str(row[2]),
            city=str(row[3]),
            start_date=row[4],
            end_date=row[5],
            owner_login=str(row[6]),
            expires_at=row[7],
        )
        for row in rows
    ]


def get_invite_for_update(conn: Connection[Any], invite_id: UUID) -> InviteRow | None:
    row = conn.execute(
        "SELECT id, trip_id, inviter_id, invitee_id, status, expires_at "
        "FROM trip_invites WHERE id = %s FOR UPDATE",
        (invite_id,),
    ).fetchone()
    if row is None:
        return None
    return InviteRow(
        id=row[0],
        trip_id=row[1],
        inviter_id=row[2],
        invitee_id=row[3],
        status=str(row[4]),
        expires_at=row[5],
    )


def update_invite_status(conn: Connection[Any], invite_id: UUID, status: str) -> None:
    conn.execute(
        "UPDATE trip_invites SET status = %s, updated_at = NOW() WHERE id = %s",
        (status, invite_id),
    )


def insert_member(
    conn: Connection[Any], *, trip_id: UUID, user_id: UUID, role: str
) -> None:
    conn.execute(
        "INSERT INTO trip_members (trip_id, user_id, role) VALUES (%s, %s, %s)",
        (trip_id, user_id, role),
    )


def delete_member(conn: Connection[Any], trip_id: UUID, user_id: UUID) -> None:
    conn.execute(
        "DELETE FROM trip_members WHERE trip_id = %s AND user_id = %s",
        (trip_id, user_id),
    )


def revoke_accepted_invites(
    conn: Connection[Any], *, trip_id: UUID, invitee_id: UUID
) -> None:
    conn.execute(
        "UPDATE trip_invites SET status = 'revoked', updated_at = NOW() "
        "WHERE trip_id = %s AND invitee_id = %s AND status = 'accepted'",
        (trip_id, invitee_id),
    )
