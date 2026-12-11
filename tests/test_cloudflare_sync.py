import unittest
from unittest.mock import patch

from services.cloudflare_sync import CloudflareSyncService


class CloudflareSyncConfigTests(unittest.TestCase):
    def test_sync_is_disabled_without_url_and_token(self):
        with patch("services.cloudflare_sync.settings.CLOUDFLARE_API_URL", None), patch(
            "services.cloudflare_sync.settings.CLOUDFLARE_API_TOKEN", None
        ):
            service = CloudflareSyncService()
        self.assertFalse(service.enabled)

    def test_sync_requires_both_url_and_token(self):
        with patch(
            "services.cloudflare_sync.settings.CLOUDFLARE_API_URL",
            "https://example.workers.dev/",
        ), patch("services.cloudflare_sync.settings.CLOUDFLARE_API_TOKEN", None):
            service = CloudflareSyncService()
        self.assertFalse(service.enabled)
        self.assertEqual(service.base_url, "https://example.workers.dev")

    def test_status_requires_configuration(self):
        import asyncio

        with patch("services.cloudflare_sync.settings.CLOUDFLARE_API_URL", None), patch(
            "services.cloudflare_sync.settings.CLOUDFLARE_API_TOKEN", None
        ):
            service = CloudflareSyncService()
        with self.assertRaisesRegex(RuntimeError, "not configured"):
            asyncio.run(service.get_status())

    def test_status_returns_only_public_health_fields(self):
        import asyncio
        from unittest.mock import patch

        class FakeResponse:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            def raise_for_status(self):
                return None

            async def json(self):
                return {
                    "connected": True,
                    "state": "online",
                    "version": "0.8.0",
                    "last_seen": "2026-12-11T23:00:00Z",
                    "private_data": "must-not-leak",
                }

        class FakeSession:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            def get(self, url):
                self.url = url
                return FakeResponse()

        with patch("services.cloudflare_sync.settings.CLOUDFLARE_API_URL", "https://example.workers.dev"), patch(
            "services.cloudflare_sync.settings.CLOUDFLARE_API_TOKEN", "test-token"
        ), patch("services.cloudflare_sync.aiohttp.ClientSession", FakeSession):
            service = CloudflareSyncService()
            result = asyncio.run(service.get_status())

        self.assertEqual(result["connected"], True)
        self.assertEqual(result["version"], "0.8.0")
        self.assertNotIn("private_data", result)

    def test_non_https_cloudflare_endpoint_is_disabled(self):
        with patch("services.cloudflare_sync.settings.CLOUDFLARE_API_URL", "http://example.workers.dev"), patch(
            "services.cloudflare_sync.settings.CLOUDFLARE_API_TOKEN", "test-token"
        ):
            service = CloudflareSyncService()
        self.assertFalse(service.enabled)

    def test_sync_interval_is_bounded(self):
        with patch("services.cloudflare_sync.settings.CLOUDFLARE_API_URL", "https://example.workers.dev"), patch(
            "services.cloudflare_sync.settings.CLOUDFLARE_API_TOKEN", "test-token"
        ), patch("services.cloudflare_sync.settings.CLOUDFLARE_SYNC_INTERVAL_SECONDS", 1):
            service = CloudflareSyncService()
        self.assertTrue(service.enabled)
        self.assertEqual(service.interval, 30)


if __name__ == "__main__":
    unittest.main()
