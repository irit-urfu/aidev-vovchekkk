"""HTTP-роутер модуля `collaboration` (docs/api.md §2.3).

Красный коммит ДЗ 10: эндпоинты возвращают 501 Not Implemented.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends

from backend.app.modules.collaboration.schemas import InviteCreateRequest
from backend.app.shared.auth import AuthContext, require_auth, require_trip_member
from backend.app.shared.csrf import require_csrf
from backend.app.shared.errors import AppError

router = APIRouter(prefix="/api/v1", tags=["collaboration"])

_NOT_IMPLEMENTED = "Модуль совместной работы ещё не реализован"


def _not_implemented() -> AppError:
    return AppError(501, "NOT_IMPLEMENTED", _NOT_IMPLEMENTED)


@router.post("/trips/{trip_id}/invites", status_code=201)
def create_invite(
    trip_id: UUID,
    payload: InviteCreateRequest,
    member: object = Depends(require_trip_member(roles=("owner",))),
    _csrf: None = Depends(require_csrf),
) -> None:
    del trip_id, payload, member, _csrf
    raise _not_implemented()


@router.get("/trips/{trip_id}/members")
def list_members(
    trip_id: UUID,
    member: object = Depends(require_trip_member()),
) -> None:
    del trip_id, member
    raise _not_implemented()


@router.delete("/trips/{trip_id}/members/me", status_code=204)
def leave_trip(
    trip_id: UUID,
    member: object = Depends(require_trip_member()),
    _csrf: None = Depends(require_csrf),
) -> None:
    del trip_id, member, _csrf
    raise _not_implemented()


@router.delete("/trips/{trip_id}/members/{user_id}", status_code=204)
def remove_member(
    trip_id: UUID,
    user_id: UUID,
    member: object = Depends(require_trip_member(roles=("owner",))),
    _csrf: None = Depends(require_csrf),
) -> None:
    del trip_id, user_id, member, _csrf
    raise _not_implemented()


@router.get("/invites")
def list_incoming_invites(auth: AuthContext = Depends(require_auth)) -> None:
    del auth
    raise _not_implemented()


@router.post("/invites/{invite_id}/accept")
def accept_invite(
    invite_id: UUID,
    auth: AuthContext = Depends(require_auth),
    _csrf: None = Depends(require_csrf),
) -> None:
    del invite_id, auth, _csrf
    raise _not_implemented()


@router.post("/invites/{invite_id}/reject")
def reject_invite(
    invite_id: UUID,
    auth: AuthContext = Depends(require_auth),
    _csrf: None = Depends(require_csrf),
) -> None:
    del invite_id, auth, _csrf
    raise _not_implemented()


@router.post("/invites/{invite_id}/revoke")
def revoke_invite(
    invite_id: UUID,
    auth: AuthContext = Depends(require_auth),
    _csrf: None = Depends(require_csrf),
) -> None:
    del invite_id, auth, _csrf
    raise _not_implemented()
