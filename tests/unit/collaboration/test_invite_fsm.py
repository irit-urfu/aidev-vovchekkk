"""Модульные тесты модуля `collaboration` (ФТ-18, ФТ-19, БП-3)."""

from __future__ import annotations

import pytest

from backend.app.modules.collaboration.schemas import (
    INVITE_TTL_DAYS,
    MAX_TRIP_MEMBERS,
    check_capacity,
    ensure_pending,
)
from backend.app.shared.errors import AppError


def test_capacity_within_limit() -> None:
    """Формула `1 + M + P <= 20` допускает заполнение ровно до 20."""
    check_capacity(member_count=11, pending_count=6)
    check_capacity(member_count=11, pending_count=9)


def test_capacity_exceeded() -> None:
    """При сумме > 20 выбрасывается 409 MEMBER_LIMIT_EXCEEDED."""
    with pytest.raises(AppError) as exc:
        check_capacity(member_count=11, pending_count=10)
    assert exc.value.status_code == 409
    assert exc.value.code == "MEMBER_LIMIT_EXCEEDED"


def test_ensure_pending_allows_pending() -> None:
    ensure_pending("pending")


@pytest.mark.parametrize("status", ["accepted", "rejected", "revoked", "expired"])
def test_ensure_pending_rejects_final_states(status: str) -> None:
    """FSM: из финального статуса переход невозможен (ФТ-19)."""
    with pytest.raises(AppError) as exc:
        ensure_pending(status)
    assert exc.value.status_code == 409
    assert exc.value.code == "INVITE_NOT_PENDING"


def test_constants() -> None:
    assert MAX_TRIP_MEMBERS == 20
    assert INVITE_TTL_DAYS == 30
