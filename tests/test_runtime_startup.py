import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import run_selfbot as runtime


class RuntimeStartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_database_is_initialized_and_supervisor_waits_for_qr_session(self):
        calls = []

        async def initialize_database():
            calls.append("database")

        async def get_active_sessions():
            calls.append("sessions")
            return {}

        async def stop_after_poll(_seconds):
            raise asyncio.CancelledError

        with patch.object(runtime, "init_db", side_effect=initialize_database), patch.object(
            runtime, "is_runtime_enabled", side_effect=[True]
        ), patch.object(
            runtime.login_manager, "get_active_sessions", side_effect=get_active_sessions
        ), patch.object(runtime, "run_selfbot", new_callable=AsyncMock) as start_client, patch.object(
            runtime.asyncio, "sleep", side_effect=stop_after_poll
        ):
            with self.assertRaises(asyncio.CancelledError):
                await runtime.main()

        self.assertEqual(calls, ["database", "sessions"])
        start_client.assert_not_awaited()

    async def test_existing_sessions_are_started_after_database_initialization(self):
        calls = []
        owner_id = runtime.settings.OWNER_ID

        async def initialize_database():
            calls.append("database")

        async def get_active_sessions():
            calls.append("sessions")
            return {owner_id: "test-session"}

        async def start_client(*, session_string):
            calls.append(("client", session_string))

        async def stop_after_start(_seconds):
            # Yield once so the newly-created account task can start before stopping the supervisor.
            await asyncio.get_running_loop().run_in_executor(None, lambda: None)
            raise asyncio.CancelledError

        with patch.object(runtime, "init_db", side_effect=initialize_database), patch.object(
            runtime, "is_runtime_enabled", side_effect=[True]
        ), patch.object(
            runtime.login_manager, "get_active_sessions", side_effect=get_active_sessions
        ), patch.object(
            runtime, "run_selfbot", side_effect=start_client
        ), patch.object(runtime.asyncio, "sleep", side_effect=stop_after_start):
            with self.assertRaises(asyncio.CancelledError):
                await runtime.main()

        self.assertEqual(calls, ["database", "sessions", ("client", "test-session")])


if __name__ == "__main__":
    unittest.main()
