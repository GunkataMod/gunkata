-- Gunkata level index: dynamic data. SQLite / libSQL (Turso).
-- Applied in order by src/store/sql.js; each file runs once and is recorded in schema_migrations.
-- After adding or changing a file here, run: npm run sync-migrations
-- No column holds an e-mail address, a name of a person, an IP address or an installation id:
-- installations and addresses appear only as keyed hashes (docs/server.md, "Privacy").

CREATE TABLE meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
) WITHOUT ROWID;

-- One row per level the backend knows. In the hybrid layout the files and the canonical
-- metadata live in the gunkata-levels repository (files_origin = 'static') and this row is a
-- mirror that carries the counters. In the all-in-one layout the files are in the file store.
CREATE TABLE levels (
  slug             TEXT PRIMARY KEY,
  title            TEXT NOT NULL,
  description      TEXT NOT NULL DEFAULT '',
  song_title       TEXT NOT NULL DEFAULT '',
  song_artist      TEXT NOT NULL DEFAULT '',
  mapper           TEXT NOT NULL DEFAULT '',
  duration_seconds REAL NOT NULL,
  tempo_bpm        REAL,
  tags             TEXT NOT NULL DEFAULT '[]',      -- JSON list of text
  requires         TEXT NOT NULL DEFAULT '[]',      -- JSON list of text; empty = plays on the stock game
  requires_modkit  INTEGER NOT NULL DEFAULT 0,
  game_version     TEXT,
  difficulties     TEXT NOT NULL DEFAULT '[]',
  workout          TEXT,                            -- JSON object or NULL
  intensity        REAL,
  source_url       TEXT,
  audio_included   INTEGER NOT NULL DEFAULT 0,
  added            TEXT,                            -- YYYY-MM-DD
  level_bytes      INTEGER NOT NULL,
  level_sha256     TEXT NOT NULL,
  has_cover        INTEGER NOT NULL DEFAULT 1,
  previews         TEXT NOT NULL DEFAULT '[]',      -- JSON list of file names
  files_origin     TEXT NOT NULL CHECK (files_origin IN ('static', 'store')),
  status           TEXT NOT NULL DEFAULT 'listed' CHECK (status IN ('listed', 'unlisted')),
  publish_ref      TEXT,                            -- e.g. the pull request that adds it to the index
  search           TEXT NOT NULL DEFAULT '',        -- lower-case title, song, artist, mapper and tags
  downloads        INTEGER NOT NULL DEFAULT 0,
  rating_sum       INTEGER NOT NULL DEFAULT 0,
  rating_count     INTEGER NOT NULL DEFAULT 0,
  created_at       INTEGER NOT NULL,
  updated_at       INTEGER NOT NULL
) WITHOUT ROWID;
CREATE INDEX levels_status_added ON levels (status, added);

CREATE TABLE ratings (
  level_slug   TEXT NOT NULL REFERENCES levels (slug) ON DELETE CASCADE,
  install_hash TEXT NOT NULL,
  stars        INTEGER NOT NULL CHECK (stars BETWEEN 1 AND 5),
  created_at   INTEGER NOT NULL,
  updated_at   INTEGER NOT NULL,
  PRIMARY KEY (level_slug, install_hash)
) WITHOUT ROWID;

CREATE TABLE reviews (
  id           TEXT PRIMARY KEY,
  level_slug   TEXT NOT NULL REFERENCES levels (slug) ON DELETE CASCADE,
  install_hash TEXT NOT NULL,
  body         TEXT NOT NULL,
  status       TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
  created_at   INTEGER NOT NULL,
  moderated_at INTEGER,
  UNIQUE (level_slug, install_hash)
);
CREATE INDEX reviews_status ON reviews (status, created_at);

CREATE TABLE submissions (
  id            TEXT PRIMARY KEY,
  token_hash    TEXT NOT NULL,                      -- SHA-256 of the submitter's status token
  install_hash  TEXT NOT NULL,
  slug          TEXT NOT NULL,
  title         TEXT NOT NULL,
  summary       TEXT NOT NULL,                      -- JSON: what the maintainer list shows
  status        TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'rejected', 'withdrawn')),
  reason        TEXT,
  publish_ref   TEXT,
  files         TEXT NOT NULL,                      -- JSON list of file names kept in the file store
  bundle_sha256 TEXT NOT NULL,
  bundle_bytes  INTEGER NOT NULL,
  audio_state   TEXT NOT NULL DEFAULT 'none' CHECK (audio_state IN ('none', 'awaited', 'stored')),
  audio_name    TEXT,
  created_at    INTEGER NOT NULL,
  decided_at    INTEGER
);
CREATE INDEX submissions_status ON submissions (status, created_at);
CREATE INDEX submissions_bundle ON submissions (bundle_sha256);

-- One mark per installation, level and day, so a download is counted once. Rows older than
-- two days are deleted.
CREATE TABLE download_marks (
  level_slug   TEXT NOT NULL,
  install_hash TEXT NOT NULL,
  day          TEXT NOT NULL,
  PRIMARY KEY (level_slug, install_hash, day)
) WITHOUT ROWID;
CREATE INDEX download_marks_day ON download_marks (day);

-- Fixed-window counters. The key holds a keyed hash, never an address. Rows are deleted
-- once their window has passed.
CREATE TABLE rate_limits (
  key          TEXT NOT NULL,
  window_start INTEGER NOT NULL,
  count        INTEGER NOT NULL,
  expires_at   INTEGER NOT NULL,
  PRIMARY KEY (key, window_start)
) WITHOUT ROWID;
CREATE INDEX rate_limits_expires ON rate_limits (expires_at);
