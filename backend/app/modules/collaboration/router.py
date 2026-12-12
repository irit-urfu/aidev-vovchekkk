"""HTTP-роутер модуля `collaboration` (docs/api.md §2.3)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from pydantic import BaseModel

from backend.app.modules.auth.rate_limiter import get_rate_limiter
from backend.app.modules.collaboration import service
from backend.app.modules.collaboration.schemas import InviteCreateRequest
from backend.app.shared.auth import (
    AuthContext,
    TripMemberContext,
    require_auth,
    require_trip_member,
)
from backend.app.shared.csrf import require_csrf

router = APIRouter(prefix="/api/v1", tags=["collaboration"])

INVITES_OWNER_LIMIT_RULE = "invites_owner"


def _dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(by_alias=True, mode="json")


def _rate_limit_invites(
    request: Request,
    auth: AuthContext = Depends(require_auth),
) -> None:
    """Лимит 20 приглашений в сутки от владельца (НФТ-3)."""
    del request
    get_rate_limiter().check(INVITES_OWNER_LIMIT_RULE, str(auth.user_id))


@router.post("/trips/{trip_id}/invites", status_code=201)
def create_invite(
    trip_id: UUID,
    payload: InviteCreateRequest,
    member: TripMemberContext = Depends(require_trip_member(roles=("owner",))),
    _csrf: None = Depends(require_csrf),
    _rate: None = Depends(_rate_limit_invites),
) -> dict[str, Any]:
    del trip_id, _csrf, _rate
    return _dump(service.create_invite(member, payload))


@router.get("/trips/{trip_id}/members")
def list_members(
    trip_id: UUID,
    member: TripMemberContext = Depends(require_trip_member()),
) -> dict[str, Any]:
    del trip_id
    return _dump(service.list_members(member))


@router.delete("/trips/{trip_id}/members/me", status_code=204)
def leave_trip(
    trip_id: UUID,
    member: TripMemberContext = Depends(require_trip_member()),
    _csrf: None = Depends(require_csrf),
) -> Response:
    del trip_id, _csrf
    service.leave_trip(member)
    return Response(status_code=204)


@router.delete("/trips/{trip_id}/members/{user_id}", status_code=204)
def remove_member(
    trip_id: UUID,
    user_id: UUID,
    member: TripMemberContext = Depends(require_trip_member(roles=("owner",))),
    _csrf: None = Depends(require_csrf),
) -> Response:
    del trip_id, _csrf
    service.remove_member(member, user_id)
    return Response(status_code=204)


@router.get("/invites")
def list_incoming_invites(auth: AuthContext = Depends(require_auth)) -> dict[str, Any]:
    return _dump(service.list_incoming_invites(auth))


@router.post("/invites/{invite_id}/accept")
def accept_invite(
    invite_id: UUID,
    auth: AuthContext = Depends(require_auth),
    _csrf: None = Depends(require_csrf),
) -> dict[str, Any]:
    del _csrf
    return _dump(service.accept_invite(auth, invite_id))


@router.post("/invites/{invite_id}/reject")
def reject_invite(
    invite_id: UUID,
    auth: AuthContext = Depends(require_auth),
    _csrf: None = Depends(require_csrf),
) -> dict[str, Any]:
    del _csrf
    return _dump(service.reject_invite(auth, invite_id))


@router.post("/invites/{invite_id}/revoke")
def revoke_invite(
    invite_id: UUID,
    auth: AuthContext = Depends(require_auth),
    _csrf: None = Depends(require_csrf),
) -> dict[str, Any]:
    del _csrf
    return _dump(service.revoke_invite(auth, invite_id))
