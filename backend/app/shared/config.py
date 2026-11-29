from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

_ENV_FILE = Path.cwd() / ".env"
_MIN_SECRET_LENGTH = 16


def _load_env_file() -> None:
    if not _ENV_FILE.is_file():
        return
    for raw_line in _ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    poi_hmac_secret: str
    trusted_origin: str
    port: int

    @classmethod
    def from_env(cls) -> Settings:
        _load_env_file()
        database_url = os.environ.get("DATABASE_URL", "").strip()
        if not database_url:
            raise RuntimeError("Не задана переменная окружения DATABASE_URL")
        poi_hmac_secret = os.environ.get("POI_HMAC_SECRET", "").strip()
        if len(poi_hmac_secret) < _MIN_SECRET_LENGTH:
            raise RuntimeError(
                "Переменная окружения POI_HMAC_SECRET должна содержать не менее 16 символов"
            )
        trusted_origin = os.environ.get("TRUSTED_ORIGIN", "http://localhost:8000").strip()
        if not trusted_origin:
            raise RuntimeError("Переменная окружения TRUSTED_ORIGIN не может быть пустой")
        port_raw = os.environ.get("PORT", "8000").strip()
        try:
            port = int(port_raw)
        except ValueError:
            raise RuntimeError("Переменная окружения PORT должна быть целым числом") from None
        if not 1 <= port <= 65535:
            raise RuntimeError("Переменная окружения PORT должна быть в диапазоне 1..65535")
        return cls(
            database_url=database_url,
            poi_hmac_secret=poi_hmac_secret,
            trusted_origin=trusted_origin,
            port=port,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()
