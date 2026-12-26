# ДЗ 11. Фича в проекте соседа

## 1. Участники, методика и репозитории
- **Исполнитель:** `vovchekkk`, свой репозиторий: `https://github.com/irit-urfu/aidev-vovchekkk`
- **Владелец проекта (сосед):** `ivolzok` (Иван Козлов), исходный репозиторий: `https://github.com/irit-urfu/aidev-ivolzok`
- **Fork и ветка разработки:** `https://github.com/vovchekkk/aidev-ivolzok`, ветка `lab11-vovchekkk` (прямой push в `irit-urfu/aidev-ivolzok` запрещён правами доступа, поэтому работа велась через fork)
- **Методика:** `https://github.com/Den-box/agent-development-method`, тег **`v0.5.0`** (`4a573d0`), закрытый режим (`projects/aidev-ivolzok/` с собственным локальным git `c3c20cd` → `e82bf9c`, в репозиторий соседа не попадает), пайплайны `pipelines/init.md` и `pipelines/feature.md`, скиллы `scale`, `testing`, `review-and-accept`, `acceptance`.
- **Согласование фичи (Issue):** https://github.com/irit-urfu/aidev-ivolzok/issues/32
- **Подтверждение владельца до кода:** https://github.com/irit-urfu/aidev-ivolzok/issues/32#issuecomment-7906107492
- **PR в репозиторий соседа:** https://github.com/irit-urfu/aidev-ivolzok/pull/34
- **Комментарий независимого ревью в PR #34:** https://github.com/irit-urfu/aidev-ivolzok/pull/34#issuecomment-7908672347
- **Приёмка владельца в PR #34:** https://github.com/irit-urfu/aidev-ivolzok/pull/34#issuecomment-7921393431 (`Принято`)
- **Статус задания:** `Готов` (подтверждено владельцем `ivolzok` и исполнителем `vovchekkk`).

---

## 2. «Перед началом» и инициализация по `pipelines/init.md`
Исходная версия `main` (`2451726`) запущена и проверена **без изменений кода** в изолированной тестовой среде (Windows x64, .NET SDK `10.0.103` / target `net8.0`, `dotnet-ef` `10.0.14`, Node.js `v22.22.2`, npm `10.9.7`, Python `3.12.10`, локальный PostgreSQL 18, тестовая БД `tripsplit_lab11`):

1. `dotnet test server/TripSplit.sln` → **105 пройдено, 0 не пройдено, 0 пропущено** (3 с).
2. `cd client; npm ci; npm run test:install; npm test; npm run build`:
   - До установки браузера `npm run test:install` 24 из 25 тестов упали из-за отсутствующего бинарника Chromium; после `npm run test:install` прошли **25 из 25** тестов Playwright (24.8 с), `next build` собрал 9 маршрутов.
3. Применение миграций `AuthDbContext`, `TripsDbContext`, `ExpensesDbContext` к пустой БД `tripsplit_lab11` и запуск `dotnet run --no-build --project server/TripSplit.Api --urls http://127.0.0.1:5080` → `GET /healthz` вернул `200 {"status":"ok"}`.
4. По 5 блокам `pipelines/init.md` собраны и согласованы с пользователем рабочие документы в `projects/aidev-ivolzok/` (`AGENTS.md`, `environment.md`, `conflicts.md` с `К-1`..`К-4`, выжимки `business-analysis.md`, `vision.md`, `product.md`, `design.md`, `spec.md`, `architecture.md`, `testing.md`). Production и реальные секреты не использовались.

---

## 3. Анализ затронутой части и постановка фичи (`T-012`)

### 3.1. Затронутая часть проекта
- **Стек:** C# / .NET 8 (ASP.NET Core Minimal API, EF Core 8, `Npgsql`, xUnit + EF InMemory), Next.js `14.2.35` / React `18.3.1` / TypeScript `5.7.2` (strict), Playwright `1.49.1`, PostgreSQL.
- **Затронутые модули:**
  - `server/TripSplit.Api/Features/Expenses/ExpenseEndpoints.cs` — обработчик `GET /api/trips/{id}/feed`.
  - `server/TripSplit.Infrastructure/Expenses/FeedService.cs` — выборка трат/переводов, сортировка `date DESC, id DESC`, права `ITripMutationAccess`, подпись и проверка HMAC-курсора.
  - `server/TripSplit.Domain/Expenses/ITransferFeedReader.cs` и `server/TripSplit.Infrastructure/Expenses/TripLedger.cs` — чтение переводов для ленты из `transfers` (индекс `ix_transfers_feed`).
  - `client/app/trips/[id]/page.tsx`, `client/features/expenses/ExpenseFeed.tsx`, `client/app/globals.css` — мобильный экран поездки Э-6 (`360–430 px`).
