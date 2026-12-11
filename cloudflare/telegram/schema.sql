CREATE TABLE IF NOT EXISTS selfix_bot_updates (
  update_id INTEGER PRIMARY KEY,
  processed_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_selfix_bot_updates_processed_at
  ON selfix_bot_updates(processed_at);

CREATE TABLE IF NOT EXISTS selfix_bot_preferences (
  owner_id TEXT PRIMARY KEY,
  ai_provider TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
