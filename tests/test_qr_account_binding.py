import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from helper.login import LoginManager


class QRAccountBindingTests(unittest.IsolatedAsyncioTestCase):
    async def test_qr_from_another_account_is_not_saved(self):
        manager = LoginManager()
        qr = SimpleNamespace(wait=AsyncMock())
        client = SimpleNamespace(
            get_me=AsyncMock(return_value=SimpleNamespace(id=222222)),
            session=SimpleNamespace(save=lambda: "sensitive-session"),
            disconnect=AsyncMock(),
        )
        manager._pending[111111] = {"client": client, "qr": qr}
        manager._save_session = AsyncMock()

        success, message = await manager.finish_qr_login(111111)

        self.assertFalse(success)
        self.assertIn("حساب تلگرام دیگری", message)
        manager._save_session.assert_not_awaited()
        client.disconnect.assert_awaited_once()
        self.assertNotIn(111111, manager._pending)


if __name__ == "__main__":
    unittest.main()
