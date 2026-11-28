from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any
from uuid import UUID, uuid4

from backend.app.modules.schedule import repository
from backend.app.modules.schedule.schemas import (
    ActivityItem,
    ActivityMutationResponse,
    AddActivityRequest,
    DayResponse,
    ReorderActivitiesRequest,
    UpdateActivityRequest,
    validate_day_date,
    validate_visit_time,
    validation_failed,
)
from backend.app.shared.db import with_tx
from backend.app.shared.errors import AppError
from backend.app.shared.poi_token import PoiTokenData, verify_poi_token

MAX_ACTIVITIES_PER_DAY = 100
MAX_IDEMPOTENCY_KEY_LENGTH = 128

_DAY_CONFLICT_MESSAGE = (
    "План дня был изменён другим участником. Обновите расписание и повторите действие"
)
_LIMIT_MESSAGE = "Достигнут максимум: 100 активностей в день"
_IDEMPOTENCY_CONFLICT_MESSAGE = "Запрос с этим Idempotency-Key уже обработан с другими данными"
_IDEMPOTENCY_KEY_MESSAGE = (
    "Заголовок Idempotency-Key должен содержать от 1 до 128 символов"
)
_IDEMPOTENCY_REQUIRED_MESSAGE = (
    "Для добавления места из каталога требуется заголовок Idempotency-Key"
)
_PLACE_NOT_FOUND_MESSAGE = "Место не найдено в этой поездке"
_PLACE_SOURCE_MESSAGE = "Укажите ровно одно из полей: placeId или poiToken"
_POI_INVALID_MESSAGE = "Данные места из каталога некорректны. Найдите место заново"
_ACTIVITY_NOT_FOUND_MESSAGE = "Активность не найдена"
_TRIP_NOT_FOUND_MESSAGE = "Поездка не найдена"
_REORDER_MESSAGE = (
    "Список activityIds должен содержать все активности дня без повторов"
)


def _day_conflict(current_day_version: int) -> AppError:
    return AppError(
        409,
        "DAY_VERSION_CONFLICT",
        _DAY_CONFLICT_MESSAGE,
        {"currentDayVersion": current_day_version},
    )


def _resolve_day(conn: Any, trip_id: UUID, raw_date: str) -> date:
    trip = repository.get_trip_dates(conn, trip_id)
    if trip is None:
        raise AppError(404, "NOT_FOUND", _TRIP_NOT_FOUND_MESSAGE)
    return validate_day_date(raw_date, trip.start_date, trip.end_date)


def _activity_item(row: repository.ActivityRow) -> ActivityItem:
    return ActivityItem(
        id=row.id,
        place_id=row.place_id,
        sort_order=row.sort_order,
        visit_time=row.visit_time,
        place_name=row.place_name,
        origin=row.origin,
        lat=row.lat,
        lon=row.lon,
        address=row.address,
        is_outside_city=row.is_outside_city,
    )


def _place_activity_item(
    *,
    activity_id: UUID,
    sort_order: int,
    visit_time: str | None,
    place: repository.PlaceRow,
) -> ActivityItem:
    return ActivityItem(
        id=activity_id,
        place_id=place.id,
        sort_order=sort_order,
        visit_time=visit_time,
        place_name=place.name,
        origin=place.origin,
        lat=place.lat,
        lon=place.lon,
        address=place.address,
        is_outside_city=place.is_outside_city,
    )


def get_day(trip_id: UUID, raw_date: str) -> DayResponse:
    with with_tx() as conn:
        day = _resolve_day(conn, trip_id, raw_date)
        version = repository.get_day_version(conn, trip_id, day)
        rows = repository.list_activities(conn, trip_id, day)
    return DayResponse(
        trip_id=trip_id,
        day_date=day,
        day_version=0 if version is None else version,
        activities=[_activity_item(row) for row in rows],
    )


def _resolve_idempotency_key(
    payload: AddActivityRequest, raw_key: str | None
) -> str | None:
    key = raw_key.strip() if raw_key is not None else None
    if key is not None and (not key or len(key) > MAX_IDEMPOTENCY_KEY_LENGTH):
        raise validation_failed("Idempotency-Key", _IDEMPOTENCY_KEY_MESSAGE)
    if payload.poi_token is not None and key is None:
        raise validation_failed("Idempotency-Key", _IDEMPOTENCY_REQUIRED_MESSAGE)
    return key


