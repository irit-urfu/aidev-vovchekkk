from __future__ import annotations

import tracemalloc

import pytest

from backend.app.modules.auth.rate_limiter import (
    RATE_LIMIT_RULES,
    RateLimiter,
    RateLimitRule,
)
from backend.app.shared.errors import AppError


# AUTH-U-06 (НФТ-3): блокировка по превышению счётчика и Retry-After.
def test_auth_u_06_blocks_and_returns_retry_after() -> None:
    limiter = RateLimiter({"login": RateLimitRule(limit=5, window_seconds=900)})
    for _ in range(5):
        limiter.check("login", "user:1", now=1000.0)

    with pytest.raises(AppError) as exc:
        limiter.check("login", "user:1", now=1000.0)
    assert exc.value.status_code == 429
    assert exc.value.headers is not None
    assert int(exc.value.headers["Retry-After"]) > 0

    # Окно истекло — запрос снова разрешён.
    limiter.check("login", "user:1", now=1000.0 + 901)


def test_auth_u_06_isolated_keys() -> None:
    limiter = RateLimiter({"login": RateLimitRule(limit=1, window_seconds=60)})
    limiter.check("login", "user:1", now=1000.0)
    limiter.check("login", "user:2", now=1000.0)
    with pytest.raises(AppError):
        limiter.check("login", "user:1", now=1000.0)


# AUTH-U-06 (НФТ-4): 10 000 ключей укладываются в 8 MiB.
def test_auth_u_06_memory_under_8_mib() -> None:
    limiter = RateLimiter({"global": RateLimitRule(limit=120, window_seconds=60)})
    tracemalloc.start()
    try:
        base, _ = tracemalloc.get_traced_memory()
        for index in range(10_000):
            limiter.check("global", f"ip:{index}", now=1000.0)
        current, _ = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert current - base <= 8 * 1024 * 1024


def test_auth_u_06_eight_rules_configured() -> None:
    assert len(RATE_LIMIT_RULES) == 8
