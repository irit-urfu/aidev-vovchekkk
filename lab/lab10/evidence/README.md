# Реестр артефактов проверки (`lab/lab10/evidence/`), ДЗ 10

Все артефакты проверены на ветке `lab10` (финальная сверка: `2026-12-15`, стенды: Windows 11, PostgreSQL 18, Docker Desktop и живой `https://tripflow-ikv2.onrender.com`). Секреты (строки подключения, пароли, ключи, URL БД) не включаются.

| Файл | Назначение и команда | Результат / статус |
|---|---|---|
| `pytest_red_collaboration.txt`, `pytest_green_collaboration.txt`, `mypy_green_collaboration.txt` | TDD-прогоны среза `T-004` (`2026-12-12`) | Красный → зелёный → `mypy` OK |
| `pytest_red_map_places.txt`, `pytest_green_map_places.txt`, `mypy_green_map_places.txt` | TDD-прогоны среза `T-005` (`2026-12-12`) | Красный → зелёный → `mypy` OK |
| `server_stdout.txt`, `server_stderr.txt` | Первичный лог запуска uvicorn (`2026-12-12`) | Без ошибок старта |
| `k6_smoke.txt`, `load_server_*.txt` | Первичный локальный smoke k6 (`2026-12-13`, 10 VU, 30 с) | `p(95)=165.86ms`, `0%` ошибок, `780/780` checks |
| `k6_render_runs.txt` | Живой Render + Neon (`tests/load/k6_nfr.js`, 3 прогона чтения по 219 req + Run 4 мутации 165 req, `2026-12-15`) | `0.00%` ошибок во всех 4 прогонах; `me p95 <= 488 мс`, `schedule p95 <= 477 мс`, `mutation p95 = 403 мс`; live Overpass Рим = `50` POI |
| `k6_stress_15m.txt`, `docker_rss_512m.txt` | 15-минутный непрерывный стресс в `--memory=512m` Docker (`4 420` iters, `34.3 rps`, 10 VU, `2026-12-15`) | `30 943 / 30 944` HTTP OK (1 сбой `GET /me`), `4 420 / 4 420` мутаций в БД, пик памяти `74.40 MiB / 512 MiB` (`<= 384 MiB`), `OOMKilled=false` |
| `map_perf_nfr.txt` | Карта 200 POI + 100 активностей + 99 линий (`tests/e2e/nfr_map_perf.mjs`, Chromium ANGLE D3D11, `2026-12-15`) | 30 с FPS: `49.83 >= 30`, `p95=33.4 мс <= 50`, `97.62% <= 50 мс`, `maxLongTask=117 мс <= 200`; 10 мин Heap: `56.33 MiB <= 400 MiB` |
| `cold_restart_verify.txt` | Холодный рестарт контейнера (`НФТ-23`, `docker stop/rm` -> новый контейнер на той же БД, `2026-12-15`) | Сессия `__Host-tf_sid`, поездка и место сохранены и редактируются |
| `backup_age.txt` | Учебный прогон `scripts/backup_db.ps1` (`2026-12-13`, `pg_dump` → `age` → расшифровка) | `plain_bytes=37905`, `sha256` совпадают (`decrypt_matches_plain=True`) |
| `backup_restore_verify.txt` | Полное восстановление `scripts/verify_backup_restore.ps1` в чистую БД `tripflow_restore_test` (`2026-12-15`) | `164 722 Б <= 40 MiB`, паритет 10 таблиц, `13` FK (`0` ошибок), старт FastAPI (`/health/ready=200`), RTO `37.63 с <= 4 ч` |
| `backup_ci_verify.txt` | Проверка `.github/workflows/backup.yml` и `backup-check.yml` (`НФТ-29..31`, `2026-12-15`) | Суточный `cron`, 40/280 MiB, контроль `36h` (симуляция `37h -> exit 1`) |
| `frontend_build.txt` | Сборка SPA (`npm --prefix frontend run build`, `2026-12-15`) | `tsc --noEmit && vite build`, 47 модулей, `built in 2.56s` |
| `mypy_final.txt` | Проверка типов (`.venv\Scripts\python.exe -m mypy backend db`, `2026-12-15`) | `Success: no issues found in 43 source files` |
| `pytest_final.txt` | Полный регресс backend (`.venv\Scripts\python.exe -m pytest -v`, `2026-12-15`) | `201 passed, 202 warnings in 24.12s` (unit + API на `tripflow_test`) |
| `server_smoke.txt` | Smoke live uvicorn (`GET /health/live`, `GET /`, `GET /api/v1/me`, `2026-12-14`) | `200 {"status":"ok"}`, `200` SPA, `401 UNAUTHORIZED` |
| `e2e_chromium.txt` | Playwright E2E в Chromium (`npx playwright test --project=chromium`, `2026-12-15`) | `6 passed (44.3s)` (`auth`, `trips`, `collaboration`, `schedule_map` с проверкой маркеров, превью и time-picker, `accessibility` ×2) |
| `e2e_all.txt` | Полный Playwright E2E по HTTPS (Chromium/Firefox/WebKit, `2026-12-15`) | `18 passed (3.2m)` (6 сценариев × 3 браузера, `tripflow_e2e`) |
| `render_deploy.txt` | История деплоя Render + Docker `vovchekkk/tripflow:lab10` + живая проверка | Живой Render проверен (`200`, 50 POI, 4x k6); финальный digest `sha256:24d17f8ae47fee2cd63bab92599002cae99c2615f2a2b2ffb546845a355e8116` |
