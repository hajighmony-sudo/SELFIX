import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import run_selfbot as runtime


class RuntimeStartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_database_is_initialized_and_supervisor_waits_for_qr_session(self):
        calls = []

        async def initialize_database():
            calls.append("database")

        async def get_session(owner_id):
            calls.append(("session", owner_id))
            return None

        with patch.object(runtime, "init_db", side_effect=initialize_database), patch.object(
            runtime, "is_runtime_enabled", side_effect=[True, False]
        ), patch.object(runtime.login_manager, "get_session", side_effect=get_session), patch.object(
            runtime, "run_selfbot", new_callable=AsyncMock
        ) as start_client, patch.object(
            runtime.asyncio, "sleep", side_effect=asyncio.CancelledError
        ):
            with self.assertRaises(asyncio.CancelledError):
                await runtime.main()

        self.assertEqual(calls, ["database", ("session", runtime.settings.OWNER_ID)])
        start_client.assert_not_awaited()

    async def test_existing_session_starts_client_after_database_initialization(self):
        calls = []

        async def initialize_database():
            calls.append("database")

        async def get_session(owner_id):
            calls.append("session")
            return "test-session"

        async def start_client(*, session_string):
            calls.append(("client", session_string))

        with patch.object(runtime, "init_db", side_effect=initialize_database), patch.object(
            runtime, "is_runtime_enabled", side_effect=[True, False, False]
        ), patch.object(runtime.login_manager, "get_session", side_effect=get_session), patch.object(
            runtime, "run_selfbot", side_effect=start_client
        ), patch.object(runtime.asyncio, "sleep", side_effect=asyncio.CancelledError):
            with self.assertRaises(asyncio.CancelledError):
                await runtime.main()

        self.assertEqual(calls, ["database", "session", ("client", "test-session")])


if __name__ == "__main__":
    unittest.main()
