import unittest
from unittest.mock import AsyncMock

from services.tools import ToolsService


class FairDiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_one_random_roll_is_sent(self):
        service = ToolsService.__new__(ToolsService)
        service.client = type("ClientStub", (), {"send_file": AsyncMock(return_value="roll")})()

        result = await service.send_rigged_dice(
            chat_id=123,
            game="dice",
            target=6,
            reply_to=10,
        )

        self.assertEqual(result, "roll")
        service.client.send_file.assert_awaited_once()
        args, kwargs = service.client.send_file.await_args
        self.assertEqual(args[0], 123)
        self.assertEqual(kwargs["reply_to"], 10)


if __name__ == "__main__":
    unittest.main()
