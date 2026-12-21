# Модель данных: TripFlow

Построена по словарю предметной области [vision.md](vision.md#6-словарь) и функциональным требованиям [spec.md](spec.md). Выбор СУБД PostgreSQL (Neon) обоснован в [ADR-002](adr/002-hranenie-dannyh.md).

---

## 1. Логическая модель

```mermaid
erDiagram
  USER ||--o{ SESSION : "открывает"
  USER ||--o{ TRIP : "владеет (до 50)"
  USER ||--o{ TRIP_MEMBER : "участвует"
  TRIP ||--o{ TRIP_MEMBER : "содержит (1..20)"
  TRIP ||--o{ TRIP_INVITE : "имеет приглашения"
  USER ||--o{ TRIP_INVITE : "приглашает / получает"
  TRIP ||--o{ PLACE : "сохраняет места"
  TRIP ||--o{ TRIP_DAY_STATE : "фиксирует версию дня"
  TRIP ||--o{ ACTIVITY : "содержит расписание"
  PLACE ||--o{ ACTIVITY : "планируется в"
  TRIP ||--o{ IDEMPOTENCY_KEY : "идемпотентность"
  USER ||--o{ IDEMPOTENCY_KEY : "отправляет запрос"

  USER {
    uuid id PK "ФТ-1"
    string login UK "3..30 симв., case-insensitive, ФТ-3"
    string email UK "нормализованный, <=254 байт, ФТ-2"
    string password_hash "Argon2id, ФТ-1, НФТ-1"
    timestamptz created_at "ФТ-1"
  }

  SESSION {
    uuid id PK "ФТ-5"
    uuid user_id FK "ФТ-6"
    string token_hash UK "SHA-256 cookie __Host-tf_sid, ФТ-6"
    timestamptz last_activity_at "таймаут 12 ч, ФТ-6"
    timestamptz expires_at "абс. срок 7 сут, ФТ-6, НФТ-10a"
    timestamptz created_at "ФТ-5"
  }

  TRIP {
    uuid id PK "ФТ-9"
    uuid owner_id FK "ровно один владелец, ФТ-9, БП-3"
    string title "1..100 симв., ФТ-9, ФТ-14"
    string city_name "город назначения, ФТ-9, БП-1"
    float city_lat "центр города WGS 84, ФТ-9, ФТ-33"
    float city_lon "центр города WGS 84, ФТ-9, ФТ-33"
    date start_date "YYYY-MM-DD, ФТ-10, БП-1"
    date end_date "1..60 дней, ФТ-10, БП-1"
    int version "OCC для названия поездки, ФТ-14"
    timestamptz created_at "ФТ-9"
  }

  TRIP_MEMBER {
    uuid trip_id PK "FK -> TRIP, ФТ-13, ФТ-17"
    uuid user_id PK "FK -> USER, ФТ-21, ФТ-25"
    string role "owner | editor, БП-4, ФТ-27"
    timestamptz joined_at "ФТ-21"
  }

  TRIP_INVITE {
    uuid id PK "ФТ-18"
    uuid trip_id FK "ФТ-18"
    uuid inviter_id FK "владелец поездки, ФТ-18"
    uuid invitee_id FK "приглашаемый пользователь, ФТ-18"
    string status "pending | accepted | rejected | revoked | expired, ФТ-19"
    timestamptz expires_at "30 суток, БП-3, ФТ-19"
    timestamptz created_at "ФТ-18"
    timestamptz updated_at "ФТ-19"
  }

  PLACE {
    uuid id PK "ФТ-36, ФТ-37"
    uuid trip_id FK "ФТ-38, БП-6"
    string origin "poi | custom, ФТ-36, ФТ-37"
    string osm_id "уникален с trip_id для origin=poi, ФТ-36"
    string name "1..150 симв., ФТ-37"
    float lat "WGS 84, ФТ-36, ФТ-37"
    float lon "WGS 84, ФТ-36, ФТ-37"
    string address "опциональный адрес из каталога, ФТ-38"
    bool is_outside_city "пометка вне границ города, ФТ-42"
    timestamptz created_at "ФТ-37"
  }

  TRIP_DAY_STATE {
    uuid trip_id PK "FK -> TRIP, ФТ-11, ФТ-28"
    date day_date PK "YYYY-MM-DD, ФТ-11"
    int day_version "версия дня OCC (>=0, после мутации >=1), БП-7, ФТ-28"
  }

  ACTIVITY {
    uuid id PK "ФТ-29"
    uuid trip_id FK "ФТ-28, ФТ-42"
    date day_date "YYYY-MM-DD, ФТ-42"
    uuid place_id FK "FK -> PLACE, ФТ-44"
    int sort_order "1..100 непрерывно в дне, БП-5, ФТ-28"
    string visit_time "HH:mm или NULL, БП-10, ФТ-32, ФТ-43"
    timestamptz created_at "ФТ-29"
  }

  IDEMPOTENCY_KEY {
    uuid trip_id PK "FK -> TRIP, ФТ-36"
    uuid user_id PK "FK -> USER, ФТ-36"
    string idempotency_key PK "заголовок Idempotency-Key (1..128), ФТ-36"
    string request_hash "SHA-256 канонического тела запроса, ФТ-36"
    int status_code "HTTP-код сохранённого ответа, ФТ-36"
    jsonb response_body "тело сохранённого ответа, ФТ-36"
    timestamptz expires_at "TTL 24 ч, ФТ-36"
    timestamptz created_at "ФТ-36"
  }
```

### Трассировка словаря `vision.md`

| Сущность / термин словаря | Хранится в БД? | Откуда поля (ФТ / БП) | Где используется |
|---|---|---|---|
| **Пользователь / Учётная запись / Профиль** | да (`users`) | ФТ-1…ФТ-4, ФТ-8 | регистрация, вход, профиль, приглашения |
| **Сессия** | да (`sessions`) | ФТ-5…ФТ-7, НФТ-10a | проверка доступа, выход из системы |
| **Поездка / Название / Версия / Город назначения / Даты** | да (`trips`) | ФТ-9…ФТ-14, ФТ-17, БП-1 | список поездок, карточка, права, карта |
| **Участник / Роль / Владелец / Редактор** | да (`trip_members`) | ФТ-13, ФТ-21, ФТ-24…ФТ-27, БП-2…БП-4 | разграничение прав, состав группы |
| **Приглашение / Входящие приглашения** | да (`trip_invites`) | ФТ-18…ФТ-24a, БП-3 | приглашения по логину, FSM статусов, лимит 20 |
| **Место (из каталога и пользовательское)** | да (`places`) | ФТ-35…ФТ-38, ФТ-40, БП-6, БП-8 | каталог мест поездки, добавление в дни, маркеры |
| **Версия дня** | да (`trip_day_states`) | ФТ-11, ФТ-28…ФТ-32, ФТ-42, БП-7 | ленивое создание состояния дня, блокировка OCC |
| **Активность / Порядковый номер / Время посещения** | да (`activities`) | ФТ-28…ФТ-32, ФТ-42…ФТ-46, БП-5, БП-10 | расписание дня, сортировка, маршрут |
| **День** | **нет** — вычисляется из `start_date..end_date` | ФТ-11, БП-1 | генерация списка дней поездки и проверка границ дат |
| **Расписание** | **нет** — выборка `activities` по `trip_id` и дате | ФТ-42, ФТ-45 | экран расписания дня |
| **Список поездок** | **нет** — выборка `trips` по `trip_members` | ФТ-12 | дашборд поездок (`start_date DESC`, по 20 на странице) |
| **Каталог мест поездки** | **нет** — выборка `places` с флагом наличия в `activities` | ФТ-38, ФТ-40, БП-6 | шторка каталога мест, защита удаления `PLACE_IN_USE` |
| **Маршрут дня** | **нет** — линия координат активностей дня по `sort_order` | ФТ-47, БП-5 | полилиния на карте MapLibre GL |
| **Город из геопоиска** | **нет** — внешний запрос Nominatim, сохраняются поля в `trips` | ФТ-9 | мастер создания поездки |
| *(Служебная таблица)* `idempotency_keys` | да (`idempotency_keys`) | ФТ-36 | хранение ответа `POST .../activities` по `Idempotency-Key` на 24 ч |

---

## 2. Физическая модель (PostgreSQL, Neon)

```sql
CREATE TABLE users (
  id UUID PRIMARY KEY,
  login VARCHAR(30) NOT NULL CHECK (login ~ '^[A-Za-z0-9_]{3,30}$'),
  email VARCHAR(254) NOT NULL,
  password_hash TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX uq_users_login_lower ON users (LOWER(login));
CREATE UNIQUE INDEX uq_users_email_lower ON users (LOWER(email));

CREATE TABLE sessions (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash CHAR(64) NOT NULL UNIQUE,
  last_activity_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  expires_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_sessions_expires_at ON sessions (expires_at);

CREATE TABLE trips (
  id UUID PRIMARY KEY,
  owner_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title VARCHAR(100) NOT NULL CHECK (LENGTH(BTRIM(title)) BETWEEN 1 AND 100),
  city_name VARCHAR(200) NOT NULL,
  city_lat DOUBLE PRECISION NOT NULL CHECK (city_lat BETWEEN -90 AND 90),
  city_lon DOUBLE PRECISION NOT NULL CHECK (city_lon BETWEEN -180 AND 180),
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT chk_trips_dates CHECK (
    start_date <= end_date AND (end_date - start_date) <= 59
  )
);

CREATE INDEX idx_trips_owner_id ON trips (owner_id);

CREATE TABLE trip_members (
  trip_id UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role VARCHAR(10) NOT NULL CHECK (role IN ('owner', 'editor')),
  joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (trip_id, user_id)
);

CREATE INDEX idx_trip_members_user_id ON trip_members (user_id);

CREATE TABLE trip_invites (
  id UUID PRIMARY KEY,
  trip_id UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  inviter_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  invitee_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  status VARCHAR(16) NOT NULL CHECK (status IN ('pending', 'accepted', 'rejected', 'revoked', 'expired')),
  expires_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_trip_invites_trip_status ON trip_invites (trip_id, status);
CREATE INDEX idx_trip_invites_invitee_pending ON trip_invites (invitee_id) WHERE status = 'pending';

CREATE TABLE places (
  id UUID PRIMARY KEY,
  trip_id UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  origin VARCHAR(10) NOT NULL CHECK (origin IN ('poi', 'custom')),
  osm_id VARCHAR(64),
  name VARCHAR(150) NOT NULL CHECK (LENGTH(BTRIM(name)) BETWEEN 1 AND 150),
  lat DOUBLE PRECISION NOT NULL CHECK (lat BETWEEN -90 AND 90),
  lon DOUBLE PRECISION NOT NULL CHECK (lon BETWEEN -180 AND 180),
  address VARCHAR(255),
  is_outside_city BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT chk_places_poi_osm CHECK (
    (origin = 'poi' AND osm_id IS NOT NULL) OR (origin = 'custom' AND osm_id IS NULL)
  )
);

CREATE UNIQUE INDEX uq_places_trip_osm ON places (trip_id, osm_id) WHERE origin = 'poi';
CREATE INDEX idx_places_trip_origin ON places (trip_id, origin);

CREATE TABLE trip_day_states (
  trip_id UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  day_date DATE NOT NULL,
  day_version INTEGER NOT NULL DEFAULT 0 CHECK (day_version >= 0),
  PRIMARY KEY (trip_id, day_date)
);

CREATE TABLE activities (
  id UUID PRIMARY KEY,
  trip_id UUID NOT NULL,
  day_date DATE NOT NULL,
  place_id UUID NOT NULL REFERENCES places(id) ON DELETE RESTRICT,
  sort_order INTEGER NOT NULL CHECK (sort_order BETWEEN 1 AND 100),
  visit_time CHAR(5) CHECK (visit_time IS NULL OR visit_time ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$'),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT fk_activities_day_state
    FOREIGN KEY (trip_id, day_date) REFERENCES trip_day_states(trip_id, day_date) ON DELETE CASCADE,
  CONSTRAINT uq_activities_day_order
    UNIQUE (trip_id, day_date, sort_order) DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX idx_activities_place_id ON activities (place_id);
CREATE INDEX idx_activities_trip_day_order ON activities (trip_id, day_date, sort_order);

CREATE TABLE idempotency_keys (
  trip_id UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  idempotency_key VARCHAR(128) NOT NULL CHECK (LENGTH(BTRIM(idempotency_key)) BETWEEN 1 AND 128),
  request_hash CHAR(64) NOT NULL,
  status_code INTEGER NOT NULL,
  response_body JSONB NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (trip_id, user_id, idempotency_key)
);

CREATE INDEX idx_idempotency_keys_expires_at ON idempotency_keys (expires_at);
```

### Примечания к целостности и транзакциям
1. **Удаление поездки (`БП-9`, `ФТ-17`):** `DELETE FROM trips WHERE id = $1` каскадно удаляет `trip_members`, `trip_invites`, `trip_day_states`, `activities`, `places` и `idempotency_keys`. Порядок удаления активностей до мест гарантируется внешним ключом (`ON DELETE CASCADE` на `trip_id` у `activities` и `places`, при `ON DELETE RESTRICT` на `place_id` — при удалении поездки используется явный порядок удаления `activities` $\to$ `trip_day_states` $\to$ `places` $\to$ `idempotency_keys` $\to$ `trip_invites` $\to$ `trip_members` $\to$ `trips` внутри одной транзакции).
2. **Удаление места (`БП-6`, `ФТ-40`):** ограничение `ON DELETE RESTRICT` на `activities(place_id)` на уровне БД защищает от удаления места, пока оно используется хотя бы в одной активности.
3. **Исключение Seq Scan (`НФТ-16`):** все проверки количества активностей дня и выборки каталога идут по индексам `(trip_id, day_date, sort_order)` и `(place_id)`.
4. **Ленивое создание `trip_day_states` и OCC (`ФТ-11`, `ФТ-28`, `БП-7`):** если для `(trip_id, day_date)` записи ещё нет, чтение дня возвращает `dayVersion = 0`. При первой мутации дня с `expectedDayVersion = 0` транзакция выполняет `INSERT INTO trip_day_states (trip_id, day_date, day_version) VALUES ($1, $2, 0) ON CONFLICT DO NOTHING`, затем `SELECT day_version FROM trip_day_states WHERE trip_id = $1 AND day_date = $2 FOR UPDATE`, проверяет `day_version = expectedDayVersion`, выполняет мутацию (`sort_order` с отложенным индексом `uq_activities_day_order`) и инкрементирует `day_version = day_version + 1` (таким образом, любая зафиксированная строка после первой мутации имеет `day_version >= 1`). При `expectedDayVersion >= 1` и отсутствии строки возвращается конфликт `409 DAY_VERSION_CONFLICT` с `currentDayVersion = 0` без создания строки.
5. **Идемпотентность добавления активности (`ФТ-36`):** при наличии заголовка `Idempotency-Key` проверка и запись в `idempotency_keys` выполняются в той же транзакции, что и вставка в `activities`. Если активная запись (`expires_at > NOW()`) найдена с тем же `request_hash`, возвращаются сохранённые `status_code` и `response_body` без повторного изменения дня; при другом `request_hash` возвращается `409 IDEMPOTENCY_CONFLICT`. Просроченная запись (`expires_at <= NOW()`) перезаписывается.

---

## Проверка модели
- [x] Каждая сущность словаря из `vision.md` присутствует в модели или явно помечена как вычисляемая с объяснением.
- [x] Каждое поле таблицы привязано к закрываемому ФТ или НФТ.
- [x] Ключи, связи, ограничения из БП (`1..60 дней`, `1..100 активностей`, формат `visit_time`, `DEFERRABLE` для `sort_order`, `ON DELETE RESTRICT` для используемых мест) зафиксированы в схеме.
