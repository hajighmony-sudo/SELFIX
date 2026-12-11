import unittest
from unittest.mock import patch

from cryptography.fernet import Fernet

from config.settings import settings
from helper.login import LoginManager


class SessionEncryptionTests(unittest.TestCase):
    def setUp(self):
        self.manager = LoginManager()
        self.key = Fernet.generate_key().decode("ascii")

    def test_session_is_encrypted_and_round_trips(self):
        with patch.object(settings, "SESSION_ENCRYPTION_KEY", self.key):
            encrypted = self.manager._encrypt_session("sensitive-session-value")
            self.assertTrue(encrypted.startswith("fernet:"))
            self.assertNotIn("sensitive-session-value", encrypted)
            self.assertEqual(
                self.manager._decrypt_session(encrypted),
                "sensitive-session-value",
            )

    def test_legacy_plaintext_session_remains_readable(self):
        with patch.object(settings, "SESSION_ENCRYPTION_KEY", ""):
            self.assertEqual(
                self.manager._decrypt_session("legacy-session"),
                "legacy-session",
            )

    def test_encrypted_session_requires_the_original_key(self):
        with patch.object(settings, "SESSION_ENCRYPTION_KEY", self.key):
            encrypted = self.manager._encrypt_session("session")
        with patch.object(settings, "SESSION_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii")):
            with self.assertRaises(RuntimeError):
                self.manager._decrypt_session(encrypted)


if __name__ == "__main__":
    unittest.main()
