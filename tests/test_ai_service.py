import unittest

from services.ai import AIConfigurationError, AIService, PROVIDERS, SPECIALISTS


class AIProviderTests(unittest.TestCase):
    def test_all_requested_providers_are_registered(self):
        self.assertEqual(set(PROVIDERS), {"gemini", "chatgpt", "deepseek", "grok"})

    def test_provider_aliases(self):
        self.assertEqual(AIService.normalize_provider("openai"), "chatgpt")
        self.assertEqual(AIService.normalize_provider("gpt"), "chatgpt")
        self.assertEqual(AIService.normalize_provider("xai"), "grok")

    def test_unknown_provider_is_rejected(self):
        with self.assertRaises(ValueError):
            AIService.normalize_provider("unknown")

    def test_specialist_roles_are_available(self):
        self.assertEqual(
            set(SPECIALISTS),
            {"programming", "writing", "translation", "study", "general"},
        )

    def test_missing_encryption_key_fails_closed(self):
        # The integration must never persist an API key in plaintext.
        from unittest.mock import patch
        from config import settings as settings_module

        with patch.object(settings_module.settings, "AI_ENCRYPTION_KEY", None):
            with self.assertRaises(AIConfigurationError):
                AIService()._cipher()


if __name__ == "__main__":
    unittest.main()
