"""Хеширование паролей Argon2id в ограниченном пуле (заглушка красного коммита T-002)."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future
from typing import TypeVar

T = TypeVar("T")


class PasswordHasher:
    QUEUE_CAPACITY = 11

    def submit(self, task: Callable[[], T]) -> Future[T]:
        raise NotImplementedError("Очередь воркера Argon2id ещё не реализована")

    def hash_password(self, password: str) -> str:
        raise NotImplementedError("Хеширование Argon2id ещё не реализовано")

    def verify_password(self, password_hash: str, password: str) -> bool:
        raise NotImplementedError("Проверка Argon2id ещё не реализована")


def get_hasher() -> PasswordHasher:
    raise NotImplementedError("Хешер Argon2id ещё не реализован")
