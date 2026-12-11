import unittest
from unittest.mock import AsyncMock

from services.tools import ToolsService


class CurrencyDataSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def test_currency_does_not_report_hard_coded_sample_prices(self):
        service = ToolsService.__new__(ToolsService)
        event = type("Event", (), {"reply": AsyncMock()})()

        await service.currency(event)

        event.reply.assert_awaited_once()
        message = event.reply.await_args.args[0]
        self.assertIn("منبع معتبر و زنده", message)
        self.assertNotIn("90,000", message)
        self.assertNotIn("5,200,000", message)
        self.assertNotIn("2,650", message)


if __name__ == "__main__":
    unittest.main()
