# AGENTS.md — TripFlow

Память проекта для агентов разработки. Читать в начале каждой сессии. При противоречии между документами прав верхний по иерархии документ — сообщите об этом пользователю.

## Что это
Учебный проект курса «Разработка с помощью ИИ» (УрФУ, ИРИТ-РТФ): **TripFlow** — веб-сервис совместного планирования поездок. В ДЗ 7 реализуется и тестируется первая изолированная backend-фича — модуль `schedule` (Блок 4: расписание дня и OCC). Стек: Python 3.12, FastAPI, Pydantic v2, PostgreSQL (`psycopg` 3 + `psycopg_pool`, макс. 3 соединения), `pytest` + `httpx`, `mypy`. Все пользовательские тексты — на русском.

## Порядок чтения документов
1. `docs/vision.md` — цели, метрики `М-1..М-4`, бизнес-правила `БП-1..БП-10`, **словарь**.
2. `docs/product.md` — роли `Р-1..Р-4`, сценарии `С-1..С-5`, истории `И-1..И-6`.
3. `docs/spec.md` — `ФТ`, `НФТ`, блоки разработки (§3.2.0a), раздел «Не входит в MVP» (§1.4).
4. `docs/design.md` — тексты ошибок и эталонные тестовые данные (§2.8).
5. `docs/architecture.md`, `docs/adr/` — архитектура, слои, границы модулей, правила команды.
6. `docs/api.md`, `docs/data-model.md` — контракты API и схема БД (менять только с согласия человека).
7. `docs/testing.md` — проверки `ПР-ФТ-*`, `ПР-НФТ-*` и матрица автотестов (`SCH-U-*`, `SCH-A-*`).
8. `docs/tasks.md` и назначенный файл `tasks/T-000.md` или `tasks/T-001.md`.

## Устройство кода (после `T-000`)
- `db/migrations/` и `db/migrate.py` — SQL-миграции PostgreSQL по `docs/data-model.md`.
- `backend/app/shared/` — `config`, `db` (`ConnectionPool` max 3, `with_tx`), `errors`, `json_depth`, `auth`, `csrf`, `poi_token`.
- `backend/app/modules/schedule/` — роутер FastAPI, схемы Pydantic, сервис, репозиторий модуля `schedule`.
- `tests/unit/schedule/`, `tests/api/schedule/`, `tests/helpers/` — автотесты `pytest` по `docs/testing.md`.

## Команды (проверены в `T-000`, Windows / cmd.exe)
- Окружение и зависимости: `python -m venv .venv` и `.venv\Scripts\python.exe -m pip install -e ".[dev]"`
- Проверка типов: `.venv\Scripts\python.exe -m mypy backend db`
- Миграции БД: `set DATABASE_URL=postgresql://postgres@localhost:5432/tripflow&& .venv\Scripts\python.exe -m db.migrate` (переменная `DATABASE_URL` также может быть задана в `.env`)
- Все тесты: `.venv\Scripts\python.exe -m pytest`
- Только unit / API тесты: `.venv\Scripts\python.exe -m pytest tests/unit` / `.venv\Scripts\python.exe -m pytest tests/api`
- Тестовая БД для `tests/helpers/db.py`: переменная `TEST_DATABASE_URL` (по умолчанию `postgresql://postgres@localhost:5432/tripflow_test`)

## Как работаем (TDD и границы)
- **Сначала тесты, потом код:** напишите тесты по `docs/testing.md`, запустите и зафиксируйте падение до реализации.
- Работайте строго в границах назначенного файла `tasks/T-NNN.md` и своей ветки (`lab7` или `feat/...`).
- **Терминология (`docs/vision.md`):** запрещены синонимы «путешествие», «точка», «локация», «инвайт», «организатор», «событие», «достопримечательность». Только: **поездка, место, место из каталога, пользовательское место, приглашение, участник, владелец, редактор, день, активность, версия дня**.

## Чего нельзя
- Нельзя менять `docs/api.md`, `docs/data-model.md` и `db/migrations/` без согласования с пользователем.
- Нельзя править ожидания тестов под ошибки реализации; падает тест — чините код или остановитесь и спросите.
- Нельзя трогать модули вне своего задания и добавлять функции из `spec.md` §1.4 (`ФТ-15`, `ФТ-16`, `ФТ-31`, `ФТ-39`, `ФТ-41`).
- Нельзя склеивать SQL-строки и использовать f-строки в SQL (только параметры `psycopg` `%s`), делать `SELECT COUNT(*) FROM activities` без `trip_id` и `day_date`, вызывать внешние HTTP/Argon2id внутри транзакции, конвертировать `visitTime` через часовой пояс сервера.
- Нельзя хранить секреты, токены, пароли и `.env` в репозитории или печатать их в логи.

## Дизайн и Figma (для задач дизайна)
- Файл Figma: `ARzP87K4Xs3YxOOiW6Zg0a`, страница «Page 1»; работа только через `figma-console` MCP (в каждый вызов передавать `fileKey: "ARzP87K4Xs3YxOOiW6Zg0a"`, `figma_navigate` не вызывать, использовать `setCurrentPageAsync` / `getNodeByIdAsync`).

## Отчёт в конце задачи
1. Что сделано, какие ФТ закрыты, команды и полный вывод тестов.
2. **Сбои и отступления:** ошибки инструментов, упавшие попытки, расхождения с документами, что не проверено.
