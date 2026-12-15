"""In-memory rate limiter на 8 правил (НФТ-3, НФТ-4)."""

from __future__ import annotations

import math
import os
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass

from backend.app.shared.errors import AppError


@dataclass(frozen=True, slots=True)
class RateLimitRule:
    limit: int
    window_seconds: int


_BASE_RATE_LIMIT_RULES: Mapping[str, RateLimitRule] = {
    "login_ip": RateLimitRule(limit=20, window_seconds=900),
    "login_failure": RateLimitRule(limit=5, window_seconds=900),
    "register_ip": RateLimitRule(limit=3, window_seconds=3600),
    "global_ip": RateLimitRule(limit=120, window_seconds=60),
    "geo_cities_ip": RateLimitRule(limit=10, window_seconds=60),
    "invites_owner": RateLimitRule(limit=20, window_seconds=86400),
    "poi_search_ip": RateLimitRule(limit=2, window_seconds=60),
    "invite_accept_ip": RateLimitRule(limit=30, window_seconds=60),
}


def _rate_limit_multiplier() -> int:
    """Множитель порогов для тестовых стендов (E2E); по умолчанию 1 (НФТ-3)."""
    raw = os.environ.get("RATE_LIMIT_MULTIPLIER", "1").strip()
    try:
        value = int(raw)
    except ValueError:
        return 1
    return value if value >= 1 else 1


RATE_LIMIT_RULES: Mapping[str, RateLimitRule] = {
    name: RateLimitRule(rule.limit * _rate_limit_multiplier(), rule.window_seconds)
    for name, rule in _BASE_RATE_LIMIT_RULES.items()
}

_MESSAGE = "Слишком много запросов. Повторите попытку позже"


@dataclass(slots=True)
class _Counter:
    window_start: float
    count: int


class RateLimiter:
    """Счётчики фиксированного окна в памяти процесса без обращений к БД."""

    def __init__(self, rules: Mapping[str, RateLimitRule]) -> None:
        self._rules = dict(rules)
        self._counters: dict[tuple[str, str], _Counter] = {}
        self._lock = threading.Lock()

    def _rule(self, rule_name: str) -> RateLimitRule:
        return self._rules[rule_name]

    def _current(
        self, rule_name: str, key: str, timestamp: float
    ) -> tuple[RateLimitRule, _Counter | None]:
        rule = self._rule(rule_name)
        counter = self._counters.get((rule_name, key))
        if counter is not None and timestamp - counter.window_start >= rule.window_seconds:
            counter = None
        return rule, counter

    @staticmethod
    def _raise_limited(rule: RateLimitRule, counter: _Counter, timestamp: float) -> None:
        retry_after = max(1, math.ceil(counter.window_start + rule.window_seconds - timestamp))
        raise AppError(
            429,
            "RATE_LIMITED",
            _MESSAGE,
            extra={"retryAfterSeconds": retry_after},
            headers={"Retry-After": str(retry_after)},
        )

    def _ensure_allowed(
        self, rule: RateLimitRule, counter: _Counter | None, timestamp: float
    ) -> None:
        if counter is not None and counter.count >= rule.limit:
            self._raise_limited(rule, counter, timestamp)

    def _record(
        self, rule_name: str, key: str, counter: _Counter | None, timestamp: float
    ) -> None:
        bucket_key = (rule_name, key)
        if counter is None:
            self._counters[bucket_key] = _Counter(window_start=timestamp, count=1)
        else:
            counter.count += 1

    def ensure_allowed(self, rule_name: str, key: str, now: float | None = None) -> None:
        """Проверяет лимит, не увеличивая счётчик (для неудачных попыток входа)."""
        timestamp = time.monotonic() if now is None else now
        with self._lock:
            rule, counter = self._current(rule_name, key, timestamp)
            self._ensure_allowed(rule, counter, timestamp)

    def record(self, rule_name: str, key: str, now: float | None = None) -> None:
        """Увеличивает счётчик попытки без проверки лимита."""
        timestamp = time.monotonic() if now is None else now
        with self._lock:
            _, counter = self._current(rule_name, key, timestamp)
            self._record(rule_name, key, counter, timestamp)

    def check(self, rule_name: str, key: str, now: float | None = None) -> None:
        """Проверяет лимит и учитывает попытку; при превышении бросает 429."""
        timestamp = time.monotonic() if now is None else now
        with self._lock:
            rule, counter = self._current(rule_name, key, timestamp)
            self._ensure_allowed(rule, counter, timestamp)
            self._record(rule_name, key, counter, timestamp)

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()


_LIMITER = RateLimiter(RATE_LIMIT_RULES)


def get_rate_limiter() -> RateLimiter:
    return _LIMITER


def reset_rate_limiter() -> None:
    _LIMITER.reset()
