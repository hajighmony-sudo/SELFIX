import unittest

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from database.models import Base, ContactLabel, GroupSettings, GroupAntiSpamConfig


class DatabaseIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_schema_creates_new_tables_without_migration(self):
        async with self.engine.connect() as conn:
            names = await conn.run_sync(lambda sync: set(__import__(
                "sqlalchemy").inspect(sync).get_table_names()))
        self.assertIn("contact_labels", names)
        self.assertIn("group_settings", names)
        self.assertIn("group_anti_spam_config", names)
        self.assertIn("login_alert_settings", names)

    async def test_contact_label_is_unique_per_owner_and_target(self):
        async with self.sessions() as session:
            session.add(ContactLabel(user_id=10, target_id=20, target_name="A", label="friend"))
            await session.commit()
        async with self.sessions() as session:
            session.add(ContactLabel(user_id=10, target_id=20, target_name="B", label="enemy"))
            with self.assertRaises(IntegrityError):
                await session.commit()
            await session.rollback()

    async def test_group_settings_and_thresholds_survive_new_session(self):
        async with self.sessions() as session:
            session.add(GroupSettings(user_id=10, chat_id=-100, anti_spam=True))
            session.add(GroupAntiSpamConfig(
                user_id=10, chat_id=-100, max_messages=7, window_seconds=12
            ))
            await session.commit()
        async with self.sessions() as session:
            group = (await session.execute(select(GroupSettings).where(
                GroupSettings.user_id == 10, GroupSettings.chat_id == -100
            ))).scalar_one()
            config = (await session.execute(select(GroupAntiSpamConfig).where(
                GroupAntiSpamConfig.user_id == 10, GroupAntiSpamConfig.chat_id == -100
            ))).scalar_one()
            self.assertTrue(group.anti_spam)
            self.assertEqual((config.max_messages, config.window_seconds), (7, 12))


if __name__ == "__main__":
    unittest.main()
