# Контракт API: TripFlow

Единый договор между фронтендом (SPA) и бэкендом (Node.js) по требованиям [spec.md](spec.md#312-программные-интерфейсы-software-interfaces). Разработчики блоков фронтенда и бэкенда реализуют взаимодействие строго по этому файлу. Самостоятельно менять контракт запрещено (см. [architecture.md](architecture.md#8-правила-команды-разработки)).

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
| `GET /trips?page={n}` | ФТ-12 | Р-2..Р-4 | Список поездок пользователя (`startDate DESC`, по 20 на страницу) → `200 OK` (`{items, page, total}`) | `401`, `400` |
| `POST /trips` | ФТ-9, ФТ-10 | Р-2..Р-4 | Создаёт поездку и участника `owner` (1..60 дней, лимит 50) → `201 Created` | `400` (даты/название), `401`, `409 TRIP_LIMIT_EXCEEDED` |
| `GET /trips/:id` | ФТ-11, ФТ-13 | Р-3, Р-4 | Карточка поездки (город, даты, версия, роль, массив дат) → `200 OK` | `401`, `403 FORBIDDEN`, `404 NOT_FOUND` |
| `PATCH /trips/:id` | ФТ-14, ФТ-27 | Р-3 Владелец | Переименование поездки с `expectedVersion` (инкремент `version`) → `200 OK` | `400`, `403 FORBIDDEN` (для редактора), `409 VERSION_CONFLICT` |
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

### Модуль `schedule` (Блок 4)
| Операция | Закрывает | Доступ | Назначение и ответ | Основные ошибки |
|---|---|---|---|---|
| `GET /trips/:id/days/:date` | ФТ-11, ФТ-42, ФТ-45 | Р-3, Р-4 | Состояние дня (`dayVersion`, активности по `sortOrder` с `isOutsideCity`) → `200 OK` | `400` (дата вне поездки), `403`, `404` |
| `POST /trips/:id/days/:date/activities` | ФТ-29, ФТ-36, ФТ-44 | Р-3, Р-4 | Добавляет активность (`placeId` или `{poiToken}` + `Idempotency-Key`, ленивый `TripDayState`, лимит 100) → `201 Created` | `400 INVALID_POI_TOKEN`, `403`, `409 DAY_ACTIVITY_LIMIT_EXCEEDED` / `DAY_VERSION_CONFLICT` |
| `PUT /trips/:id/days/:date/activities/reorder` | ФТ-28, БП-5, БП-7 | Р-3, Р-4 | Перестановка `[activityIds]` с `expectedDayVersion` (`SELECT FOR UPDATE`) → `200 OK` (`{dayVersion, activities}`) | `400`, `403`, `409 DAY_VERSION_CONFLICT` |
| `PATCH /trips/:id/days/:date/activities/:activityId` | ФТ-32, ФТ-43 | Р-3, Р-4 | Обновляет `visitTime` (`"HH:mm"` или `null`) с `expectedDayVersion` без смены `sortOrder` → `200 OK` | `400`, `403`, `404`, `409 DAY_VERSION_CONFLICT` |
| `DELETE /trips/:id/days/:date/activities/:activityId` | ФТ-30, ФТ-46 | Р-3, Р-4 | Удаляет активность, смыкает `sortOrder`, поднимает `dayVersion` → `200 OK` (`{dayVersion, activities}`) | `403`, `404`, `409 DAY_VERSION_CONFLICT` |

### Модуль `map-places` (Блок 5)
| Операция | Закрывает | Доступ | Назначение и ответ | Основные ошибки |
|---|---|---|---|---|
| `GET /trips/:id/pois?bbox=...` | ФТ-35, НФТ-3 | Р-3, Р-4 | Запрос мест из каталога в видимой области через Overpass API, выдача подписанных `poiToken` (TTL 24 ч) → `200 OK` | `400` (неверный bbox), `403`, `429` (2/мин), `502 OVERPASS_UNAVAILABLE` |
| `GET /trips/:id/places` | ФТ-38 | Р-3, Р-4 | Каталог мест поездки (`origin`, координаты, `isUsed`, `isOutsideCity`) → `200 OK` | `401`, `403` |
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
Запрос:
```json
{
  "expectedDayVersion": 5,
  "activityIds": [
    "act-0002-rome-forum",
    "act-0001-colosseum",
    "act-0003-pantheon"
  ]
}
```
Ответ при успехе `200 OK`: возвращает обновлённый `dayVersion: 6` и массив `activities` с `sortOrder: 1, 2, 3`.
Ответ при конкурентной правке (М-3, С-2.5) — `409 Conflict`:
```json
{
  "error": "DAY_VERSION_CONFLICT",
  "message": "План дня был изменён другим участником. Обновите расписание и повторите действие",
  "currentDayVersion": 6,
  "requestId": "7a6b5c4d-3333-4000-8000-000000000003"
}
```

### Добавление места из каталога (`POST /trips/:id/days/2026-05-16/activities`)
Заголовок: `Idempotency-Key: c9d8e7f6-4444-4000-8000-000000000004`
Тело (передаётся `poiToken`, полученный из `GET /trips/:id/pois`):
```json
{
  "poiToken": "eyJvc21JZCI6Im5vZGUvMTIzNDUiLC...",
  "visitTime": "10:00",
  "expectedDayVersion": 1
}
```

---

## 3. Проверка покрытия ФТ операциями API

* **Все бэкенд-требования MVP закрыты** 27 прикладными операциями + 2 системными пробами (итого 29 операций).
* **Операций без ФТ нет:** каждая операция привязана минимум к одному подтверждённому ФТ или НФТ-24.
* **ФТ, не требующие отдельных новых эндпоинтов API (работают на уровне клиентского UI и/или БД/проверок в существующих операциях):**
  * `ФТ-2`, `ФТ-3`, `ФТ-4` — правила валидации полей внутри `POST /auth/register`.
  * `ФТ-6`, `ФТ-10`, `ФТ-11`, `ФТ-19`, `ФТ-20`, `ФТ-27`, `ФТ-44`, `ФТ-46` — инварианты, авторизация и правила состояния внутри соответствующих операций и транзакций БД.
  * `ФТ-33`, `ФТ-34`, `ФТ-43`, `ФТ-45`, `ФТ-47`, `ФТ-48`, `ФТ-49` — клиентская логика рендеринга карты MapLibre GL, деградации WebGL, локального отображения `HH:mm`, сортировки и отрисовки полилинии маршрута дня.
