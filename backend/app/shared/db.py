from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock
from typing import Any

from psycopg import Connection
from psycopg_pool import ConnectionPool

from backend.app.shared.config import get_settings

POOL_MIN_SIZE = 1
POOL_MAX_SIZE = 3
POOL_TIMEOUT = 5.0

_SESSION_OPTIONS = (
    "-c statement_timeout=3000 "
    "-c lock_timeout=1000 "
    "-c idle_in_transaction_session_timeout=5000"
)

_pool: ConnectionPool[Connection[Any]] | None = None
_pool_lock = Lock()


def get_pool() -> ConnectionPool[Connection[Any]]:
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                pool: ConnectionPool[Connection[Any]] = ConnectionPool(
                    conninfo=get_settings().database_url,
                    min_size=POOL_MIN_SIZE,
                    max_size=POOL_MAX_SIZE,
                    timeout=POOL_TIMEOUT,
                    open=False,
                    kwargs={"options": _SESSION_OPTIONS},
                )
                pool.open(wait=True, timeout=POOL_TIMEOUT)
                _pool = pool
    return _pool


@contextmanager
def with_tx() -> Iterator[Connection[Any]]:
    with get_pool().connection() as conn:
        with conn.transaction():
            yield conn


def close_pool() -> None:
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None
