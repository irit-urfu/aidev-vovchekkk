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
