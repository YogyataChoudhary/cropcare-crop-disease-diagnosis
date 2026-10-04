-- 03 Data Model, section 3. Applied at every startup (idempotent). Pragmas are set per connection in db.py.
CREATE TABLE IF NOT EXISTS regions (
  id            INTEGER PRIMARY KEY,
  state         TEXT NOT NULL,
  district      TEXT NOT NULL,
  lat           REAL NOT NULL,
  lon           REAL NOT NULL,
  UNIQUE (state, district)
);

CREATE TABLE IF NOT EXISTS users (
  id                INTEGER PRIMARY KEY,
  username          TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash     TEXT NOT NULL,                       -- scrypt$<salt_hex>$<hash_hex>
  role              TEXT NOT NULL CHECK (role IN ('farmer','officer')),
  display_name      TEXT NOT NULL,
  language          TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en','kn','hi','ta')),
  region_id         INTEGER REFERENCES regions(id),      -- farmer default region; null for officers
  created_at        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  token         TEXT PRIMARY KEY,                        -- secrets.token_urlsafe(32)
  user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at    TEXT NOT NULL,
  expires_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS plots (
  id            INTEGER PRIMARY KEY,
  user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name          TEXT NOT NULL,
  crop          TEXT NOT NULL CHECK (crop IN ('tomato','potato','maize')),
  region_id     INTEGER NOT NULL REFERENCES regions(id),
  area_ha       REAL NOT NULL CHECK (area_ha >= 0.01 AND area_ha <= 100),
  lat           REAL,                                     -- optional, 4 decimals
  lon           REAL,
  soil_json     TEXT,                                     -- SoilSnapshot JSON or NULL
  created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_plots_user ON plots(user_id);

CREATE TABLE IF NOT EXISTS diagnoses (
  id              TEXT PRIMARY KEY,                       -- uuid4
  user_id         INTEGER NOT NULL REFERENCES users(id),
  plot_id         INTEGER REFERENCES plots(id) ON DELETE SET NULL,
  region_id       INTEGER NOT NULL REFERENCES regions(id),
  crop            TEXT NOT NULL CHECK (crop IN ('tomato','potato','maize')),
  organ           TEXT NOT NULL CHECK (organ IN ('leaf','tuber')),
  lat             REAL,
  lon             REAL,
  lang            TEXT NOT NULL CHECK (lang IN ('en','kn','hi','ta')),
  status          TEXT NOT NULL CHECK (status IN ('ok','uncertain','unknown','not_plant','bad_quality','error')),
  reason          TEXT,                                   -- quality/error reason code, see 4.4
  blur_score      REAL,
  brightness      REAL,
  foreground_frac REAL,
  plant_prob      REAL,
  ood_score       REAL,
  ood_threshold   REAL,
  top1_class_id   TEXT,                                   -- NULL for not_plant, bad_quality, error
  top1_prob       REAL,
  top3_json       TEXT,                                   -- [{"class_id":..,"prob":..}] x3
  severity_pct    INTEGER,                                -- 0..100 or NULL
  severity_band   TEXT CHECK (severity_band IN ('healthy','mild','moderate','severe','critical')),
  image_file      TEXT NOT NULL,                          -- '<id>.jpg'
  thumb_file      TEXT NOT NULL,                          -- '<id>_thumb.jpg', 256 px long side
  lesion_file     TEXT,                                   -- '<id>_lesion.jpg' or NULL
  cam_file        TEXT,                                   -- '<id>_cam.jpg' or NULL
  impact_json     TEXT,                                   -- Impact JSON or NULL
  weather_json    TEXT,                                   -- WeatherRisk JSON or NULL
  referred        INTEGER NOT NULL DEFAULT 0 CHECK (referred IN (0,1)),   -- set to 1 by the server when status = unknown
  seeded          INTEGER NOT NULL DEFAULT 0 CHECK (seeded IN (0,1)),     -- 1 for sample data created by seed.py --sample
  model_version   TEXT NOT NULL,
  latency_ms      INTEGER NOT NULL,
  created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_diag_user_time   ON diagnoses(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_diag_region_time ON diagnoses(region_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_diag_status      ON diagnoses(status);
CREATE INDEX IF NOT EXISTS idx_diag_class       ON diagnoses(top1_class_id);

CREATE TABLE IF NOT EXISTS reviews (
  id              INTEGER PRIMARY KEY,
  diagnosis_id    TEXT NOT NULL UNIQUE REFERENCES diagnoses(id) ON DELETE CASCADE,
  reviewer_id     INTEGER NOT NULL REFERENCES users(id),
  verdict         TEXT NOT NULL CHECK (verdict IN ('confirmed','corrected','new_condition','unusable')),
  label_class_id  TEXT,                                   -- required when verdict = 'corrected'
  note            TEXT,                                   -- required when verdict = 'new_condition'
  created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_cache (
  key           TEXT PRIMARY KEY,                         -- e.g. 'weather:12.97:77.59:2026-10-02'
  value_json    TEXT NOT NULL,
  fetched_at    TEXT NOT NULL,
  expires_at    TEXT NOT NULL
);
