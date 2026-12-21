"""Бизнес-логика модуля `trips` (ФТ-9..ФТ-14, ФТ-17, НФТ-3, НФТ-12, НФТ-25)."""

from __future__ import annotations

from uuid import UUID, uuid4

from backend.app.modules.trips import repository
from backend.app.modules.trips.geo_client import GeoClient
from backend.app.modules.trips.schemas import (
    GeoCityItem,
    GeoCityResponse,
    TripCard,
    TripCreateRequest,
    TripListItem,
    TripListResponse,
    TripRenameRequest,
    generate_days,
    parse_trip_date,
)
from backend.app.shared.auth import TripMemberContext
from backend.app.shared.db import with_tx
from backend.app.shared.errors import AppError

PAGE_SIZE = 20
MAX_OWNED_TRIPS = 50

_LIMIT_MESSAGE = "Достигнут лимит 50 поездок. Удалите одну из существующих, чтобы создать новую"
_TRIP_NOT_FOUND_MESSAGE = "Поездка не найдена"
_VERSION_CONFLICT_MESSAGE = "Поездка была изменена. Обновите данные и повторите действие"
_EMPTY_QUERY_MESSAGE = "Введите название города для поиска"
_SEARCH_QUERY_MESSAGE = "Запрос поиска должен содержать не более 100 символов"


def _trip_card(trip: repository.TripRow, role: str) -> TripCard:
    return TripCard(
        id=str(trip.id),
        title=trip.title,
        city_name=trip.city_name,
        city_lat=trip.city_lat,
        city_lon=trip.city_lon,
        start_date=trip.start_date,
        end_date=trip.end_date,
        version=trip.version,
        role=role,
        days=generate_days(trip.start_date, trip.end_date),
    )


def create_trip(user_id: UUID, payload: TripCreateRequest) -> TripCard:
    """Создаёт поездку и участника `owner` в одной транзакции (ФТ-9, ФТ-10, ФТ-11, БП-8)."""
    start = parse_trip_date(payload.start_date)
    end = parse_trip_date(payload.end_date)
    trip_id = uuid4()
    with with_tx() as conn:
        repository.lock_owner(conn, user_id)
        if repository.count_owned_trips(conn, user_id) >= MAX_OWNED_TRIPS:
            raise AppError(409, "TRIP_LIMIT_EXCEEDED", _LIMIT_MESSAGE)
        repository.insert_trip(
            conn,
            trip_id=trip_id,
            owner_id=user_id,
            title=payload.title,
            city_name=payload.city_name,
            city_lat=payload.city_lat,
            city_lon=payload.city_lon,
            start_date=start,
            end_date=end,
        )
        repository.insert_trip_member(conn, trip_id=trip_id, user_id=user_id, role="owner")
    return TripCard(
        id=str(trip_id),
        title=payload.title,
        city_name=payload.city_name,
        city_lat=payload.city_lat,
        city_lon=payload.city_lon,
        start_date=start,
        end_date=end,
        version=1,
        role="owner",
        days=generate_days(start, end),
    )


def list_trips(user_id: UUID, page: int, query: str | None = None) -> TripListResponse:
    """Пагинированный список поездок пользователя с поиском по названию."""
    normalized_query = "" if query is None else query.strip()
    if len(normalized_query) > 100:
        raise AppError(
            400,
            "VALIDATION_FAILED",
            _SEARCH_QUERY_MESSAGE,
            {"fields": [{"field": "q", "message": _SEARCH_QUERY_MESSAGE}]},
        )
    offset = (page - 1) * PAGE_SIZE
    with with_tx() as conn:
        rows = repository.list_trips_for_user(
            conn, user_id, query=normalized_query, limit=PAGE_SIZE, offset=offset
        )
        total = repository.count_trips_for_user(conn, user_id, query=normalized_query)
        members_by_trip = repository.list_members_for_trips(
            conn, [row.id for row in rows]
        )
    return TripListResponse(
        items=[
            TripListItem(
                id=str(row.id),
                title=row.title,
                city_name=row.city_name,
                start_date=row.start_date,
                end_date=row.end_date,
                version=row.version,
                role=row.role,
                member_logins=members_by_trip.get(row.id, ([], None))[0],
                owner_login=members_by_trip.get(row.id, ([], None))[1],
            )
            for row in rows
        ],
        page=page,
        total=total,
    )


def get_trip(member: TripMemberContext) -> TripCard:
    """Карточка поездки с ролью участника и списком дней (ФТ-11, ФТ-13)."""
    with with_tx() as conn:
        trip = repository.get_trip(conn, member.trip_id)
    if trip is None:
        raise AppError(404, "NOT_FOUND", _TRIP_NOT_FOUND_MESSAGE)
    return _trip_card(trip, member.role)


def rename_trip(member: TripMemberContext, payload: TripRenameRequest) -> TripCard:
    """Переименование поездки владельцем с OCC по `expectedVersion` (ФТ-14)."""
    with with_tx() as conn:
        new_version = repository.rename_trip(
            conn,
            trip_id=member.trip_id,
            title=payload.title,
            expected_version=payload.expected_version,
        )
        if new_version is None:
            raise AppError(409, "TRIP_VERSION_CONFLICT", _VERSION_CONFLICT_MESSAGE)
        trip = repository.get_trip(conn, member.trip_id)
    if trip is None:
        raise AppError(404, "NOT_FOUND", _TRIP_NOT_FOUND_MESSAGE)
    return _trip_card(trip, member.role)


def delete_trip(member: TripMemberContext) -> None:
    """Каскадное удаление поездки владельцем в единой транзакции (ФТ-17, БП-9)."""
    with with_tx() as conn:
        repository.delete_trip(conn, member.trip_id)


def search_cities(query: str, geo_client: GeoClient) -> GeoCityResponse:
    """Прокси-геопоиск городов вне транзакции БД (ФТ-9, НФТ-3, НФТ-12, НФТ-25)."""
    normalized = query.strip()
    if not normalized:
        raise AppError(400, "VALIDATION_FAILED", _EMPTY_QUERY_MESSAGE)
    cities = geo_client.search_cities(normalized)
    return GeoCityResponse(
        items=[GeoCityItem(name=city.name, lat=city.lat, lon=city.lon) for city in cities]
    )
