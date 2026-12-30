-- Add an explicit in-flight state so a Worker retry never duplicates a Telegram post.
-- Existing SENT / UNCERTAIN / DISCARDED rows are preserved verbatim.
PRAGMA foreign_keys = OFF;
CREATE TABLE telegram_deliveries_v2 (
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
INSERT INTO telegram_deliveries_v2(story_key,status,headline,link,message_id,first_seen_at,last_attempt_at,resolved_at,reason)
SELECT story_key,status,headline,link,message_id,first_seen_at,last_attempt_at,resolved_at,reason FROM telegram_deliveries;
DROP TABLE telegram_deliveries;
ALTER TABLE telegram_deliveries_v2 RENAME TO telegram_deliveries;
CREATE INDEX telegram_deliveries_status_idx ON telegram_deliveries(status, first_seen_at);
PRAGMA foreign_keys = ON;
