# Контракт API: TripFlow

Единый договор между фронтендом (SPA) и бэкендом (Python / FastAPI) по требованиям [spec.md](spec.md#312-программные-интерфейсы-software-interfaces). Разработчики блоков фронтенда и бэкенда реализуют взаимодействие строго по этому файлу. Самостоятельно менять контракт запрещено (см. [architecture.md](architecture.md#8-правила-команды-разработки)).

---

## 0. Общие соглашения

* **Базовый URL:** `/api/v1` (единый origin с раздачей статики SPA).
* **Формат:** JSON UTF-8 (`Content-Type: application/json`), поля в `camelCase`. Даты в формате `YYYY-MM-DD`, время посещения — `HH:mm` (локальное время города назначения, БП-10), координаты WGS 84 (`lat`, `lon`).
* **Лимиты входящих тел (НФТ-9):** размер ≤ 32 KiB, глубина вложенности JSON ≤ 10, неизвестные поля отклоняются с `400 VALIDATION_FAILED`.
* **Аутентификация (ФТ-6):** серверная сессия в cookie `__Host-tf_sid` (`HttpOnly; Secure; SameSite=Lax; Path=/`).
* **Защита от CSRF (НФТ-5):** для всех мутаций (`POST`, `PUT`, `PATCH`, `DELETE`) обязательны валидный заголовок `Origin` и совпадение cookie `tf_csrf` с заголовком `X-CSRF-Token` (паттерн Double Submit Cookie). При несовпадении — `403 CSRF_FORBIDDEN`.
* **Формат ошибок (НФТ-28, НФТ-38):** без утечек `stack trace`:
```json
{
  "error": "TRIP_LIMIT_EXCEEDED",
  "message": "Достигнут лимит 50 поездок. Удалите одну из существующих, чтобы создать новую",
  "requestId": "550e8400-e29b-41d4-a716-446655440000",
  "fields": []
}
```
Для ошибок валидации полей (`400 VALIDATION_FAILED`) заполняется массив `fields`: `[{"field": "endDate", "message": "Дата окончания должна быть не раньше даты начала"}]`.
При переполнении диска БД > 85 % (НФТ-14) мутации создания возвращают `507 STORAGE_LIMIT_EXCEEDED`; при переполнении очереди пула БД (НФТ-13) — `503 DATABASE_BUSY`; при срабатывании лимитера (НФТ-3) — `429 RATE_LIMITED` с заголовком `Retry-After`.

---

## 1. Реестр операций API

### Модуль `auth` (Блок 1) и системные пробы
| Операция | Закрывает | Доступ | Назначение и ответ | Основные ошибки |
|---|---|---|---|---|
| `POST /auth/register` | ФТ-1, ФТ-2, ФТ-3, ФТ-4 | Р-1 Гость | Создаёт учётную запись (email, login, password) без авто-входа → `201 Created` (`{id, login, email}`) | `400 VALIDATION_FAILED` (формат/занятый email или login, пароль < 12 или = login), `429` (3/ч) |
| `POST /auth/login` | ФТ-5, ФТ-6 | Р-1 Гость | Проверяет Argon2id, ставит cookie `__Host-tf_sid` и `tf_csrf` → `200 OK` (`{user: {id, login, email}}`) | `401 AUTH_INVALID_CREDENTIALS`, `400 VALIDATION_FAILED`, `429` (5/15 мин или очередь Argon2id) |
| `POST /auth/logout` | ФТ-7 | Р-2..Р-4 | Удаляет сессию в БД, очищает `__Host-tf_sid` (`Max-Age=0`) → `200 OK` | `401 UNAUTHORIZED` |
| `GET /me` | ФТ-8 | Р-2..Р-4 | Возвращает `{id, login, email}` текущей сессии → `200 OK` | `401 UNAUTHORIZED` |
| `GET /health/live` | НФТ-24 | Все | Проверка процесса без БД (< 50 мс) → `200 OK` (`{status: "ok"}`) | — |
| `GET /health/ready` | НФТ-24 | Все | Проверка связи с PostgreSQL (таймаут 2 с) → `200 OK` | `503 SERVICE_UNAVAILABLE` |

### Модуль `trips` (Блок 2)
| Операция | Закрывает | Доступ | Назначение и ответ | Основные ошибки |
|---|---|---|---|---|
| `GET /geo/cities?q={query}` | ФТ-9, НФТ-3 | Р-2..Р-4 | Прокси геопоиска городов в Nominatim API → `200 OK` (`{items: [{name, lat, lon}]}`) | `400`, `401`, `429` (10/мин), `502 GEO_UNAVAILABLE` |
| `GET /trips?page={n}&q={query}` | ФТ-12, Л11-ФТ-1..Л11-ФТ-5 | Р-2..Р-4 | Список поездок пользователя (`startDate DESC, id ASC`, по 20 на страницу) с необязательным поиском по названию без учёта регистра → `200 OK` (`{items, page, total}`) | `401`, `400 VALIDATION_FAILED` |
| `POST /trips` | ФТ-9, ФТ-10 | Р-2..Р-4 | Создаёт поездку и участника `owner` (1..60 дней, лимит 50) → `201 Created` | `400` (даты/название), `401`, `409 TRIP_LIMIT_EXCEEDED` |
| `GET /trips/:id` | ФТ-11, ФТ-13 | Р-3, Р-4 | Карточка поездки (город, даты, версия, роль, массив дат) → `200 OK` | `401`, `403 FORBIDDEN`, `404 NOT_FOUND` |
| `PATCH /trips/:id` | ФТ-14, ФТ-27 | Р-3 Владелец | Переименование поездки с `expectedVersion` (инкремент `version`) → `200 OK` | `400`, `403 FORBIDDEN` (для редактора), `409 TRIP_VERSION_CONFLICT` |
| `DELETE /trips/:id` | ФТ-17, ФТ-27, БП-9 | Р-3 Владелец | Каскадное необратимое удаление поездки и связанных записей → `204 No Content` | `403 FORBIDDEN` (для редактора), `404` |

### Модуль `collaboration` (Блок 3)
| Операция | Закрывает | Доступ | Назначение и ответ | Основные ошибки |
|---|---|---|---|---|
| `POST /trips/:id/invites` | ФТ-18, ФТ-20, БП-3 | Р-3 Владелец | Приглашение по `login` (1 + M + P ≤ 20, лимит 20/сутки) → `201 Created` | `403`, `404 USER_NOT_FOUND`, `409 MEMBER_LIMIT_EXCEEDED` / `ALREADY_MEMBER_OR_PENDING`, `429` |
| `GET /trips/:id/members` | ФТ-24 | Р-3, Р-4 | Список участников (логин, роль); активные приглашения — только для Р-3 → `200 OK` | `401`, `403` |
| `DELETE /trips/:id/members/:userId` | ФТ-25 | Р-3 Владелец | Исключение участника, перевод приглашения в `revoked` → `204 No Content` | `400` (нельзя исключить себя), `403`, `404` |
| `DELETE /trips/:id/members/me` | ФТ-26 | Р-4 Редактор | Добровольный выход редактора, перевод приглашения в `revoked` → `204 No Content` | `400 OWNER_CANNOT_LEAVE` / `403` (для владельца) |
| `GET /invites` | ФТ-24a, ФТ-19 | Р-2..Р-4 | Список входящих `pending` приглашений текущего пользователя → `200 OK` | `401` |
| `POST /invites/:inviteId/accept` | ФТ-21, ФТ-19 | Приглашённый | Принятие приглашения → `revoked` если истекло/отозвано, иначе `accepted` + `editor` → `200 OK` | `403`, `404`, `409 INVITE_NOT_PENDING` / `MEMBER_LIMIT_EXCEEDED` |
| `POST /invites/:inviteId/reject` | ФТ-22, ФТ-19 | Приглашённый | Отклонение приглашения (`rejected`) → `200 OK` | `403`, `404`, `409 INVITE_NOT_PENDING` |
| `POST /invites/:inviteId/revoke` | ФТ-23, ФТ-19 | Р-3 Владелец | Отзыв отправленного приглашения (`revoked`) → `200 OK` | `403`, `404`, `409 INVITE_NOT_PENDING` |

### Модуль `schedule` (Блок 4 — целевая фича ДЗ 7)
| Операция | Закрывает | Доступ | Назначение и ответ | Основные ошибки |
|---|---|---|---|---|
| `GET /trips/:id/days/:date` | ФТ-11, ФТ-42, ФТ-45, ФТ-49 | Р-3, Р-4 | Состояние дня (`dayVersion`, активности по `sortOrder` с `isOutsideCity`) → `200 OK` | `400 VALIDATION_FAILED` / `DATE_OUT_OF_TRIP_RANGE`, `401`, `403`, `404` |
| `POST /trips/:id/days/:date/activities` | ФТ-11, ФТ-29, ФТ-36, ФТ-43, ФТ-44, ФТ-49 | Р-3, Р-4 | Добавляет активность (`placeId` или `poiToken`, `expectedDayVersion`, опц./обяз. `Idempotency-Key`, ленивый `TripDayState`, лимит 100) → `201 Created` | `400 VALIDATION_FAILED` / `DATE_OUT_OF_TRIP_RANGE` / `INVALID_POI_TOKEN`, `403`, `404 PLACE_NOT_FOUND`, `409 DAY_ACTIVITY_LIMIT_EXCEEDED` / `DAY_VERSION_CONFLICT` / `IDEMPOTENCY_CONFLICT` |
| `PUT /trips/:id/days/:date/activities/reorder` | ФТ-28, ФТ-45, БП-5, БП-7 | Р-3, Р-4 | Перестановка `[activityIds]` с `expectedDayVersion` (`SELECT FOR UPDATE`) → `200 OK` (`{tripId, dayDate, dayVersion, activities}`) | `400 VALIDATION_FAILED` / `DATE_OUT_OF_TRIP_RANGE`, `403`, `404`, `409 DAY_VERSION_CONFLICT` |
| `PATCH /trips/:id/days/:date/activities/:activityId` | ФТ-32, ФТ-43, БП-5, БП-7, БП-10 | Р-3, Р-4 | Обновляет `visitTime` (`"HH:mm"` или `null`) с `expectedDayVersion` без смены `sortOrder` → `200 OK` | `400 VALIDATION_FAILED` / `DATE_OUT_OF_TRIP_RANGE`, `403`, `404`, `409 DAY_VERSION_CONFLICT` |
| `DELETE /trips/:id/days/:date/activities/:activityId?expectedDayVersion={n}` | ФТ-30, ФТ-46, БП-6, БП-7 | Р-3, Р-4 | Удаляет активность, смыкает `sortOrder`, поднимает `dayVersion` → `200 OK` (`{tripId, dayDate, dayVersion, activities}`) | `400 VALIDATION_FAILED` / `DATE_OUT_OF_TRIP_RANGE`, `403`, `404`, `409 DAY_VERSION_CONFLICT` |

### Модуль `map-places` (Блок 5)
| Операция | Закрывает | Доступ | Назначение и ответ | Основные ошибки |
|---|---|---|---|---|
| `GET /trips/:id/pois?bbox=...` | ФТ-35, НФТ-3 | Р-3, Р-4 | Запрос мест из каталога в видимой области через Overpass API, выдача подписанных `poiToken` (TTL 24 ч) → `200 OK` | `400` (неверный bbox), `403`, `429` (2/мин), `502 OVERPASS_UNAVAILABLE` |
| `GET /trips/:id/places?q={query}` | ФТ-38, Л12-ФТ-1..Л12-ФТ-4 | Р-3, Р-4 | Каталог мест поездки (`origin`, координаты, `isUsed`, `isOutsideCity`) с необязательным поиском по названию без учёта регистра → `200 OK` | `400 VALIDATION_FAILED`, `401`, `403` |
| `POST /trips/:id/places` | ФТ-37, БП-8 | Р-3, Р-4 | Создание пользовательского места `custom` (название 1..150, координаты, лимит 300) → `201 Created` | `400`, `403`, `409 CUSTOM_PLACE_LIMIT_EXCEEDED` |
| `DELETE /trips/:id/places/:placeId` | ФТ-40, БП-6 | Р-3, Р-4 | Удаление места, если оно не задействовано ни в одной активности → `204 No Content` | `403`, `404`, `409 PLACE_IN_USE` |

---

## 2. Примеры ключевых контрактов (данные из `testing.md` и `design.md`)

### Создание поездки (`POST /trips`)
Запрос:
```json
{
  "title": "Выходные в Риме",
  "cityName": "Rome, Italy",
  "cityLat": 41.8902,
  "cityLon": 12.4922,
  "startDate": "2026-05-15",
  "endDate": "2026-05-18"
}
```
Ответ `201 Created`:
```json
{
  "id": "b1a2c3d4-1111-4000-8000-000000000001",
  "title": "Выходные в Риме",
  "cityName": "Rome, Italy",
  "cityLat": 41.8902,
  "cityLon": 12.4922,
  "startDate": "2026-05-15",
  "endDate": "2026-05-18",
  "version": 1,
  "role": "owner",
  "days": ["2026-05-15", "2026-05-16", "2026-05-17", "2026-05-18"]
}
```
Ошибка при невалидных датах (ПР-ФТ-10) — `400 Bad Request`:
```json
{
  "error": "VALIDATION_FAILED",
  "message": "Дата окончания должна быть не раньше даты начала",
  "requestId": "9f8c7b6a-2222-4000-8000-000000000002",
  "fields": [{"field": "endDate", "message": "Дата окончания должна быть не раньше даты начала"}]
}
```

### Перестановка порядка с OCC (`PUT /trips/:id/days/2026-05-16/activities/reorder`)
См. полный контракт в разделе [2.1](#21-полный-контракт-модуля-schedule-блок-4--целевая-фича-дз-7).

---

## 2.1. Полный контракт модуля `schedule` (Блок 4 — целевая фича ДЗ 7)

### Общие правила модуля `schedule`
* **Авторизация (НФТ-10, БП-2, БП-4):** все 5 операций требуют валидной сессии `__Host-tf_sid` (`401 UNAUTHORIZED` при отсутствии/истечении). Для указанного `:id` проверяется существование поездки (`404 NOT_FOUND`, если поездки нет) и членство пользователя в `trip_members` с ролью `owner` или `editor` (`403 FORBIDDEN`, если пользователь не состоит в поездке; детали поездки при `403`/`404` не раскрываются).
* **Защита от CSRF (НФТ-5):** все мутации (`POST`, `PUT`, `PATCH`, `DELETE`) проверяют заголовок `Origin` и совпадение cookie `tf_csrf` с заголовком `X-CSRF-Token` (`403 CSRF_FORBIDDEN`).
* **Параметр `:date`:** строка `YYYY-MM-DD`, существующая календарная дата (например, `2026-02-30` → `400 VALIDATION_FAILED`) в границах поездки `startDate <= date <= endDate` (иначе `400 DATE_OUT_OF_TRIP_RANGE`).
* **Формат элемента `ActivityItem`:**
  ```json
  {
    "id": "a1000000-0000-4000-8000-000000000001",
    "placeId": "p1000000-0000-4000-8000-000000000001",
    "sortOrder": 1,
    "visitTime": "10:00",
    "placeName": "Колизей",
    "origin": "poi",
    "lat": 41.8902,
    "lon": 12.4922,
    "address": "Рим, Piazza del Colosseo, 1",
    "isOutsideCity": false
  }
  ```
* **Формат подписанного `poiToken` (`ФТ-36`):** `<base64url(payloadJson)>.<base64url(hmacSha256(payloadB64, POI_HMAC_SECRET))>`, где `payloadJson` содержит `{ osmId, name, lat, lon, address?, isOutsideCity?, iat }`, `iat` — Unix timestamp в секундах, допустимый TTL — не более `86400` с (24 часа) и `iat <= now + 60`. При неверной подписи, формате или истечении TTL возвращается `400 INVALID_POI_TOKEN`.

### 1) `GET /api/v1/trips/:id/days/:date` (`ФТ-11`, `ФТ-42`, `ФТ-45`, `ФТ-49`)
* **Параметры пути:** `id` (UUID), `date` (`YYYY-MM-DD`).
* **Поведение:** если строка в `trip_day_states` для `(id, date)` ещё не создавалась, возвращается `dayVersion: 0` и `activities: []` (ленивое создание при чтении НЕ выполняется). Активности всегда упорядочены по `sortOrder ASC`, независимо от `visitTime` (`БП-5`, `ФТ-45`). Разные активности с одинаковыми `lat`/`lon` возвращаются отдельными элементами (`ФТ-49`).
* **Ответ `200 OK`** (на эталонных данных `design.md` §2.8, день `2026-05-16`):
  ```json
  {
    "tripId": "b1a2c3d4-1111-4000-8000-000000000001",
    "dayDate": "2026-05-16",
    "dayVersion": 12,
    "activities": [
      {
        "id": "a1000000-0000-4000-8000-000000000001",
        "placeId": "p1000000-0000-4000-8000-000000000001",
        "sortOrder": 1,
        "visitTime": "10:00",
        "placeName": "Колизей",
        "origin": "poi",
        "lat": 41.8902,
        "lon": 12.4922,
        "address": "Рим, Piazza del Colosseo, 1",
        "isOutsideCity": false
      },
      {
        "id": "a1000000-0000-4000-8000-000000000004",
        "placeId": "p1000000-0000-4000-8000-000000000004",
        "sortOrder": 4,
        "visitTime": null,
        "placeName": "Отель Artemis",
        "origin": "custom",
        "lat": 41.9028,
        "lon": 12.4964,
        "address": "Рим, Via Nazionale, 22",
        "isOutsideCity": true
      }
    ]
  }
  ```
* **Ошибки:** `400 VALIDATION_FAILED`, `400 DATE_OUT_OF_TRIP_RANGE`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `404 NOT_FOUND`.

### 2) `POST /api/v1/trips/:id/days/:date/activities` (`ФТ-11`, `ФТ-29`, `ФТ-36`, `ФТ-43`, `ФТ-44`, `ФТ-49`)
* **Заголовки:** `Idempotency-Key` (строка 1–128 непустых символов; обязателен при передаче `poiToken`, опционален при передаче `placeId`).
* **Тело запроса (строгая схема без лишних полей):**
  * либо `{ "placeId": "<uuid>", "visitTime": "10:00" | null (опц.), "expectedDayVersion": <int >= 0> }`;
  * либо `{ "poiToken": "<string>", "visitTime": "10:00" | null (опц.), "expectedDayVersion": <int >= 0> }`.
  * `visitTime`: строка `^([01][0-9]|2[0-3]):[0-5][0-9]$` или `null` (по умолчанию `null`, без конвертации часовых поясов по `ФТ-43` / `БП-10`).
* **Поведение:**
  1. Проверка `placeId` XOR `poiToken` и `Idempotency-Key` (при `poiToken` без `Idempotency-Key` → `400 VALIDATION_FAILED`).
  2. Проверка `poiToken` (вне транзакции БД по НФТ-12).
  3. Внутри транзакции `withTx`: проверка `idempotency_keys` (при совпадении `request_hash` и `expires_at > NOW()` возвращает сохранённый ответ; при другом `request_hash` → `409 IDEMPOTENCY_CONFLICT`).
  4. При `expectedDayVersion === 0` и отсутствии строки `trip_day_states` выполняется ленивое создание `INSERT ... VALUES (..., 0) ON CONFLICT DO NOTHING`; затем `SELECT day_version FROM trip_day_states ... FOR UPDATE` (если строки нет при `expectedDayVersion >= 1` → `409 DAY_VERSION_CONFLICT` с `currentDayVersion: 0`).
  5. При несовпадении `day_version !== expectedDayVersion` → `409 DAY_VERSION_CONFLICT` с `currentDayVersion`.
  6. Проверка количества активностей дня (`COUNT(*) WHERE trip_id = $1 AND day_date = $2` строго по индексу `idx_activities_trip_day_order`, НФТ-16): если `>= 100` → `409 DAY_ACTIVITY_LIMIT_EXCEEDED` (`"Достигнут максимум: 100 активностей в день"`).
  7. Для `poiToken`: поиск или вставка в `places` по уникальному `(trip_id, osm_id) WHERE origin = 'poi'`. Для `placeId`: проверка наличия `places` в этой поездке (`404 PLACE_NOT_FOUND`).
  8. Вставка в `activities` с `sort_order = max + 1` (или `1` для пустого дня), `UPDATE trip_day_states SET day_version = day_version + 1`, сохранение ответа в `idempotency_keys` (если передан заголовок).
* **Ответ `201 Created`:**
  ```json
  {
    "dayVersion": 1,
    "activity": {
      "id": "a1000000-0000-4000-8000-000000000001",
      "placeId": "p1000000-0000-4000-8000-000000000001",
      "sortOrder": 1,
      "visitTime": "10:00",
      "placeName": "Колизей",
      "origin": "poi",
      "lat": 41.8902,
      "lon": 12.4922,
      "address": "Рим, Piazza del Colosseo, 1",
      "isOutsideCity": false
    }
  }
  ```
* **Ошибки:** `400 VALIDATION_FAILED`, `400 DATE_OUT_OF_TRIP_RANGE`, `400 INVALID_POI_TOKEN`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`, `404 PLACE_NOT_FOUND`, `409 DAY_VERSION_CONFLICT`, `409 DAY_ACTIVITY_LIMIT_EXCEEDED`, `409 IDEMPOTENCY_CONFLICT`.

### 3) `PUT /api/v1/trips/:id/days/:date/activities/reorder` (`ФТ-28`, `ФТ-45`, `БП-5`, `БП-7`)
* **Тело запроса (строгая схема):**
  ```json
  {
    "expectedDayVersion": 5,
    "activityIds": [
      "a1000000-0000-4000-8000-000000000002",
      "a1000000-0000-4000-8000-000000000001",
      "a1000000-0000-4000-8000-000000000003"
    ]
  }
  ```
  * `expectedDayVersion`: целое `>= 1`.
  * `activityIds`: непустой массив уникальных UUID; обязан являться точной перестановкой всех текущих активностей дня `(trip_id, day_date)`. Неполный список, дубликаты или ID из другого дня/поездки отклоняются с `400 VALIDATION_FAILED`.
* **Ответ `200 OK`:** `{ "tripId", "dayDate", "dayVersion": 6, "activities": [...] }` (с обновлёнными `sortOrder = 1..N`).
* **Ответ `409 Conflict` (конкурентная правка С-2.5, М-3):**
  ```json
  {
    "error": "DAY_VERSION_CONFLICT",
    "message": "План дня был изменён другим участником. Обновите расписание и повторите действие",
    "currentDayVersion": 6,
    "requestId": "7a6b5c4d-3333-4000-8000-000000000003"
  }
  ```
* **Ошибки:** `400 VALIDATION_FAILED`, `400 DATE_OUT_OF_TRIP_RANGE`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`, `409 DAY_VERSION_CONFLICT`.

### 4) `PATCH /api/v1/trips/:id/days/:date/activities/:activityId` (`ФТ-32`, `ФТ-43`, `БП-5`, `БП-7`, `БП-10`)
* **Тело запроса (строгая схема):**
  ```json
  {
    "expectedDayVersion": 4,
    "visitTime": "15:30"
  }
  ```
  * `expectedDayVersion`: целое `>= 1`; `visitTime`: строка `HH:mm` или `null` (сброс времени).
* **Ответ `200 OK`:** `{ "dayVersion": 5, "activity": { ... } }` (`sortOrder` не меняется).
* **Ошибки:** `400 VALIDATION_FAILED`, `400 DATE_OUT_OF_TRIP_RANGE`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND` (поездка или активность в этом дне не найдена), `409 DAY_VERSION_CONFLICT`.

### 5) `DELETE /api/v1/trips/:id/days/:date/activities/:activityId?expectedDayVersion={n}` (`ФТ-30`, `ФТ-46`, `БП-6`, `БП-7`)
* **Query-параметр:** `expectedDayVersion` — обязательное целое число `>= 1`.
* **Поведение:** удаляет только указанную запись `activities`, смыкает `sort_order` оставшихся активностей дня (`1..N-1`) без разрывов, инкрементирует `day_version`. Запись `places` и активности других дней/времени не изменяются (`БП-6`, `ФТ-46`).
* **Ответ `200 OK`:** `{ "tripId", "dayDate", "dayVersion": 2, "activities": [...] }`.
* **Ошибки:** `400 VALIDATION_FAILED`, `400 DATE_OUT_OF_TRIP_RANGE`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`, `409 DAY_VERSION_CONFLICT`.

---

## 2.2. Полный контракт модуля `trips` (Блок 2 — эпик ДЗ 9)

### Общие правила модуля `trips`
* **Авторизация (НФТ-10, БП-2):** все операции требуют валидной сессии `__Host-tf_sid` (`401 UNAUTHORIZED`). Для операций с `:id` проверяется существование поездки (`404 NOT_FOUND`) и членство пользователя в `trip_members` (`403 FORBIDDEN`). Метаданные (город, даты) задаются только при создании (`БП-1`) и не изменяются.
* **Защита от CSRF (НФТ-5):** мутации (`POST`, `PATCH`, `DELETE`) проверяют заголовок `Origin` и совпадение cookie `tf_csrf` с `X-CSRF-Token` (`403 CSRF_FORBIDDEN`).
* **Формат `TripCard` (карточка поездки):**
  ```json
  {
    "id": "b1a2c3d4-1111-4000-8000-000000000001",
    "title": "Выходные в Риме",
    "cityName": "Rome, Italy",
    "cityLat": 41.8902,
    "cityLon": 12.4922,
    "startDate": "2026-05-15",
    "endDate": "2026-05-18",
    "version": 1,
    "role": "owner",
    "days": ["2026-05-15", "2026-05-16", "2026-05-17", "2026-05-18"]
  }
  ```
  `role` — роль текущего пользователя (`owner` | `editor`); `days` — непрерывный список дат `[startDate, endDate]` (`ФТ-11`).

### 1) `POST /api/v1/trips` (`ФТ-9`, `ФТ-10`, `ФТ-11`)
* **Тело (строгая схема без лишних полей):** `{ "title": 1..100, "cityName": 1..200, "cityLat": -90..90, "cityLon": -180..180, "startDate": "YYYY-MM-DD", "endDate": "YYYY-MM-DD" }`.
* **Валидация (`БП-1`, `ФТ-10`):** `startDate <= endDate`, длительность 1..60 календарных дней (`(endDate - startDate).days <= 59`), корректная календарная дата (`2026-02-30` → `400 VALIDATION_FAILED`).
* **Поведение:** в единой транзакции проверка лимита `SELECT COUNT(*) FROM trips WHERE owner_id = $1` (`>= 50` → `409 TRIP_LIMIT_EXCEEDED`), `INSERT INTO trips` (`version = 1`) и `INSERT INTO trip_members (role = 'owner')`.
* **Ответ `201 Created`:** объект `TripCard` (`role = "owner"`, `days` — сгенерированный массив).
* **Ошибки:** `400 VALIDATION_FAILED`, `401 UNAUTHORIZED`, `403 CSRF_FORBIDDEN`, `409 TRIP_LIMIT_EXCEEDED`.

### 2) `GET /api/v1/trips?page={n}&q={query}` (`ФТ-12`, `Л11-ФТ-1..Л11-ФТ-5`)
* **Query:** `page` — целое `>= 1` (по умолчанию `1`); размер страницы — ровно 20 записей. `q` — необязательный поисковый запрос: после удаления крайних пробелов длина 1..100 символов; отсутствие `q` и пробельный `q` отключают фильтрацию.
* **Поведение:** поездки, где пользователь является владельцем или принятым участником (`JOIN trip_members`), сортировка строго `start_date DESC, id ASC`. Приглашения `pending` в список не попадают. При непустом `q` в элементы страницы и подсчёт `total` включаются только доступные пользователю поездки, названия которых содержат запрос как подстроку без учёта регистра. Пользовательский ввод передаётся в SQL только параметром `psycopg`.
* **Ответ `200 OK`:** `{ "items": [ { "id", "title", "cityName", "startDate", "endDate", "version", "role" } ], "page": 1, "total": 25 }`. При отсутствии совпадений — `{ "items": [], "page": 1, "total": 0 }`.
* **Ошибки:** `400 VALIDATION_FAILED` (в том числе `q` длиннее 100 символов с сообщением «Запрос поиска должен содержать не более 100 символов» и `fields: [{"field": "q", "message": "Запрос поиска должен содержать не более 100 символов"}]`), `401 UNAUTHORIZED`.

### 3) `GET /api/v1/trips/:id` (`ФТ-11`, `ФТ-13`)
* **Ответ `200 OK`:** объект `TripCard` с ролью текущего пользователя и массивом `days`.
* **Ошибки:** `401 UNAUTHORIZED`, `403 FORBIDDEN` (посторонний, IDOR), `404 NOT_FOUND`.

### 4) `PATCH /api/v1/trips/:id` (`ФТ-14`, `ФТ-27`)
* **Доступ:** только владелец (`Р-3`); редактор → `403 FORBIDDEN`.
* **Тело (строгая схема):** `{ "title": 1..100, "expectedVersion": <int >= 1> }`.
* **Поведение:** `UPDATE trips SET title = $2, version = version + 1 WHERE id = $1 AND version = $3 RETURNING version`; при отсутствии обновлённой строки → `409 TRIP_VERSION_CONFLICT`.
* **Ответ `200 OK`:** обновлённый объект `TripCard` (`version` инкрементирован).
* **Ошибки:** `400 VALIDATION_FAILED`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`, `409 TRIP_VERSION_CONFLICT`.

### 5) `DELETE /api/v1/trips/:id` (`ФТ-17`, `ФТ-27`, `БП-9`)
* **Доступ:** только владелец (`Р-3`); редактор → `403 FORBIDDEN`.
* **Поведение:** в единой транзакции удаление в порядке `activities → trip_day_states → places → idempotency_keys → trip_invites → trip_members → trips` (по [data-model.md](data-model.md) §2 примечание 1). Необратимо.
* **Ответ `204 No Content`.**
* **Ошибки:** `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`.

### 6) `GET /api/v1/geo/cities?q={query}` (`ФТ-9`, `НФТ-3`, `НФТ-12`, `НФТ-25`)
* **Доступ:** `Р-2..Р-4` (валидная сессия).
* **Поведение:** прокси-запрос к Nominatim API выполняется **вне транзакции БД** (`НФТ-12`) с таймаутом 2 с; rate limit 10 запросов/мин на IP (`НФТ-3`). При сбое внешнего сервиса — `502 GEO_UNAVAILABLE` (`НФТ-25`).
* **Ответ `200 OK`:** `{ "items": [ { "name": "Rome, Italy", "lat": 41.8902, "lon": 12.4922 } ] }`.
* **Ошибки:** `400 VALIDATION_FAILED`, `401 UNAUTHORIZED`, `429 RATE_LIMITED` (заголовок `Retry-After`), `502 GEO_UNAVAILABLE`.

---

## 2.3. Полный контракт модуля `collaboration` (Блок 3 — срез T-004)

### Общие правила модуля `collaboration`
* **Авторизация (НФТ-10, БП-2, БП-4):** все операции требуют валидной сессии `__Host-tf_sid` (`401 UNAUTHORIZED`). Для операций с `:id` проверяется существование поездки (`404 NOT_FOUND`) и членство пользователя в `trip_members` (`403 FORBIDDEN`); приглашать, исключать участников и отзывать приглашения может только владелец (`owner`).
* **Защита от CSRF (НФТ-5):** все мутации (`POST`, `DELETE`) проверяют заголовок `Origin` и совпадение cookie `tf_csrf` с `X-CSRF-Token` (`403 CSRF_FORBIDDEN`).
* **FSM приглашения (`ФТ-19`, `БП-3`):** статусы `pending → accepted | rejected | revoked | expired`. Переход из финального статуса отклоняется с `409 INVITE_NOT_PENDING`. Просроченные приглашения (`expires_at <= NOW()`) переводятся в `expired` при чтении; TTL — 30 суток.
* **Вместимость (`ФТ-18`, `БП-3`):** `member_count + pending_count <= 20`; при превышении — `409 MEMBER_LIMIT_EXCEEDED`.
* **Формат `InviteResponse` (создание приглашения):**
  ```json
  { "id": "c1000000-0000-4000-8000-000000000001", "tripId": "b1a2c3d4-1111-4000-8000-000000000001", "inviteeLogin": "petya", "status": "pending" }
  ```
* **Формат `MembersResponse` (состав поездки):** `invites` заполняется только для владельца; для редактора — `null`:
  ```json
  {
    "members": [
      { "userId": "u1000000-0000-4000-8000-000000000001", "login": "vovchekkk", "role": "owner" },
      { "userId": "u1000000-0000-4000-8000-000000000002", "login": "masha", "role": "editor" }
    ],
    "invites": [ { "id": "c1000000-0000-4000-8000-000000000001", "inviteeLogin": "petya", "status": "pending" } ]
  }
  ```
* **Формат `IncomingInvitesResponse` (входящие приглашения):** `{ "items": [ { "inviteId", "tripId", "tripTitle", "city", "startDate", "endDate", "ownerLogin" } ] }`.
* **Формат `InviteStatusResponse` (accept/reject/revoke):** `{ "id": "<uuid>", "status": "accepted" | "rejected" | "revoked" }`.

### 1) `POST /api/v1/trips/:id/invites` (`ФТ-18`, `ФТ-20`, `НФТ-3`)
* **Доступ:** только владелец (`Р-3`); редактор/посторонний → `403 FORBIDDEN`.
* **Тело (строгая схема):** `{ "login": "<строка 1..30 символов после strip>" }`.
* **Поведение:** поиск пользователя по логину (без учёта регистра, `find_user_by_login`); запрет пригласить себя (`400 VALIDATION_FAILED`); если пользователь уже `member` или имеет `pending`-приглашение → `409 ALREADY_MEMBER_OR_PENDING`; проверка вместимости `member_count + pending_count + 1 > 20` → `409 MEMBER_LIMIT_EXCEEDED`; вставка `trip_invites` (`status = 'pending'`, `expires_at = NOW() + 30 суток`). Лимит `invites_owner` — 20 приглашений/сутки на владельца (`429 RATE_LIMITED`).
* **Ответ `201 Created`:** объект `InviteResponse` (`status = "pending"`).
* **Ошибки:** `400 VALIDATION_FAILED` (некорректный/пустой логин, приглашение себя), `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`, `404 USER_NOT_FOUND`, `409 ALREADY_MEMBER_OR_PENDING`, `409 MEMBER_LIMIT_EXCEEDED`, `429 RATE_LIMITED`.

### 2) `GET /api/v1/trips/:id/members` (`ФТ-24`)
* **Доступ:** владелец или редактор (`Р-3`, `Р-4`).
* **Поведение:** список участников `trip_members` (логин, роль); активные `pending`-приглашения включаются в `invites` **только для владельца** (для редактора — `null`). Перед чтением просроченные приглашения помечаются `expired`.
* **Ответ `200 OK`:** объект `MembersResponse`.
* **Ошибки:** `401 UNAUTHORIZED`, `403 FORBIDDEN`, `404 NOT_FOUND`.

### 3) `DELETE /api/v1/trips/:id/members/me` (`ФТ-26`)
* **Доступ:** только редактор (`Р-4`); владельцу запрещено (`400 OWNER_CANNOT_LEAVE`).
* **Поведение:** удаление строки участника текущего пользователя из `trip_members`; связанное завершённое приглашение переводится в `revoked` (для аудита). После выхода доступ к поездке мгновенно теряется.
* **Ответ `204 No Content`.**
* **Ошибки:** `400 OWNER_CANNOT_LEAVE`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`.

### 4) `DELETE /api/v1/trips/:id/members/:userId` (`ФТ-25`)
* **Доступ:** только владелец (`Р-3`).
* **Поведение:** исключение участника из `trip_members`; связанное завершённое приглашение переводится в `revoked`. Исключить владельца (себя) запрещено — `400 VALIDATION_FAILED`; несуществующий участник → `404 NOT_FOUND`.
* **Ответ `204 No Content`.**
* **Ошибки:** `400 VALIDATION_FAILED` (исключение владельца), `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`.

### 5) `GET /api/v1/invites` (`ФТ-24a`, `ФТ-19`)
* **Доступ:** любой авторизованный пользователь (`Р-2..Р-4`).
* **Поведение:** список входящих `pending`-приглашений текущего пользователя с данными поездки (название, город, даты, логин владельца); просроченные помечаются `expired` и не выдаются.
* **Ответ `200 OK`:** объект `IncomingInvitesResponse`.
* **Ошибки:** `401 UNAUTHORIZED`.

### 6) `POST /api/v1/invites/:inviteId/accept` (`ФТ-21`, `ФТ-19`)
* **Доступ:** приглашённый пользователь (`invitee`); чужой → `403 FORBIDDEN`.
* **Поведение:** при `pending` и истёкшем `expires_at` приглашение переводится в `expired` → `409 INVITE_NOT_PENDING`; иначе проверка статуса `pending` (`ensure_pending`), проверка лимита 20 участников (`409 MEMBER_LIMIT_EXCEEDED`), вставка участника с ролью `editor`, перевод приглашения в `accepted`.
* **Ответ `200 OK`:** `InviteStatusResponse` (`status = "accepted"`).
* **Ошибки:** `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`, `409 INVITE_NOT_PENDING`, `409 MEMBER_LIMIT_EXCEEDED`.

### 7) `POST /api/v1/invites/:inviteId/reject` (`ФТ-22`, `ФТ-19`)
* **Доступ:** приглашённый пользователь (`invitee`).
* **Поведение:** проверка статуса `pending`, перевод приглашения в `rejected`; истёкшее → `expired` + `409 INVITE_NOT_PENDING`.
* **Ответ `200 OK`:** `InviteStatusResponse` (`status = "rejected"`).
* **Ошибки:** `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`, `409 INVITE_NOT_PENDING`.

### 8) `POST /api/v1/invites/:inviteId/revoke` (`ФТ-23`, `ФТ-19`)
* **Доступ:** владелец поездки, к которой относится приглашение.
* **Поведение:** проверка статуса `pending`, перевод приглашения в `revoked`; истёкшее → `expired` + `409 INVITE_NOT_PENDING`. После отзыва пользователь может быть приглашён заново (создаётся новая запись).
* **Ответ `200 OK`:** `InviteStatusResponse` (`status = "revoked"`).
* **Ошибки:** `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`, `409 INVITE_NOT_PENDING`.

---

## 2.4. Полный контракт модуля `map-places` (Блок 5 — срез T-005)

### Общие правила модуля `map-places`
* **Авторизация (НФТ-10, БП-2):** все операции требуют валидной сессии `__Host-tf_sid` (`401 UNAUTHORIZED`); доступ к поездке проверяется через `require_trip_member` (`403 FORBIDDEN` для постороннего).
* **Защита от CSRF (НФТ-5):** мутации (`POST`, `DELETE`) требуют `Origin` и совпадения cookie `tf_csrf` с `X-CSRF-Token` (`403 CSRF_FORBIDDEN`).
* **Изоляция внешнего сервиса (НФТ-12, НФТ-25):** запрос к Overpass API выполняется строго вне транзакции БД; при сбое/таймауте — `502 OVERPASS_UNAVAILABLE`.
* **Формат `PoiItem` (элемент каталога POI):**
  ```json
  { "osmId": "node/1001", "name": "Колизей", "lat": 41.8902, "lon": 12.4922, "address": "Рим, Piazza del Colosseo, 1", "isOutsideCity": false, "poiToken": "<base64url>.<base64url>" }
  ```
* **Формат `PlaceItem` (место поездки):** `{ "id", "origin": "poi" | "custom", "name", "lat", "lon", "address": "..." | null, "isOutsideCity": <bool>, "isUsed": <bool> }`.
* **Формат подписанного `poiToken` (`ФТ-36`):** `<base64url(payloadJson)>.<base64url(hmacSha256(payloadB64, POI_HMAC_SECRET))>`, `payloadJson` = `{ osmId, name, lat, lon, address?, isOutsideCity?, iat }`, TTL ≤ `86400` с. Неверная подпись/формат/TTL → `400 INVALID_POI_TOKEN` (при добавлении в расписание).

### 1) `GET /api/v1/trips/:id/pois?bbox={minLon,minLat,maxLon,maxLat}` (`ФТ-35`, `НФТ-3`, `НФТ-12`)
* **Доступ:** владелец или редактор (`Р-3`, `Р-4`).
* **Query:** `bbox` — 4 числа через запятую (`minLon,minLat,maxLon,maxLat`); координаты в диапазонах (`lon ∈ [-180,180]`, `lat ∈ [-90,90]`), `minLon < maxLon`, `minLat < maxLat`, иначе `400 VALIDATION_FAILED`.
* **Поведение:** в короткой транзакции читается центр города поездки; запрос к Overpass выполняется **вне транзакции** (`НФТ-12`); для каждого POI вычисляется `isOutsideCity` (расстояние хаверсина от центра > 25 км) и выпускается подписанный `poiToken` (TTL 24 ч). Лимит `poi_search_ip` — 2 запроса/мин на IP (`429 RATE_LIMITED`).
* **Ответ `200 OK`:** `{ "items": [ PoiItem, ... ] }`.
* **Ошибки:** `400 VALIDATION_FAILED`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `404 NOT_FOUND`, `429 RATE_LIMITED`, `502 OVERPASS_UNAVAILABLE`.

### 2) `GET /api/v1/trips/:id/places?q={query}` (`ФТ-38`, `Л12-ФТ-1..Л12-ФТ-4`)
* **Доступ:** владелец или редактор.
* **Query:** `q` — необязательный поисковый запрос по названию места (`places.name`): после удаления крайних пробелов длина 1..100 символов; отсутствие `q` и пробельный `q` возвращают полный каталог мест поездки без фильтрации.
* **Поведение:** каталог мест поездки (`places`, `origin = 'poi' | 'custom'`, порядок `created_at ASC`) с признаком использования `isUsed` (есть ли ссылающаяся активность). При непустом `q` выбираются только места текущей поездки, название которых содержит подстроку `q` без учёта регистра; пользовательский ввод передаётся в SQL только параметром `psycopg` (`%s`) с экранированием метасимволов `LIKE`.
* **Ответ `200 OK`:** `{ "items": [ PlaceItem, ... ] }`. При отсутствии совпадений — `{ "items": [] }`.
* **Ошибки:** `400 VALIDATION_FAILED` (если нормализованный `q` длиннее 100 символов — сообщение «Запрос поиска должен содержать не более 100 символов» и `fields: [{"field": "q", "message": "Запрос поиска должен содержать не более 100 символов"}]`), `401 UNAUTHORIZED`, `403 FORBIDDEN`, `404 NOT_FOUND`.

### 3) `POST /api/v1/trips/:id/places` (`ФТ-37`, `БП-8`)
* **Доступ:** владелец или редактор.
* **Тело (строгая схема):** `{ "name": "<1..150 символов после strip>", "lat": -90..90, "lon": -180..180 }`.
* **Поведение:** проверка лимита 300 пользовательских мест на поездку (`409 CUSTOM_PLACE_LIMIT_EXCEEDED`); вычисление `isOutsideCity` от центра города; вставка `places` (`origin = 'custom'`).
* **Ответ `201 Created`:** объект `PlaceItem` (`origin = "custom"`, `isUsed = false`).
* **Ошибки:** `400 VALIDATION_FAILED`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`, `409 CUSTOM_PLACE_LIMIT_EXCEEDED`.

### 4) `DELETE /api/v1/trips/:id/places/:placeId` (`ФТ-40`, `БП-6`)
* **Доступ:** владелец или редактор.
* **Поведение:** удаление места разрешено, только если на него не ссылается ни одна активность (`activities.place_id`); иначе `409 PLACE_IN_USE` (`"Место используется в расписании. Сначала удалите связанные активности"`). Несуществующее место → `404 NOT_FOUND`.
* **Ответ `204 No Content`.**
* **Ошибки:** `401 UNAUTHORIZED`, `403 FORBIDDEN`, `403 CSRF_FORBIDDEN`, `404 NOT_FOUND`, `409 PLACE_IN_USE`.

---

## 3. Проверка покрытия ФТ операциями API

* **Все бэкенд-требования MVP закрыты** 27 прикладными операциями + 2 системными пробами (итого 29 операций).
* **Операций без ФТ нет:** каждая операция привязана минимум к одному подтверждённому ФТ или НФТ-24.
* **ФТ, не требующие отдельных новых эндпоинтов API (работают на уровне клиентского UI и/или БД/проверок в существующих операциях):**
  * `ФТ-2`, `ФТ-3`, `ФТ-4` — правила валидации полей внутри `POST /auth/register`.
  * `ФТ-6`, `ФТ-10`, `ФТ-11`, `ФТ-19`, `ФТ-20`, `ФТ-27`, `ФТ-44`, `ФТ-46` — инварианты, авторизация и правила состояния внутри соответствующих операций и транзакций БД.
  * `ФТ-33`, `ФТ-34`, `ФТ-43`, `ФТ-45`, `ФТ-47`, `ФТ-48`, `ФТ-49` — клиентская логика рендеринга карты MapLibre GL, деградации WebGL, локального отображения `HH:mm`, сортировки и отрисовки полилинии маршрута дня.
