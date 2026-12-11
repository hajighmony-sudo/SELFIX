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

    def test_provider_environment_key_mapping(self):
        from unittest.mock import patch
        from config import settings as settings_object

        cases = {
            "gemini": ("GEMINI_API_KEY", "g-test-key"),
            "chatgpt": ("OPENAI_API_KEY", "o-test-key"),
            "deepseek": ("DEEPSEEK_API_KEY", "d-test-key"),
            "grok": ("XAI_API_KEY", "x-test-key"),
        }
        for provider, (field, value) in cases.items():
            with self.subTest(provider=provider):
                with patch.object(settings_object, field, value):
                    self.assertEqual(AIService._environment_key(provider), value)

    def test_empty_provider_environment_key_is_unconfigured(self):
        from unittest.mock import patch
        from config import settings as settings_object

        with patch.object(settings_object, "GEMINI_API_KEY", None):
            self.assertIsNone(AIService._environment_key("gemini"))

    def test_missing_encryption_key_fails_closed(self):
        # The integration must never persist an API key in plaintext.
        from unittest.mock import patch
        from config import settings as settings_object

        with patch.object(settings_object, "AI_ENCRYPTION_KEY", None):
            with self.assertRaises(AIConfigurationError):
                AIService()._cipher()


if __name__ == "__main__":
    unittest.main()
