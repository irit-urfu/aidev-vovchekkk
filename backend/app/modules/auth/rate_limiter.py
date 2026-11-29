"""In-memory rate limiter (заглушка красного коммита T-002)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RateLimitRule:
    limit: int
    window_seconds: int


RATE_LIMIT_RULES: Mapping[str, RateLimitRule] = {
    "login_ip": RateLimitRule(limit=20, window_seconds=900),
    "login_failure": RateLimitRule(limit=5, window_seconds=900),
    "register_ip": RateLimitRule(limit=3, window_seconds=3600),
    "global_ip": RateLimitRule(limit=120, window_seconds=60),
    "geo_cities_ip": RateLimitRule(limit=10, window_seconds=60),
    "invites_ip": RateLimitRule(limit=20, window_seconds=86400),
    "poi_search_ip": RateLimitRule(limit=2, window_seconds=60),
    "invite_accept_ip": RateLimitRule(limit=30, window_seconds=60),
}


class RateLimiter:
    def __init__(self, rules: Mapping[str, RateLimitRule]) -> None:
        self._rules = dict(rules)

    def check(self, rule_name: str, key: str, now: float | None = None) -> None:
        raise NotImplementedError("Rate limiter ещё не реализован")


_LIMITER = RateLimiter(RATE_LIMIT_RULES)


def get_rate_limiter() -> RateLimiter:
    return _LIMITER


def reset_rate_limiter() -> None:
    return None
