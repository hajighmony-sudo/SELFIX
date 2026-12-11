CREATE TABLE IF NOT EXISTS selfix_bot_updates (update_id INTEGER PRIMARY KEY, processed_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_selfix_bot_updates_processed_at ON selfix_bot_updates(processed_at);
CREATE TABLE IF NOT EXISTS selfix_bot_preferences (owner_id TEXT PRIMARY KEY, ai_provider TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS selfix_settings (chat_id TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(chat_id,key));
CREATE TABLE IF NOT EXISTS selfix_keyword_rules (chat_id TEXT NOT NULL, keyword TEXT NOT NULL, reply TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(chat_id,keyword));
CREATE TABLE IF NOT EXISTS selfix_group_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT NOT NULL, user_id TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_selfix_group_messages_recent ON selfix_group_messages(chat_id,user_id,created_at);
CREATE TABLE IF NOT EXISTS selfix_known_groups (chat_id TEXT PRIMARY KEY, title TEXT NOT NULL, type TEXT NOT NULL, last_seen TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_selfix_known_groups_last_seen ON selfix_known_groups(last_seen);
