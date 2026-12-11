#!/usr/bin/env python3
"""اجرای سلف‌بات"""
import asyncio
import logging
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.db import init_db
from selfbot.client import run_selfbot
from helper.login import login_manager
from config.settings import settings

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(message)s"
)


async def main():
    # The helper and selfbot are separate processes. Ensure the shared schema
    # exists even when the selfbot is started before the helper bot.
    await init_db()

    session_string = await login_manager.get_session(settings.OWNER_ID)
    if session_string:
        print("✅ سشن پیدا شد، در حال اتصال...")
        await run_selfbot(session_string=session_string)
    else:
        print("❌ سشن فعالی پیدا نشد.")
        print("۱. اول ربات هلپر رو اجرا کن: python run_helper.py")
        print("۲. داخل ربات هلپر دستور /login رو بزن و لاگین کن")
        print("۳. بعد این فایل رو دوباره اجرا کن")


if __name__ == "__main__":
    asyncio.run(main())
