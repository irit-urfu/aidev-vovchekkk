"""Argon2id в ограниченном пуле воркеров (НФТ-1, НФТ-2, НФТ-12)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import TypeVar

from argon2 import PasswordHasher as Argon2PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

from backend.app.shared.errors import AppError

T = TypeVar("T")

MEMORY_COST_KIB = 19456
TIME_COST = 2
PARALLELISM = 1
HASH_LEN = 32
SALT_LEN = 16

QUEUE_LIMIT = 10
_QUEUE_CAPACITY = QUEUE_LIMIT + 1
RETRY_AFTER_SECONDS = 30

_OVERFLOW_MESSAGE = "Сервис временно перегружен. Повторите попытку позже"


class PasswordHasher:
    """Один воркер Argon2id и очередь не более 10 ожидающих задач."""

    QUEUE_CAPACITY = _QUEUE_CAPACITY

    def __init__(self) -> None:
        self._executor: ThreadPoolExecutor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="argon2id"
        )
        self._slots = threading.BoundedSemaphore(_QUEUE_CAPACITY)
        self._hasher = Argon2PasswordHasher(
            time_cost=TIME_COST,
            memory_cost=MEMORY_COST_KIB,
            parallelism=PARALLELISM,
            hash_len=HASH_LEN,
            salt_len=SALT_LEN,
            type=Type.ID,
        )

    def submit(self, task: Callable[[], T]) -> Future[T]:
        """Ставит задачу в пул; при переполнении очереди немедленно бросает 429."""
        if not self._slots.acquire(blocking=False):
            raise AppError(
                429,
                "RATE_LIMITED",
                _OVERFLOW_MESSAGE,
                extra={"retryAfterSeconds": RETRY_AFTER_SECONDS},
                headers={"Retry-After": str(RETRY_AFTER_SECONDS)},
            )
        try:
            future = self._executor.submit(task)
        except BaseException:
            self._slots.release()
            raise
        future.add_done_callback(lambda _: self._slots.release())
        return future

    def hash_password(self, password: str) -> str:
        return self.submit(lambda: self._hasher.hash(password)).result()

    def verify_password(self, password_hash: str, password: str) -> bool:
        def _verify() -> bool:
            try:
                return self._hasher.verify(password_hash, password)
            except (VerificationError, InvalidHashError):
                return False

        return self.submit(_verify).result()


_instance: PasswordHasher | None = None
_instance_lock = threading.Lock()


def get_hasher() -> PasswordHasher:
    global _instance
    if _instance is None:
        with _instance_lock:
            if _instance is None:
                _instance = PasswordHasher()
    return _instance
