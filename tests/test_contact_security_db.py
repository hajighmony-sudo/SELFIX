import unittest

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import services.security as security_module
from database.models import Base, ContactLabel, LoginAlertSettings
from services.security import SecurityService
from sqlalchemy import select


class ContactAndLoginAlertDatabaseTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.original_factory = security_module.AsyncSessionLocal
        security_module.AsyncSessionLocal = self.session_factory
        self.service = SecurityService(client=None)

    async def asyncTearDown(self):
        security_module.AsyncSessionLocal = self.original_factory
        await self.engine.dispose()

    async def test_contact_label_is_upserted_and_scoped_to_owner(self):
        await self.service.set_contact_label(100, 200, "First", "friend")
        await self.service.set_contact_label(100, 200, "Updated", "enemy")
        await self.service.set_contact_label(101, 200, "Other owner", "friend")

        friends = await self.service.list_contact_labels(100, "friend")
        enemies = await self.service.list_contact_labels(100, "enemy")
        self.assertEqual(friends, [])
        self.assertEqual(len(enemies), 1)
        self.assertEqual(enemies[0].target_name, "Updated")

        async with self.session_factory() as session:
            rows = (await session.execute(select(ContactLabel))).scalars().all()
        self.assertEqual(len(rows), 2)

    async def test_remove_and_clear_only_affect_requested_owner_and_label(self):
        await self.service.set_contact_label(100, 200, "A", "friend")
        await self.service.set_contact_label(100, 201, "B", "enemy")
        await self.service.set_contact_label(101, 200, "C", "friend")

        await self.service.remove_contact_label(100, 200)
        self.assertEqual(await self.service.list_contact_labels(100, "friend"), [])
        self.assertEqual(len(await self.service.list_contact_labels(101, "friend")), 1)

        await self.service.clear_contact_labels(100, "enemy")
        self.assertEqual(await self.service.list_contact_labels(100, "enemy"), [])
        self.assertEqual(len(await self.service.list_contact_labels(101, "friend")), 1)

    async def test_login_alert_defaults_on_and_can_be_changed(self):
        self.assertTrue(await self.service.login_alerts_enabled(100))
        await self.service.set_login_alerts(100, False)
        self.assertFalse(await self.service.login_alerts_enabled(100))
        await self.service.set_login_alerts(100, True)
        self.assertTrue(await self.service.login_alerts_enabled(100))

        async with self.session_factory() as session:
            rows = (await session.execute(select(LoginAlertSettings))).scalars().all()
        self.assertEqual(len(rows), 1)


if __name__ == "__main__":
    unittest.main()
