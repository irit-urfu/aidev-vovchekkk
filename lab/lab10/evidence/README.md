# Реестр артефактов проверки (`lab/lab10/evidence/`), ДЗ 10

Все артефакты проверены на ветке `lab10` (финальная сверка: `2026-12-14`, локальный стенд Windows 11, PostgreSQL 18, Docker Desktop). Секреты (строки подключения, пароли, ключи, URL) не включаются.

| Файл | Назначение и команда | Результат / статус |
|---|---|---|
| `pytest_red_collaboration.txt` | Красный TDD-прогон среза `T-004` (`2026-12-12`) | Ожидаемые падения до реализации |
| `pytest_green_collaboration.txt` | Зелёный прогон среза `T-004` (`2026-12-12`) | Все тесты `collaboration` пройдены |
| `mypy_green_collaboration.txt` | Проверка типов после `T-004` (`2026-12-12`) | `Success: no issues found` |
| `pytest_red_map_places.txt` | Красный TDD-прогон среза `T-005` (`2026-12-12`) | Ожидаемые падения до реализации |
| `pytest_green_map_places.txt` | Зелёный прогон среза `T-005` (`2026-12-12`) | Все тесты `map_places` пройдены |
| `mypy_green_map_places.txt` | Проверка типов после `T-005` (`2026-12-12`) | `Success: no issues found` |
| `server_stdout.txt`, `server_stderr.txt` | Первичный лог запуска uvicorn (`2026-12-12`) | Без ошибок старта |
| `k6_smoke.txt`, `load_server_*.txt` | Нагрузочный тест `k6_smoke.js` (`2026-12-13`, 10 VU, 30 с) | `p(95)=165.86ms`, `p(99)=1.24s`, `0%` ошибок, `780/780` checks |
| `backup_age.txt` | Репетиция бэкапа `scripts/backup_db.ps1` (`2026-12-13`, `pg_dump` -> `age` -> расшифровка) | `plain_bytes=37905`, `sha256` совпадают (`decrypt_matches_plain=True`) |
| `frontend_build.txt` | Сборка SPA (`npm --prefix frontend run build`, `2026-12-14`) | `tsc --noEmit && vite build`, 47 модулей, `built in 2.49s` |
| `mypy_final.txt` | Проверка типов (`.venv\Scripts\python.exe -m mypy backend db`, `2026-12-14`) | `Success: no issues found in 43 source files` |
| `pytest_final.txt` | Полный регресс backend (`.venv\Scripts\python.exe -m pytest -v`, `2026-12-14`) | `191 passed, 196 warnings in 23.79s` (unit + API на `tripflow_test`) |
| `server_smoke.txt` | Smoke live uvicorn (`GET /health/live`, `GET /`, `GET /api/v1/me`, `2026-12-14`) | `200 {"status":"ok"}`, `200` SPA, `401 UNAUTHORIZED` |
| `e2e_chromium.txt` | Playwright E2E в Chromium (`npx playwright test --project=chromium`, `2026-12-14`) | `6 passed (38.9s)` (`auth`, `trips`, `collaboration`, `schedule_map`, `accessibility` ×2) |
| `e2e_all.txt` | Полный Playwright E2E по HTTPS (Chromium/Firefox/WebKit, `2026-12-14`) | `18 passed (2.3m)` (6 сценариев × 3 браузера, `tripflow_e2e`) |
| `render_deploy.txt` | Сборка/публикация Docker `vovchekkk/tripflow:lab10` + диагностика 503 на Render (`2026-12-13`..`2026-12-14`) | Финальный образ `digest: sha256:55799b80e9117192bbdb50770df220c5dd09e1d44dec63057cc54e1f8c9d3af5`; на живом Render `/health/ready` не перепроверялся (`НЕ ПРОВЕРЕНО`) |
