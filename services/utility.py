"""Utility commands: world time, persistent reminders, QR and diagnostics."""
import asyncio
import io
import logging
import random
import re
import resource
from datetime import datetime, timedelta

import jdatetime
import pytz
import qrcode
from sqlalchemy import select
from telethon import TelegramClient

from database.db import AsyncSessionLocal
from database.models import UtilityTimer

logger = logging.getLogger(__name__)
_DURATION_PART = re.compile(r"(\d+)([smhd])", re.I)
_DURATION_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
_PERSIAN_DURATION_UNITS = {"ثانیه": "s", "دقیقه": "m", "ساعت": "h", "روز": "d"}


def parse_duration(value: str) -> int:
    raw = (value or "").strip().lower().translate(_PERSIAN_DIGITS)
    for fa_unit, short_unit in _PERSIAN_DURATION_UNITS.items():
        raw = raw.replace(fa_unit, short_unit)
    parts = list(_DURATION_PART.finditer(raw))
    if not parts or "".join(match.group(0) for match in parts) != raw:
        raise ValueError("زمان را مانند 30s، 15m، 2h یا ۱ساعت۳۰دقیقه وارد کن.")
    seconds = sum(int(match.group(1)) * _DURATION_UNITS[match.group(2).lower()] for match in parts)
    if seconds < 5 or seconds > 30 * 86400:
        raise ValueError("مدت تایمر باید بین ۵ ثانیه تا ۳۰ روز باشد.")
    return seconds


class UtilityService:
    def __init__(self, client: TelegramClient):
        self.client = client
        self._timer_worker_running = False

    @staticmethod
    def remaining_text(due_at: datetime) -> str:
        remaining = max(0, int((due_at - datetime.utcnow()).total_seconds()))
        days, remaining = divmod(remaining, 86400)
        hours, remaining = divmod(remaining, 3600)
        minutes, seconds = divmod(remaining, 60)
        parts = []
        if days: parts.append(f"{days} روز")
        if hours: parts.append(f"{hours} ساعت")
        if minutes: parts.append(f"{minutes} دقیقه")
        if seconds or not parts: parts.append(f"{seconds} ثانیه")
        return " و ".join(parts)

    async def jalali_date(self, event):
        await event.edit("📅 تاریخ شمسی امروز: " + jdatetime.datetime.now().strftime("%Y/%m/%d"))

    async def world_time(self, event, timezone_name: str):
        try:
            zone = pytz.timezone(timezone_name)
        except pytz.UnknownTimeZoneError:
            return await event.edit("❌ منطقه زمانی معتبر نیست. نمونه: .time Europe/Paris")
        now = datetime.now(pytz.utc).astimezone(zone)
        await event.edit(
            f"🕒 {timezone_name}\nتاریخ: {now.strftime('%Y-%m-%d')}\n"
            f"ساعت: {now.strftime('%H:%M:%S')}\nاختلاف با UTC: {now.strftime('%z')}"
        )

    async def random_number(self, event, minimum: str, maximum: str):
        low, high = int(minimum), int(maximum)
        if low > high:
            return await event.edit("❌ عدد اول باید کوچک‌تر یا مساوی عدد دوم باشد.")
        if high - low > 10**12:
            return await event.edit("❌ بازه بیش از حد بزرگ است.")
        await event.edit(f"🎲 عدد تصادفی: {random.SystemRandom().randint(low, high)}")

    async def memory_usage(self, event):
        try:
            rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            mib = rss / (1024 if __import__("sys").platform == "darwin" else 1024 * 1024)
            await event.edit(f"🧠 بیشترین حافظه مصرف‌شده فرایند: {mib:.1f} MiB")
        except Exception:
            logger.exception("Could not read process memory usage")
            await event.edit("❌ اطلاعات حافظه در این سیستم‌عامل در دسترس نیست.")

    async def create_qr(self, event, value: str):
        if not value or len(value) > 1800:
            return await event.edit("❌ متن QR باید بین ۱ تا ۱۸۰۰ نویسه باشد.")
        try:
            image = qrcode.make(value)
            output = io.BytesIO()
            output.name = "selfix-qr.png"
            image.save(output, format="PNG")
            output.seek(0)
            await self.client.send_file(event.chat_id, output, caption="QR ساخته شد.")
            await event.delete()
        except Exception:
            logger.exception("QR generation failed")
            await event.edit("❌ ساخت QR ناموفق بود.")

    async def create_timer(self, user_id: int, chat_id: int, name: str, seconds: int):
        name = (name or "").strip()
        if not name or len(name) > 80:
            raise ValueError("نام تایمر باید بین ۱ تا ۸۰ نویسه باشد.")
        due_at = datetime.utcnow() + timedelta(seconds=seconds)
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UtilityTimer).where(
                UtilityTimer.user_id == user_id, UtilityTimer.name == name
            ))
            if result.scalar_one_or_none():
                raise ValueError("این نام قبلاً استفاده شده؛ نام دیگری انتخاب کن.")
            timer = UtilityTimer(user_id=user_id, chat_id=chat_id, name=name, due_at=due_at)
            session.add(timer)
            await session.commit()
            await session.refresh(timer)
            return timer

    async def list_timers(self, user_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UtilityTimer).where(
                UtilityTimer.user_id == user_id
            ).order_by(UtilityTimer.due_at.asc()))
            return list(result.scalars().all())

    async def delete_timer(self, user_id: int, name: str) -> bool:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UtilityTimer).where(
                UtilityTimer.user_id == user_id, UtilityTimer.name == name
            ))
            timer = result.scalar_one_or_none()
            if timer is None:
                return False
            await session.delete(timer)
            await session.commit()
            return True

    async def clear_timers(self, user_id: int) -> int:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UtilityTimer).where(
                UtilityTimer.user_id == user_id
            ))
            items = list(result.scalars().all())
            for item in items:
                await session.delete(item)
            await session.commit()
            return len(items)

    async def run_timer_worker(self):
        if self._timer_worker_running:
            return
        self._timer_worker_running = True
        try:
            while True:
                now = datetime.utcnow()
                async with AsyncSessionLocal() as session:
                    result = await session.execute(select(UtilityTimer).where(
                        UtilityTimer.due_at <= now
                    ))
                    due = list(result.scalars().all())
                    for item in due:
                        try:
                            await self.client.send_message(
                                item.chat_id, f"⏰ تایمر «{item.name}» به پایان رسید."
                            )
                            await session.delete(item)
                        except Exception:
                            logger.exception("Could not deliver timer %s", item.name)
                            item.due_at = now + timedelta(minutes=1)
                    if due:
                        await session.commit()
                await asyncio.sleep(2)
        except asyncio.CancelledError:
            raise
        finally:
            self._timer_worker_running = False