def _validate_poi_payload(poi: PoiTokenData) -> None:
    """Проверяет данные подписанного `poiToken` до вставки в `places`."""
    trimmed_name = poi.name.strip()
    if (
        not poi.osm_id
        or len(poi.osm_id) > 64
        or len(poi.name) > 150
        or not 1 <= len(trimmed_name) <= 150
        or (poi.address is not None and len(poi.address) > 255)
        or not -90.0 <= poi.lat <= 90.0
        or not -180.0 <= poi.lon <= 180.0
    ):
        raise AppError(400, "INVALID_POI_TOKEN", _POI_INVALID_MESSAGE)


def _request_hash(day: date, payload: AddActivityRequest) -> str:
    body = payload.model_dump(mode="json", by_alias=True)
    canonical = json.dumps(
        {"dayDate": day.isoformat(), "body": body},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _resolve_place(
    conn: Any,
    trip_id: UUID,
    payload: AddActivityRequest,
    poi: PoiTokenData | None,
) -> repository.PlaceRow:
    if payload.place_id is not None:
        place = repository.get_place_in_trip(conn, trip_id, payload.place_id)
        if place is None:
            raise AppError(404, "PLACE_NOT_FOUND", _PLACE_NOT_FOUND_MESSAGE)
        return place

    if poi is None:
        raise validation_failed("poiToken", _PLACE_SOURCE_MESSAGE)
    existing = repository.find_place_by_osm(conn, trip_id, poi.osm_id)
    if existing is not None:
        return existing

    new_place_id = repository.insert_poi_place(
        conn,
        place_id=uuid4(),
        trip_id=trip_id,
        osm_id=poi.osm_id,
        name=poi.name,
        lat=poi.lat,
        lon=poi.lon,
        address=poi.address,
        is_outside_city=poi.is_outside_city,
    )
    if new_place_id is not None:
        created = repository.get_place_in_trip(conn, trip_id, new_place_id)
        if created is not None:
            return created

    raced = repository.find_place_by_osm(conn, trip_id, poi.osm_id)
    if raced is None:
        raise AppError(500, "INTERNAL_ERROR", "Не удалось сохранить место")
    return raced


def add_activity(
    user_id: UUID,
    trip_id: UUID,
    raw_date: str,
    payload: AddActivityRequest,
    raw_idempotency_key: str | None,
) -> tuple[int, ActivityMutationResponse]:
    visit_time = validate_visit_time(payload.visit_time)
    idempotency_key = _resolve_idempotency_key(payload, raw_idempotency_key)
    poi: PoiTokenData | None = None
    if payload.poi_token is not None:
        poi = verify_poi_token(payload.poi_token)
        _validate_poi_payload(poi)

    with with_tx() as conn:
        day = _resolve_day(conn, trip_id, raw_date)
        request_hash = _request_hash(day, payload)

        if payload.expected_day_version == 0:
            repository.insert_day_state_if_absent(conn, trip_id, day)

        current_version = repository.lock_day_version(conn, trip_id, day)

        if idempotency_key is not None:
            record = repository.get_idempotency(
                conn, trip_id=trip_id, user_id=user_id, idempotency_key=idempotency_key
            )
            if record is not None and record.is_active:
                if record.request_hash != request_hash:
                    raise AppError(409, "IDEMPOTENCY_CONFLICT", _IDEMPOTENCY_CONFLICT_MESSAGE)
                return record.status_code, ActivityMutationResponse.model_validate(
                    record.response_body
                )

        if current_version is None or current_version != payload.expected_day_version:
            raise _day_conflict(0 if current_version is None else current_version)

        if repository.count_activities(conn, trip_id, day) >= MAX_ACTIVITIES_PER_DAY:
            raise AppError(409, "DAY_ACTIVITY_LIMIT_EXCEEDED", _LIMIT_MESSAGE)

        place = _resolve_place(conn, trip_id, payload, poi)
        sort_order = repository.next_sort_order(conn, trip_id, day)
        activity_id = uuid4()
        repository.insert_activity(
            conn,
            activity_id=activity_id,
            trip_id=trip_id,
            day_date=day,
            place_id=place.id,
            sort_order=sort_order,
            visit_time=visit_time,
        )
        new_version = repository.increment_day_version(conn, trip_id, day)
        response = ActivityMutationResponse(
            day_version=new_version,
            activity=_place_activity_item(
                activity_id=activity_id,
                sort_order=sort_order,
                visit_time=visit_time,
                place=place,
            ),
        )
        body = response.model_dump(by_alias=True, mode="json")
        if idempotency_key is not None:
            repository.upsert_idempotency(
                conn,
                trip_id=trip_id,
                user_id=user_id,
                idempotency_key=idempotency_key,
                request_hash=request_hash,
                status_code=201,
                response_body=body,
            )
    return 201, response


def reorder_activities(
    trip_id: UUID, raw_date: str, payload: ReorderActivitiesRequest
) -> DayResponse:
    with with_tx() as conn:
        day = _resolve_day(conn, trip_id, raw_date)
        current_version = repository.lock_day_version(conn, trip_id, day)
        if current_version is None or current_version != payload.expected_day_version:
            raise _day_conflict(0 if current_version is None else current_version)

        existing = repository.list_activities(conn, trip_id, day)
        existing_ids = {row.id for row in existing}
        requested = list(payload.activity_ids)
        if (
            len(set(requested)) != len(requested)
            or len(requested) != len(existing_ids)
            or set(requested) != existing_ids
        ):
            raise validation_failed("activityIds", _REORDER_MESSAGE)

        for position, activity_id in enumerate(requested, start=1):
            repository.set_sort_order(
                conn,
                trip_id=trip_id,
                day_date=day,
                activity_id=activity_id,
                sort_order=position,
            )
        new_version = repository.increment_day_version(conn, trip_id, day)
        rows = repository.list_activities(conn, trip_id, day)
    return DayResponse(
        trip_id=trip_id,
        day_date=day,
        day_version=new_version,
        activities=[_activity_item(row) for row in rows],
    )


def update_activity(
    trip_id: UUID,
    raw_date: str,
    activity_id: UUID,
    payload: UpdateActivityRequest,
) -> ActivityMutationResponse:
    visit_time = validate_visit_time(payload.visit_time)
    with with_tx() as conn:
        day = _resolve_day(conn, trip_id, raw_date)
        current_version = repository.lock_day_version(conn, trip_id, day)
        if current_version is None or current_version != payload.expected_day_version:
            raise _day_conflict(0 if current_version is None else current_version)

        if repository.get_activity(conn, trip_id, day, activity_id) is None:
            raise AppError(404, "NOT_FOUND", _ACTIVITY_NOT_FOUND_MESSAGE)

        repository.update_visit_time(
            conn,
            trip_id=trip_id,
            day_date=day,
            activity_id=activity_id,
            visit_time=visit_time,
        )
        new_version = repository.increment_day_version(conn, trip_id, day)
        updated = repository.get_activity(conn, trip_id, day, activity_id)
    if updated is None:
        raise AppError(404, "NOT_FOUND", _ACTIVITY_NOT_FOUND_MESSAGE)
    return ActivityMutationResponse(
        day_version=new_version,
        activity=_activity_item(updated),
    )


def delete_activity(
    trip_id: UUID,
    raw_date: str,
    activity_id: UUID,
    expected_day_version: int,
) -> DayResponse:
    with with_tx() as conn:
        day = _resolve_day(conn, trip_id, raw_date)
        current_version = repository.lock_day_version(conn, trip_id, day)
        if current_version is None or current_version != expected_day_version:
            raise _day_conflict(0 if current_version is None else current_version)

        if repository.get_activity(conn, trip_id, day, activity_id) is None:
            raise AppError(404, "NOT_FOUND", _ACTIVITY_NOT_FOUND_MESSAGE)

        repository.delete_activity(
            conn, trip_id=trip_id, day_date=day, activity_id=activity_id
        )
        repository.compact_sort_order(conn, trip_id, day)
        new_version = repository.increment_day_version(conn, trip_id, day)
        rows = repository.list_activities(conn, trip_id, day)
    return DayResponse(
        trip_id=trip_id,
        day_date=day,
        day_version=new_version,
        activities=[_activity_item(row) for row in rows],
    )
