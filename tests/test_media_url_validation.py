import socket
import unittest
from unittest.mock import patch

from services.media import MediaService


class MediaUrlValidationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.service = MediaService.__new__(MediaService)

    async def test_accepts_public_http_url(self):
        answer = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))]
        with patch("services.media.socket.getaddrinfo", return_value=answer):
            self.assertEqual(
                await self.service._validate_url("https://example.com/video"),
                "https://example.com/video",
            )

    async def test_rejects_non_http_schemes(self):
        with self.assertRaises(ValueError):
            await self.service._validate_url("file:///etc/passwd")

    async def test_rejects_embedded_credentials(self):
        with self.assertRaises(ValueError):
            await self.service._validate_url("https://user:pass@example.com/video")

    async def test_rejects_private_or_loopback_dns_results(self):
        answer = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))]
        with patch("services.media.socket.getaddrinfo", return_value=answer):
            with self.assertRaises(ValueError):
                await self.service._validate_url("https://example.com/video")

    async def test_rejects_mixed_public_and_private_dns_results(self):
        answer = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443)),
        ]
        with patch("services.media.socket.getaddrinfo", return_value=answer):
            with self.assertRaises(ValueError):
                await self.service._validate_url("https://example.com/video")

    async def test_rejects_local_hostnames(self):
        with self.assertRaises(ValueError):
            await self.service._validate_url("http://printer.local/status")


if __name__ == "__main__":
    unittest.main()
