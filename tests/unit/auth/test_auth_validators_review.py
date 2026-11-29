"""Дополнительные проверки валидации email по замечанию независимого ревью.

Добавлены после красного коммита; существующие тесты красного коммита не изменялись.
Основание: docs/testing.md §1, ПР-ФТ-2, edge case «user@domain..com».
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.app.modules.auth.schemas import RegisterRequest


@pytest.mark.parametrize(
    "email",
    [
        "user@domain..com",
        "user@.domain.com",
        "user@domain.com.",
        "user@domain",
    ],
)
def test_auth_u_01_rejects_malformed_domain(email: str) -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(
            email=email,
            login="traveler_2026",
            password="SuperSecretPassword123",
        )
