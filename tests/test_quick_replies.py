import unittest
from unittest.mock import AsyncMock

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

import services.quick_replies as quick_module
from database.models import Base, QuickReply
from services.quick_replies import QuickReplyService


class QuickReplyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.original_sessions = quick_module.AsyncSessionLocal
        quick_module.AsyncSessionLocal = self.sessions

    async def asyncTearDown(self):
        quick_module.AsyncSessionLocal = self.original_sessions
        await self.engine.dispose()

    async def test_add_updates_existing_keyword_without_duplicates(self):
        service = QuickReplyService(client=None)
        first = await service.add(10, "hello", "Hi")
        second = await service.add(10, "hello", "Hello again")
        self.assertEqual(first.id, second.id)
        rows = await service.list(10)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].reply_text, "Hello again")

    async def test_delete_and_clear_are_owner_scoped(self):
        service = QuickReplyService(client=None)
        row = await service.add(10, "one", "reply")
        await service.add(20, "two", "other")
        self.assertFalse(await service.delete(20, row.id))
        self.assertTrue(await service.delete(10, row.id))
        await service.add(10, "three", "reply")
        self.assertEqual(await service.clear(10), 1)
        self.assertEqual(len(await service.list(10)), 0)
        self.assertEqual(len(await service.list(20)), 1)

    async def test_incoming_exact_match_replies_once_and_respects_cooldown(self):
        service = QuickReplyService(client=None, cooldown_seconds=30)
        await service.add(10, "hello", "Hi there")

        class Sender:
            bot = False

        class Event:
            out = False
            is_private = True
            via_bot_id = None
            chat_id = 55
            raw_text = "HELLO"
            reply = AsyncMock()

            async def get_sender(self):
                return Sender()

        event = Event()
        self.assertTrue(await service.handle_incoming(event, 10))
        event.reply.assert_awaited_once_with("Hi there")
        self.assertFalse(await service.handle_incoming(event, 10))
        event.reply.assert_awaited_once()

    async def test_group_messages_are_not_auto_replied(self):
        service = QuickReplyService(client=None)
        await service.add(10, "hello", "Hi")

        class Event:
            out = False
            is_private = False
            chat_id = -100
            raw_text = "hello"

        self.assertFalse(await service.handle_incoming(Event(), 10))


if __name__ == "__main__":
    unittest.main()
