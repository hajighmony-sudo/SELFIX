"""Wait until the owner completes the helper-bot login before starting Telethon."""
import asyncio

from config.settings import settings
from database.db import init_db
from helper.login import login_manager


async def main() -> None:
    await init_db()
    print("Waiting for the owner's Telegram session to be created via the helper bot...")
    while not await login_manager.get_session(settings.OWNER_ID):
        await asyncio.sleep(10)
    print("Telegram session found; starting the selfbot.")


if __name__ == "__main__":
    asyncio.run(main())
