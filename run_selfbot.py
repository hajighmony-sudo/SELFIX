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

    while True:
        if not await is_runtime_enabled():
            await asyncio.sleep(2)
            continue

        session_string = await login_manager.get_session(settings.OWNER_ID)
        if not session_string:
            print("❌ سشن فعالی پیدا نشد.")
            print("۱. اول ربات هلپر رو اجرا کن: python run_helper.py")
            print("۲. داخل ربات هلپر دستور /login رو بزن و لاگین کن")
            return

        try:
            print("✅ سشن پیدا شد، در حال اتصال...")
            await run_selfbot(session_string=session_string)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Selfbot stopped unexpectedly")
        if await is_runtime_enabled():
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
