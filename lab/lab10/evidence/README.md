# Доказательства приёмки ДЗ 10 (TripFlow)

Каталог содержит полный неизменённый вывод прогонов и команды их получения. Тестовая среда:
Windows 11, Python 3.12.10 (venv `.venv`), PostgreSQL 18 (`localhost:5432`), база `tripflow_test`,
Node.js 22.22.2. Внешние геосервисы (Nominatim, Overpass) в тестах изолированы тестовыми адаптерами.

## Команды

| Файл | Команда | Итог |
|---|---|---|
| `pytest_red_collaboration.txt` | `.venv\Scripts\python.exe -m pytest tests/unit/collaboration tests/api/collaboration` (до реализации, заглушки `501 NOT_IMPLEMENTED`) | 30 failed, 5 passed |
| `pytest_green_collaboration.txt` | `.venv\Scripts\python.exe -m pytest` (после реализации `collaboration`) | 153 passed |
| `mypy_green_collaboration.txt` | `.venv\Scripts\python.exe -m mypy backend db` | Success, 37 файлов |
| `pytest_red_map_places.txt` | `.venv\Scripts\python.exe -m pytest tests/unit/map_places tests/api/map_places` (до реализации, заглушки `501 NOT_IMPLEMENTED`) | 27 failed, 3 passed |
| `pytest_green_map_places.txt` | `.venv\Scripts\python.exe -m pytest` (после реализации `map_places`) | 183 passed |
| `mypy_green_map_places.txt` | `.venv\Scripts\python.exe -m mypy backend db` | Success, 43 файла |
| `pytest_final.txt` | `.venv\Scripts\python.exe -m pytest -v` (финальная версия) | 183 passed |
| `mypy_final.txt` | `.venv\Scripts\python.exe -m mypy backend db` (финальная версия) | Success, 43 файла |
| `frontend_build.txt` | `npm --prefix frontend run build` (`tsc --noEmit` + `vite build`) | built in 2.21s |
| `server_smoke.txt` | запуск `.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000` + HTTP-пробы | health/live=200, root=200, me=401 |
| `e2e_all.txt` | `cd tests\e2e && npx playwright test` (HTTPS-стенд, Chromium/Firefox/WebKit) | 15 passed |
| `e2e_chromium.txt` | `npx playwright test --project=chromium` | 5 passed |
| `k6_smoke.txt` | `docker run ... grafana/k6 run tests/load/k6_smoke.js` | p(95)=166 мс, 0% ошибок, 780/780 checks |
| `backup_age.txt` | `powershell -File scripts\backup_db.ps1 -DatabaseUrl <url>` | sha256 совпадают, `decrypt_matches_plain=True` |
| `load_server_out.txt`, `load_server_err.txt` | лог uvicorn для нагрузочного прогона | — |
| `render_deploy.txt` | `docker build`/`docker push` образа `vovchekkk/tripflow:lab10` + логи Render (прод-профиль) | дефект readiness `503` → исправление; digest `sha256:1dc66458…` |

## Коммиты TDD (красный → зелёный)

| Коммит | Сообщение | Что фиксирует |
|---|---|---|
| `05bd70e` | ДЗ 10 (T-004): тесты collaboration до реализации (красный коммит) | тесты + заглушки `collaboration` |
| `2eaf23c` | ДЗ 10 (T-004): реализация модуля collaboration и доказательства зелёного прогона | реализация `collaboration` |
| `b544264` | ДЗ 10 (T-005): тесты map-places до реализации (красный коммит) | тесты + заглушки `map_places` |
| `e4d0c23` | ДЗ 10 (T-005): реализация модуля map-places и доказательства зелёного прогона | реализация `map_places` |
| `1f9d6e7` | ДЗ 10 (T-006..T-008): фронтенд SPA и раздача статики | фронтенд `frontend/**`, `_mount_spa` |

Финальная версия фиксируется последним коммитом ветки `lab10` (см. `git rev-parse HEAD`).

## Срез T-009 (E2E, нагрузка, бэкап)

* E2E-набор — `tests/e2e/` (Playwright, HTTPS-стенд, база `tripflow_e2e`, `RATE_LIMIT_MULTIPLIER=1000`).
* Нагрузка — `tests/load/k6_smoke.js` (k6 в Docker).
* Бэкап — `scripts/backup_db.ps1` (`pg_dump` + `age` v1.4.0 в Docker; ключ генерируется вне репозитория).
* Найденный E2E дефект CSRF-bootstrap исправлен; регрессия — `tests/api/auth/test_csrf_bootstrap.py`.
* Полные результаты T-009 — в `lab/lab10/report.md` §14 и [docs/testing.md](../../../docs/testing.md) §13.

## Прод-развёртывание (Render + Neon)

* Образ `docker.io/vovchekkk/tripflow:lab10` (публичный репозиторий Docker Hub).
* Render Web Service из Docker-образа; переменные окружения `DATABASE_URL` (Neon, `?sslmode=require`),
  `POI_HMAC_SECRET`, `TRUSTED_ORIGIN` — значения хранятся только в Render, не в репозитории.
* Найденный в проде дефект readiness (Neon отклоняет стартовый параметр `options` в пуле соединений)
  исправлен — коммит `b5777f8`; подробности — `lab/lab10/report.md` §15.
* Полные команды и выводы — в `render_deploy.txt`.

## Сбои и отступления

* Красные прогоны содержат `501 NOT_IMPLEMENTED` / `NotImplementedError` — падение происходит из-за
  отсутствия поведения, а не из-за ошибок импорта или сбора тестов.
* Независимое ревью (отдельная сессия, режим `ask`) не смогло самостоятельно воспроизвести прогоны —
  в режиме без правок нет инструмента выполнения команд; выводы ревью основаны на этих сохранённых файлах.
