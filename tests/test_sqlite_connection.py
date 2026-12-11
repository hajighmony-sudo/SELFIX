import sqlite3
import tempfile
import unittest
from pathlib import Path

from database.db import _configure_sqlite_connection


class SQLiteConnectionConfigurationTests(unittest.TestCase):
    def test_foreign_keys_and_busy_timeout_are_enabled(self):
        connection = sqlite3.connect(":memory:")
        try:
            _configure_sqlite_connection(connection, enable_wal=False)
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(connection.execute("PRAGMA busy_timeout").fetchone()[0], 30000)
        finally:
            connection.close()

    def test_wal_is_enabled_for_file_databases(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "selfbot.db"
            connection = sqlite3.connect(database_path)
            try:
                _configure_sqlite_connection(connection, enable_wal=True)
                self.assertEqual(connection.execute("PRAGMA journal_mode").fetchone()[0], "wal")
                self.assertEqual(connection.execute("PRAGMA synchronous").fetchone()[0], 1)
                self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            finally:
                connection.close()


if __name__ == "__main__":
    unittest.main()
