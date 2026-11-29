from __future__ import annotations

import os
from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"

SCHEMA_MIGRATIONS_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
  filename TEXT PRIMARY KEY,
  applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""


def _load_env_file() -> None:
    env_path = Path.cwd() / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def _database_url() -> str:
    _load_env_file()
    value = os.environ.get("DATABASE_URL", "").strip()
    if not value:
        raise SystemExit("Не задана переменная окружения DATABASE_URL")
    return value


def apply_migrations(database_url: str) -> list[str]:
    applied: list[str] = []
    with psycopg.connect(database_url) as conn:
        conn.execute(SCHEMA_MIGRATIONS_SQL)
        for migration_path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            filename = migration_path.name
            already_applied = conn.execute(
                "SELECT 1 FROM schema_migrations WHERE filename = %s",
                (filename,),
            ).fetchone()
            if already_applied is not None:
                print(f"Пропущена миграция {filename}: уже применена")
                continue
            sql = migration_path.read_text(encoding="utf-8")
            conn.execute(sql)
            conn.execute(
                "INSERT INTO schema_migrations (filename) VALUES (%s)",
                (filename,),
            )
            applied.append(filename)
            print(f"Применена миграция {filename}")
        conn.commit()
    return applied


def main() -> None:
    applied = apply_migrations(_database_url())
    if applied:
        print(f"Применено миграций: {len(applied)}")
    else:
        print("Новых миграций нет")


if __name__ == "__main__":
    main()
