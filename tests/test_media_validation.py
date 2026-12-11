import unittest

from services.media import MediaService


class MediaUrlValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_non_http_schemes_are_rejected(self):
        service = MediaService.__new__(MediaService)
        with self.assertRaises(ValueError):
            await service._validate_url("file:///etc/passwd")

    async def test_embedded_credentials_are_rejected(self):
        service = MediaService.__new__(MediaService)
        with self.assertRaises(ValueError):
            await service._validate_url("https://user:pass@example.com/video")

    async def test_local_hosts_are_rejected_before_dns_lookup(self):
        service = MediaService.__new__(MediaService)
        with self.assertRaises(ValueError):
            await service._validate_url("http://localhost/private")


if __name__ == "__main__":
    unittest.main()
