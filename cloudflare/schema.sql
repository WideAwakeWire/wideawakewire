PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS runtime_meta (
  key TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_state (
  source_key TEXT PRIMARY KEY,
  section_id TEXT NOT NULL,
  source_name TEXT NOT NULL,
  source_type TEXT NOT NULL CHECK (source_type IN ('rss', 'telegram', 'x', 'archive', 'other')),
  source_url TEXT NOT NULL,
  config_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'HEALTHY' CHECK (status IN ('HEALTHY', 'FAILING', 'QUARANTINED', 'PAUSED')),
  consecutive_failures INTEGER NOT NULL DEFAULT 0 CHECK (consecutive_failures >= 0),
  last_success_at TEXT,
  last_failure_at TEXT,
  last_error TEXT,
  quarantine_reason TEXT,
  disabled_until TEXT,
  next_check_at TEXT,
  last_item_count INTEGER NOT NULL DEFAULT 0 CHECK (last_item_count >= 0),
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS source_state_due_idx ON source_state(status, next_check_at, section_id);

CREATE TABLE IF NOT EXISTS news_items (
  item_key TEXT PRIMARY KEY,
  source_key TEXT NOT NULL,
  section_id TEXT NOT NULL,
  title TEXT NOT NULL,
  link TEXT NOT NULL,
  published_at TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'alt',
  summary TEXT NOT NULL DEFAULT '',
  image_url TEXT NOT NULL DEFAULT '',
  media_json TEXT,
  telegram_post_url TEXT NOT NULL DEFAULT '',
  route_section TEXT,
  payload_json TEXT NOT NULL,
  inserted_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  FOREIGN KEY (source_key) REFERENCES source_state(source_key) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS news_items_section_time_idx ON news_items(section_id, published_at DESC);
CREATE INDEX IF NOT EXISTS news_items_expiry_idx ON news_items(expires_at);
CREATE INDEX IF NOT EXISTS news_items_source_time_idx ON news_items(source_key, published_at DESC);

CREATE TABLE IF NOT EXISTS telegram_deliveries (
  story_key TEXT PRIMARY KEY,
  status TEXT NOT NULL CHECK (status IN ('SENDING', 'SENT', 'UNCERTAIN', 'DISCARDED', 'FAILED')),
  headline TEXT NOT NULL,
  link TEXT NOT NULL,
  message_id TEXT,
  first_seen_at TEXT NOT NULL,
  last_attempt_at TEXT,
  resolved_at TEXT,
  reason TEXT
);
CREATE INDEX IF NOT EXISTS telegram_deliveries_status_idx ON telegram_deliveries(status, first_seen_at);

CREATE TABLE IF NOT EXISTS execution_queue (
  queue_key TEXT PRIMARY KEY,
  status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'RUNNING', 'DONE', 'FAILED', 'HELD')),
  priority INTEGER NOT NULL DEFAULT 100,
  payload_json TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  available_at TEXT NOT NULL,
  lease_until TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  last_error TEXT
);
CREATE INDEX IF NOT EXISTS execution_queue_ready_idx ON execution_queue(status, available_at, priority);

CREATE TABLE IF NOT EXISTS repair_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_key TEXT NOT NULL UNIQUE,
  occurred_at TEXT NOT NULL,
  agent TEXT NOT NULL,
  status TEXT NOT NULL,
  phase TEXT NOT NULL DEFAULT '',
  source_fault_count INTEGER,
  details_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS repair_history_time_idx ON repair_history(occurred_at DESC);
