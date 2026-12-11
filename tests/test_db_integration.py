import unittest
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

import services.groups as groups_module
import services.security as security_module
from database.models import Base, ContactLabel, LoginAlertSettings, GroupSettings, FilteredWord
from services.groups import GroupsService
from services.security import SecurityService


class DatabaseIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.old_security_sessions = security_module.AsyncSessionLocal
        self.old_group_sessions = groups_module.AsyncSessionLocal
        security_module.AsyncSessionLocal = self.sessions
        groups_module.AsyncSessionLocal = self.sessions

    async def asyncTearDown(self):
        security_module.AsyncSessionLocal = self.old_security_sessions
        groups_module.AsyncSessionLocal = self.old_group_sessions
        await self.engine.dispose()

    async def test_contact_label_upsert_and_list(self):
        service = SecurityService(client=None)
        await service.set_contact_label(10, 20, "Test User", "friend")
        await service.set_contact_label(10, 20, "Updated Name", "enemy")
        friends = await service.list_contact_labels(10, "friend")
        enemies = await service.list_contact_labels(10, "enemy")
        self.assertEqual(friends, [])
        self.assertEqual(len(enemies), 1)
        self.assertEqual(enemies[0].target_name, "Updated Name")
        await service.remove_contact_label(10, 20)
        self.assertEqual(await service.list_contact_labels(10, "enemy"), [])

    async def test_login_alert_setting_persists(self):
        service = SecurityService(client=None)
        self.assertTrue(await service.login_alerts_enabled(77))
        await service.set_login_alerts(77, False)
        self.assertFalse(await service.login_alerts_enabled(77))
        await service.set_login_alerts(77, True)
        self.assertTrue(await service.login_alerts_enabled(77))

    async def test_force_join_channel_is_normalized_and_persisted(self):
        service = GroupsService(client=None)
        await service.set_force_join(10, -100123, True, "https://t.me/sample_channel")
        async with self.sessions() as session:
            result = await session.execute(select(GroupSettings).where(
                GroupSettings.user_id == 10, GroupSettings.chat_id == -100123
            ))
            row = result.scalar_one()
        self.assertTrue(row.force_join)
        self.assertEqual(row.force_join_channel, "sample_channel")
        with self.assertRaises(ValueError):
            await service.set_force_join(10, -100123, True, "not a valid channel!")


    async def test_filtered_words_are_scoped_to_the_current_group(self):
        async with self.sessions() as session:
            session.add_all([
                GroupSettings(user_id=10, chat_id=-1001, word_filter=True),
                GroupSettings(user_id=10, chat_id=-1002, word_filter=True),
                FilteredWord(user_id=10, chat_id=-1001, word="local-one"),
                FilteredWord(user_id=10, chat_id=-1002, word="local-two"),
                FilteredWord(user_id=10, chat_id=None, word="global-word"),
            ])
            await session.commit()

        class FakeEvent:
            is_group = True
            out = False
            sender_id = 55
            def __init__(self, chat_id, raw_text):
                self.chat_id = chat_id
                self.raw_text = raw_text

        service = GroupsService(client=None)
        self.assertTrue(await service.check_filtered_word(
            FakeEvent(-1001, "contains LOCAL-ONE"), 10
        ))
        self.assertFalse(await service.check_filtered_word(
            FakeEvent(-1002, "contains local-one"), 10
        ))
        self.assertTrue(await service.check_filtered_word(
            FakeEvent(-1002, "contains local-two"), 10
        ))
        self.assertTrue(await service.check_filtered_word(
            FakeEvent(-1001, "contains GLOBAL-WORD"), 10
        ))
        self.assertTrue(await service.check_filtered_word(
            FakeEvent(-1002, "contains global-word"), 10
        ))

    async def test_filtered_words_do_not_apply_when_group_filter_is_disabled(self):
        async with self.sessions() as session:
            session.add(FilteredWord(user_id=10, chat_id=None, word="blocked"))
            session.add(GroupSettings(user_id=10, chat_id=-1003, word_filter=False))
            await session.commit()

        class FakeEvent:
            is_group = True
            out = False
            sender_id = 55
            chat_id = -1003
            raw_text = "blocked"

        self.assertFalse(await GroupsService(client=None).check_filtered_word(FakeEvent(), 10))

    async def test_force_join_membership_check_uses_telethon_permissions(self):
        class FakeClient:
            async def get_entity(self, username):
                self.username = username
                return "channel-entity"
            async def get_permissions(self, entity, user_id):
                self.lookup = (entity, user_id)
                return object()

        class FakeEvent:
            is_group = True
            out = False
            sender_id = 44
            chat_id = -100123

        async with self.sessions() as session:
            session.add(GroupSettings(
                user_id=10, chat_id=-100123, force_join=True,
                force_join_channel="sample_channel",
            ))
            await session.commit()
        fake = FakeClient()
        service = GroupsService(client=fake)
        self.assertFalse(await service.check_force_join(FakeEvent(), 10))
        self.assertEqual(fake.username, "@sample_channel")
        self.assertEqual(fake.lookup, ("channel-entity", 44))


if __name__ == "__main__":
    unittest.main()
