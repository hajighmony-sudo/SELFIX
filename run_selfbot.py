#!/usr/bin/env python3
"""اجرای سلف‌بات با پشتیبانی از خاموشی/روشن‌شدن از راه دور."""
import asyncio
import logging
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.db import init_db
from selfbot.extensions import run_selfbot
from helper.login import login_manager
from config.settings import settings
from services.runtime_control import is_runtime_enabled

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)


async def main():
    if not settings.API_ID or not settings.API_HASH:
        print("⚙️ API_ID و API_HASH تنظیم نشده‌اند؛ ربات هلپر می‌تواند جداگانه اجرا شود.")
        print("برای اتصال حساب شخصی، این دو مقدار را فقط در فایل .env محیط اجرا تنظیم کنید.")
        return

    # Both containers share this database. Keep this supervisor alive while
    # disabled so /start in the helper can bring the selfbot back.
    await init_db()

    running = {}

    async def run_account(user_id: int, session_string: str):
        logger.info("Starting isolated selfbot runtime for Telegram user %s", user_id)
        await run_selfbot(session_string=session_string)

    while True:
        if not await is_runtime_enabled():
            await asyncio.sleep(2)
            continue

        active_sessions = await login_manager.get_active_sessions()
        for user_id, (old_session, task) in list(running.items()):
            new_session = active_sessions.get(user_id)
            if new_session is None or new_session != old_session:
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass
                running.pop(user_id, None)

        for user_id, session_string in active_sessions.items():
            current = running.get(user_id)
            if current is None:
                running[user_id] = (session_string, asyncio.create_task(run_account(user_id, session_string)))
            elif current[1].done():
                try:
                    current[1].result()
                except Exception:
                    logger.exception("Selfbot runtime failed for Telegram user %s", user_id)
                running[user_id] = (session_string, asyncio.create_task(run_account(user_id, session_string)))

        if not active_sessions and not running:
            logger.info("No authorized Telegram sessions yet; waiting for QR login.")
        await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
