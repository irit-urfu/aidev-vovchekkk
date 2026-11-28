from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend.app.modules.schedule import service
from backend.app.modules.schedule.schemas import (
    AddActivityRequest,
    ReorderActivitiesRequest,
    UpdateActivityRequest,
)
from backend.app.shared.auth import TripMemberContext, require_trip_member
from backend.app.shared.csrf import require_csrf

router = APIRouter(prefix="/api/v1/trips", tags=["schedule"])


def _dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(by_alias=True, mode="json")


@router.get("/{trip_id}/days/{day_date}")
def get_day(
    day_date: str,
    member: TripMemberContext = Depends(require_trip_member()),
) -> dict[str, Any]:
    return _dump(service.get_day(member.trip_id, day_date))


@router.post("/{trip_id}/days/{day_date}/activities", status_code=201)
def add_activity(
    day_date: str,
    payload: AddActivityRequest,
    member: TripMemberContext = Depends(require_trip_member()),
    _: None = Depends(require_csrf),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> JSONResponse:
    status_code, response = service.add_activity(
        member.user_id,
        member.trip_id,
        day_date,
        payload,
        idempotency_key,
    )
    return JSONResponse(status_code=status_code, content=_dump(response))


@router.put("/{trip_id}/days/{day_date}/activities/reorder")
def reorder_activities(
    day_date: str,
    payload: ReorderActivitiesRequest,
    member: TripMemberContext = Depends(require_trip_member()),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    return _dump(service.reorder_activities(member.trip_id, day_date, payload))


@router.patch("/{trip_id}/days/{day_date}/activities/{activity_id}")
def update_activity(
    day_date: str,
    activity_id: UUID,
    payload: UpdateActivityRequest,
    member: TripMemberContext = Depends(require_trip_member()),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    return _dump(
        service.update_activity(member.trip_id, day_date, activity_id, payload)
    )


@router.delete("/{trip_id}/days/{day_date}/activities/{activity_id}")
def delete_activity(
    day_date: str,
    activity_id: UUID,
    expected_day_version: int = Query(alias="expectedDayVersion", ge=1),
    member: TripMemberContext = Depends(require_trip_member()),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    return _dump(
        service.delete_activity(
            member.trip_id,
            day_date,
            activity_id,
            expected_day_version,
        )
    )
