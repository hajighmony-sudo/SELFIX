import unittest

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import services.groups as groups_module
from database.models import Base, GroupAntiSpamConfig, GroupSettings, FilteredWord
from services.groups import GroupsService


class GroupSettingsPersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.original_factory = groups_module.AsyncSessionLocal
        groups_module.AsyncSessionLocal = self.session_factory
        self.service = GroupsService(client=None)

    async def asyncTearDown(self):
        groups_module.AsyncSessionLocal = self.original_factory
        await self.engine.dispose()

    async def test_group_settings_and_thresholds_survive_new_sessions(self):
        await self.service.set_anti_spam(10, -100, True, 7, 12)
        await self.service.set_force_join(10, -100, True, "@example_channel")
        await self.service.set_word_filter(10, -100, True)

        async with self.session_factory() as session:
            group = (await session.execute(select(GroupSettings).where(
                GroupSettings.user_id == 10, GroupSettings.chat_id == -100
            ))).scalar_one()
            limits = (await session.execute(select(GroupAntiSpamConfig).where(
                GroupAntiSpamConfig.user_id == 10, GroupAntiSpamConfig.chat_id == -100
            ))).scalar_one()

        self.assertTrue(group.anti_spam)
        self.assertTrue(group.force_join)
        self.assertEqual(group.force_join_channel, "example_channel")
        self.assertTrue(group.word_filter)
        self.assertEqual((limits.max_messages, limits.window_seconds), (7, 12))

    async def test_word_filter_crud_is_scoped_to_chat_and_owner(self):
        first_id = await self.service.add_filtered_word(10, "  SPAM  ", chat_id=-100)
        duplicate_id = await self.service.add_filtered_word(10, "spam", chat_id=-100)
        other_chat_id = await self.service.add_filtered_word(10, "spam", chat_id=-200)
        other_owner_id = await self.service.add_filtered_word(11, "spam", chat_id=-100)

        self.assertEqual(first_id, duplicate_id)
        self.assertNotEqual(first_id, other_chat_id)
        self.assertNotEqual(first_id, other_owner_id)
        self.assertEqual(len(await self.service.list_filtered_words(10, -100)), 1)

        await self.service.remove_filtered_word(10, first_id, chat_id=-200)
        self.assertEqual(len(await self.service.list_filtered_words(10, -100)), 1)
        await self.service.remove_filtered_word(10, first_id, chat_id=-100)
        self.assertEqual(await self.service.list_filtered_words(10, -100), [])
        self.assertEqual(len(await self.service.list_filtered_words(11, -100)), 1)

    async def test_force_join_channel_rejects_private_or_malformed_values(self):
        for value in ("", "https://example.com/channel", "@bad-name", "https://t.me/short"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    GroupsService.normalize_force_join_channel(value)


if __name__ == "__main__":
    unittest.main()
