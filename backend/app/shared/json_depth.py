from __future__ import annotations

from collections.abc import Mapping

from backend.app.shared.errors import AppError

MAX_BODY_BYTES = 32 * 1024
MAX_JSON_DEPTH = 10


def json_depth(value: object) -> int:
    if isinstance(value, Mapping):
        return 1 + max((json_depth(item) for item in value.values()), default=0)
    if isinstance(value, (list, tuple)):
        return 1 + max((json_depth(item) for item in value), default=0)
    return 0


def check_body_size(size: int) -> None:
    if size > MAX_BODY_BYTES:
        raise AppError(
            400,
            "VALIDATION_FAILED",
            "Размер запроса превышает допустимые 32 КиБ",
        )


def check_json_depth(payload: object) -> None:
    if json_depth(payload) > MAX_JSON_DEPTH:
        raise AppError(
            400,
            "VALIDATION_FAILED",
            "Глубина вложенности JSON превышает допустимые 10 уровней",
        )
