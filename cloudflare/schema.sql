CREATE TABLE IF NOT EXISTS selfix_instances (
  id TEXT PRIMARY KEY CHECK (id = 'primary'),
  version TEXT NOT NULL DEFAULT 'unknown',
  state TEXT NOT NULL DEFAULT 'offline' CHECK (state IN ('online', 'offline', 'degraded')),
  last_seen TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_selfix_instances_last_seen
ON selfix_instances(last_seen);