- **Текущее поведение до доработки:** `GET /api/trips/{id}/feed` возвращал только смешанный список трат и переводов; UI не имел переключателя фильтра по типу.
- **Соглашения и ограничения:** суммы строго в целых копейках, без новых таблиц и миграций БД, без изменений расчёта долгов и функций `Out of Scope` (`docs/spec.md` §1.2), интерактивные элементы на `360/430 px` `≥ 44×44 px` без горизонтального скролла (`NFR-002`), русские тексты по словарю `docs/vision.md`.

### 3.2. Выбранная фича, ФТ, НФТ и границы
- **Пользователь:** авторизованный участник (`MEMBER`) или Владелец (`OWNER`) в `ACTIVE` или `CLOSED` поездке.
- **Потребность и сценарий:** быстро отбирать в ленте только траты или только переводы (например, чтобы найти неподтверждённые `PENDING` переводы) через переключатель **«Все»** / **«Траты»** / **«Переводы»** с сохранением курсорной пагинации.
- **ФТ и контракт:** обратно совместимое расширение `GET /api/trips/{id}/feed?cursor=&limit=50&kind=` в [`docs/api.md`](https://github.com/vovchekkk/aidev-ivolzok/blob/lab11-vovchekkk/docs/api.md) (`kind` = `EXPENSE` | `TRANSFER` или не передан; невалидный/пустой `kind` и курсор от другого `kind` → `400 bad_request`).
- **Применимые НФТ:** NFR-001 (отказ от лишнего запроса ненужной сущности и SQL-пагинация по `ix_transfers_feed`), NFR-002 (`360/430 px`, `≥ 44×44 px`), NFR-005 (`401`/`403`/`404`, HMAC-подпись курсора с привязкой к `tripId` и `kind`).
- **Не входит:** фильтры по участникам/датам/суммам/статусам, текстовый поиск, категории, графики, экспорт (`Out of Scope`), миграции БД.
- **План и задание в проекте соседа:** [`tasks/T-012.md`](https://github.com/vovchekkk/aidev-ivolzok/blob/lab11-vovchekkk/tasks/T-012.md) (ADR не создавался, так как не вводилось новое дорогое архитектурное решение).

---

## 4. Хронология коммитов, независимые проверки и доказательства

| Этап | Коммит | Назначение и результат |
|---|---|---|
| План и контракт | [`80e689a`](https://github.com/vovchekkk/aidev-ivolzok/commit/80e689a) | Расширение `GET /trips/{id}/feed?kind=` в `docs/api.md` и задание `tasks/T-012.md` |
| Красный коммит | [`5e321e1`](https://github.com/vovchekkk/aidev-ivolzok/commit/5e321e1) | Приёмочные тесты из отдельной изолированной сессии тестирования (`FeedKindFilterTests.cs` — 12 кейсов, `feed-filter.spec.ts` — 8 кейсов) + снимок дерева тестов |
| Зелёный коммит | [`1394418`](https://github.com/vovchekkk/aidev-ivolzok/commit/1394418) | Реализация на сервере и клиенте: 117/117 серверных тестов, `next build`, 33/33 Playwright, PG18 E2E |
| Исправления по ревью | [`98649b9`](https://github.com/vovchekkk/aidev-ivolzok/commit/98649b9) | Закрытие 4 замечаний независимого ревью, модульные тесты `TripLedgerFeedTests.cs` и дополнение приёмочных тестов |

### Красный прогон на исходной версии (до кода, коммит `5e321e1`)
- `dotnet test server/TripSplit.sln --filter "FullyQualifiedName~FeedKindFilterTests"` → код выхода `1`, компиляция успешна, **0 пройдено, 12 не пройдено, 0 пропущено** (фильтр не работал, невалидный `kind` и перекрёстные курсоры давали `200 OK` вместо `400 BadRequest`).
- `Push-Location client; npx playwright test tests/feed-filter.spec.ts; Pop-Location` → код выхода `1`, **8 не пройдено** (отсутствовали кнопки «Все»/«Траты»/«Переводы» и восстановление курсора после `reload()`).

### Объяснение дополнения тестов после красного коммита
Ни один тест и ни одно ожидание красного коммита `5e321e1` не удалялись и не ослаблялись (единственная правка в существующем тесте — замена суммы перевода `50` на `77` в сценарии сброса фильтра для усиления проверки отрисовки новой карточки). После первого прохода независимого ревью приёмочные тесты были возвращены на дополнение в отдельную тестовую сессию (добавлены проверка `CountingTransferFeedReader.Calls == 0`, проверка убывания `AssertDescendingOrder` на `ALL`, права `ACTIVE`-поездки, удаление/сохранение во время `loadMore`, дедупликация при старой дате, `500` на `loadMore` и проверка `360/430 px` для «Переводов» и `moreError`), а также добавлен модульный тест `TripLedgerFeedTests.cs` для `TripLedger.ListPageAsync`.

### Фактический вывод финальных проверок (на `98649b9`)
- **Серверные тесты (`dotnet test server/TripSplit.sln`):**
  `Пройден! : не пройдено 0, пройдено 119, пропущено 0, всего 119, длительность 4 s. - TripSplit.Tests.dll (net8.0)`
- **Сборка фронтенда (`cd client; npm run build`):**
  `✓ Compiled successfully`, `Generating static pages (9/9)`.
- **Браузерные тесты (`cd client; npm test`):**
  `36 passed (38.6s)` (включая `feed-filter.spec.ts` 11/11 на `360px` и `430px` с проверками `scrollWidth === clientWidth` и размеров контролов `≥ 44×44 px`).
- **Проверка неизменности дерева тестов:**
  - `python ..\agent-development-method\scripts\check_test_tree.py check client\tests ..\agent-development-method\projects\aidev-ivolzok\tasks\manifests\client-tests.json` → `Дерево приёмочных тестов не изменилось` (код `0`).
  - Сверка SHA-256 всех 18 исходных файлов `.cs`/`.csproj` в `server/TripSplit.Tests` по `server-sources.json` → `Server sources diffs: []` (исключены каталоги сборки `bin/`/`obj/`, которые `check_test_tree.py` не фильтрует).
- **Сквозная проверка с реальным API, PostgreSQL 18 (`tripsplit_lab11`) и локальным тестовым SMTP:**
  `E2E POSTGRES PASS: tripId= 4 all=3, expense_pages=[1,1], transfer=1, invalid_kind=400, cross_cursor=400`

---

## 5. Независимое ревью и аудит полноты
- **Первый проход (на `1394418`, отдельная read-only сессия на модели `pro` без выводов автора):** вердикт **«на доработку»**. Выявлены 4 замечания:
  1. Зависание `loadingMore` / `feedLoading` в `TripPage` при удалении или сохранении траты во время активного запроса (из-за отмены `finally` по `loadSeq.current++`) → **исправлено** явным сбросом флагов в `handleDeleted` и `saved`.
  2. Возможный дубль карточки при `saved()` со старой датой + `loadMore()` и отсутствие tie-break по `kind` → **исправлено** дедупликацией по `${item.kind}-${item.id}` в `loadMore` и сортировкой по `date DESC, id DESC, kind ASC`.
  3. Пробелы доказательств: не проверялось `Calls == 0` у `ITransferFeedReader` и `TripLedger.ListPageAsync` → **закрыто** через `CountingTransferFeedReader` (отдельная тестовая сессия) и `TripLedgerFeedTests.cs`.
  4. Манифест `server-tests.json` включал `bin/`/`obj/` → **исправлено** на чистый манифест исходников `server-sources.json` (с сохранением `check_test_tree.py` для `client/tests`).
- **Повторное подтверждающее ревью (на `98649b9`, отдельная read-only сессия на модели `pro`):** вердикт **`без подтверждённых замечаний`** (код, тесты, границы, отсутствие секретов и комментариев, закрытие всех 4 замечаний подтверждены).
- **Приёмка владельцем:** владелец `ivolzok` подтвердил приёмку в [PR #34](https://github.com/irit-urfu/aidev-ivolzok/pull/34#issuecomment-7921393431) (`Принято`); исполнитель `vovchekkk` подтвердил итоговый статус `Готов` после ручной проверки локально запущенного UI (`http://localhost:3000`).

---

## 6. Непроверенное
1. **Нагрузочное тестирование NFR-001 (50 VU, p95/p99) и `EXPLAIN ANALYZE`:** под 50 виртуальными пользователями и по `EXPLAIN` на PostgreSQL планы запросов не измерялись.
2. **Целевая СУБД PostgreSQL 16:** локальная проверка выполнена на PostgreSQL 18 (`tripsplit_lab11`, см. К-3).
3. **Интерактивный клик-тест браузера на живом API и физическом смартфоне:** UI проверен 36 тестами Playwright с моками `/api/*` и `api-proxy.spec.ts`, а API + PostgreSQL — отдельным сквозным HTTP-прогоном.
4. **Мутационное тестирование изменённых строк и стенд Yandex Cloud / Figma-макеты:** не выполнялись.

---

## 7. Процесс: промпты, решения человека, ошибки агента, время и расход
- **Ключевые промпты пользователя:**
  1. Прочитать `lab/lab11/task.md` и поэтапно выполнить все требования.
  2. Разобрать назначение приложения и выбрать full-stack фичу («Фильтрация ленты операций по типу»), создать Issue #32 и получить подтверждение владельца.
  3. Закрыть первый пробный PR (до методики), жёстко откатить ветку `lab11-vovchekkk`, склонировать `Den-box/agent-development-method` (`v0.5.0`) и переделать задачу строго по методике с отдельными сессиями тестирования и ревью, минимальным PR в личном репозитории и полным отчётом здесь.
- **Решения человека:** выбор full-stack фичи; откат первой попытки ради строгого соблюдения `Den-box/agent-development-method` на теге `v0.5.0`; согласование 5 блоков `pipelines/init.md` (закрытый режим, локальная БД `tripsplit_lab11`, fork-workflow); передача PR #34 владельцу `ivolzok` на финальную приёмку.
- **Ручные правки кода человеком:** отсутствуют.
- **Ошибки агента и их исправления:**
  1. В начале работы не была подключена методика `Den-box/agent-development-method`, из-за чего первый PR (#33 в `aidev-ivolzok`) был отклонён пользователем, закрыт, очищен от привязок и переделан с нуля по `v0.5.0`.
  2. При откате первой попытки агент по ошибке закрыл PR #34 и удалил ветку `lab11` в личном репозитории `aidev-vovchekkk` (временно восстановил по `reflog`, затем по указанию пользователя убрал до финала и вернул на `lab10`).
  3. На первом запуске `npm test` в `client/` не был установлен Chromium (`npm run test:install`).
  4. На одном из промежуточных прогонов `next build` упал из-за расширения типа `kind: string` в `.sort()` — исправлено явной типизацией `FeedItem`.
  5. При первом `git push origin` получен отказ прав в `irit-urfu/aidev-ivolzok` — настроен fork `vovchekkk/aidev-ivolzok`.
  6. В первом манифесте тестов сервера `check_test_tree.py` захватил `bin/`/`obj/` — заменено проверкой `server-sources.json` (18 исходных файлов) и `check_test_tree.py` на `client/tests`.
- **Время и расход:**
  - Общее время с учётом ожидания ответа владельца в Issue #32 (~1 час) и полной переработки по методике — около 2,5 часов (`11:59` – `~14:30` без учёта паузы, финал `~15:15` +05:00).
  - Инструмент: Antigravity CLI (основная сессия и отдельные изолированные сессии тестирования и ревью).
  - **Расход по счётчику (`Today` / `7d`):**
    - До начала: `Today: 40.9K │ 7d: 40.9K` (остаток 7d-квоты: `58.5%`).
    - После завершения: `Today: 2.6M │ 7d: 2.6M` (остаток 7d-квоты: `29.5%`).
    - Итого за задачу: `2.6M - 40.9K ≈ 2.56M` токенов (израсходовано `29.0%` 7-дневной квоты).

  До начала:

  ![Расход до начала](evidence/tokens-before.png)

  После завершения:

  ![Расход после завершения](evidence/tokens-after.png)
