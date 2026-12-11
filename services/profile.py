"""
Profile Service - مدیریت پروفایل و ساعت زنده
"""
import asyncio
import logging
import os
import tempfile
from datetime import datetime

import jdatetime
import pytz
from sqlalchemy import select
from telethon import TelegramClient, functions
from telethon.tl.functions.account import UpdateProfileRequest
from telethon.tl.functions.photos import UploadProfilePhotoRequest

from config.settings import settings
from database.db import AsyncSessionLocal
from database.models import UserSettings

logger = logging.getLogger(__name__)

CLOCK_FORMATS = {
    "time": "time",
    "seconds": "seconds",
    "date": "date",
    "jalali": "jalali",
    "jalali_seconds": "jalali_seconds",
}


class ProfileService:
    def __init__(self, client: TelegramClient):
        self.client = client
        self._clock_task = None
        self._running = False

    async def get_settings(self, user_id: int) -> UserSettings:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            obj = result.scalar_one_or_none()
            if obj is None:
                obj = UserSettings(user_id=user_id)
                session.add(obj)
                await session.commit()
                await session.refresh(obj)
            return obj

    async def save_original_name_bio(self, user_id: int):
        """Create settings if needed and preserve the profile before the clock changes it."""
        me = await self.client.get_me()
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            obj = result.scalar_one_or_none()
            if obj is None:
                obj = UserSettings(user_id=user_id)
                session.add(obj)
                await session.flush()

            if obj.original_first_name is None:
                obj.original_first_name = me.first_name or ""
            if obj.original_bio is None:
                full = await self.client(functions.users.GetFullUserRequest(me))
                obj.original_bio = getattr(full.full_user, "about", "") or ""
            await session.commit()

    @staticmethod
    def _persian_digits(value: str) -> str:
        return value.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

    @classmethod
    def format_clock(cls, now: datetime, format_name: str) -> str:
        if format_name == "seconds":
            value = now.strftime("%H:%M:%S")
        elif format_name == "date":
            value = now.strftime("%Y/%m/%d %H:%M")
        elif format_name == "jalali":
            value = jdatetime.datetime.fromgregorian(datetime=now).strftime("%Y/%m/%d %H:%M")
        elif format_name == "jalali_seconds":
            value = jdatetime.datetime.fromgregorian(datetime=now).strftime("%Y/%m/%d %H:%M:%S")
        else:
            value = now.strftime("%H:%M")
        return cls._persian_digits(value)

    async def set_clock_format(self, user_id: int, format_name: str):
        if format_name not in CLOCK_FORMATS:
            raise ValueError("فرمت ساعت پشتیبانی نمی‌شود")
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            obj = result.scalar_one_or_none()
            if obj is None:
                obj = UserSettings(user_id=user_id)
                session.add(obj)
            obj.clock_format = format_name
            await session.commit()
        return True

    async def get_clock_status(self, user_id: int):
        obj = await self.get_settings(user_id)
        return {
            "enabled": bool(obj.clock_enabled),
            "in_name": bool(obj.clock_in_name),
            "in_bio": bool(obj.clock_in_bio),
            "format": obj.clock_format or "time",
            "timezone": getattr(obj, "timezone", None) or settings.TIMEZONE,
        }

    async def enable_clock(self, user_id: int, in_name: bool = True, in_bio: bool = False):
        if not in_name and not in_bio:
            raise ValueError("ساعت باید حداقل در اسم یا بیو نمایش داده شود")

        me = await self.client.get_me()
        full = await self.client(functions.users.GetFullUserRequest(me))
        current_bio = getattr(full.full_user, "about", "") or ""
        restore = {}

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            obj = result.scalar_one_or_none()
            if obj is None:
                obj = UserSettings(user_id=user_id)
                session.add(obj)

            was_enabled = bool(obj.clock_enabled)
            had_name_clock = bool(obj.clock_in_name)
            had_bio_clock = bool(obj.clock_in_bio)

            # Restore a field when switching the clock away from it.
            if was_enabled and had_name_clock and not in_name:
                if obj.original_first_name is not None:
                    restore["first_name"] = obj.original_first_name
                obj.original_first_name = None
            if was_enabled and had_bio_clock and not in_bio:
                if obj.original_bio is not None:
                    restore["about"] = obj.original_bio
                obj.original_bio = None

            # Snapshot newly enabled fields from their current, unmodified values.
            if in_name and (not was_enabled or not had_name_clock):
                obj.original_first_name = me.first_name or ""
            if in_bio and (not was_enabled or not had_bio_clock):
                obj.original_bio = current_bio

            obj.clock_enabled = True
            obj.clock_in_name = in_name
            obj.clock_in_bio = in_bio
            await session.commit()

        if restore:
            await self.client(UpdateProfileRequest(**restore))
        if self._clock_task is None or self._clock_task.done():
            self._running = True
            self._clock_task = asyncio.create_task(self._clock_loop(user_id))
        await self._apply_clock(user_id)
        return True

    async def resume_clock(self, user_id: int):
        """Resume a previously enabled clock after a process restart."""
        status = await self.get_clock_status(user_id)
        if not status["enabled"]:
            return False
        if self._clock_task is None or self._clock_task.done():
            self._running = True
            self._clock_task = asyncio.create_task(self._clock_loop(user_id))
            await self._apply_clock(user_id)
        return True

    async def pause_runtime(self):
        """Pause the clock worker without changing its saved user preference."""
        self._running = False
        task = self._clock_task
        self._clock_task = None
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def disable_clock(self, user_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            obj = result.scalar_one_or_none()
            restore = {}
            if obj is not None:
                if obj.clock_in_name and obj.original_first_name is not None:
                    restore["first_name"] = obj.original_first_name
                if obj.clock_in_bio and obj.original_bio is not None:
                    restore["about"] = obj.original_bio
                obj.clock_enabled = False
                # A later activation must snapshot the then-current profile again.
                obj.original_first_name = None
                obj.original_bio = None
                await session.commit()

        self._running = False
        task = self._clock_task
        self._clock_task = None
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

        if restore:
            try:
                await self.client(UpdateProfileRequest(**restore))
            except Exception:
                logger.exception("Could not restore profile after disabling clock")
        return True

    async def _apply_clock(self, user_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            obj = result.scalar_one_or_none()
            if obj is None or not obj.clock_enabled:
                return False
            in_name = obj.clock_in_name
            in_bio = obj.clock_in_bio
            base_name = obj.original_first_name or ""
            base_bio = obj.original_bio or ""
            format_name = obj.clock_format or "time"
            timezone_name = getattr(obj, "timezone", None) or settings.TIMEZONE

        try:
            tz = pytz.timezone(timezone_name)
        except Exception:
            logger.warning("Invalid TIMEZONE setting; using UTC")
            tz = pytz.UTC
        now = datetime.now(tz)
        clock_text = self.format_clock(now, format_name)
        kwargs = {}
        if in_name:
            name = f"{base_name} ⏰{clock_text}".strip()
            kwargs["first_name"] = name[:64]
        if in_bio:
            bio = f"{base_bio}\n⏰ {clock_text}".strip() if base_bio else f"⏰ {clock_text}"
            kwargs["about"] = bio[:70]
        if kwargs:
            await self.client(UpdateProfileRequest(**kwargs))
        return True

    async def _clock_loop(self, user_id: int):
        try:
            while self._running:
                try:
                    if not await self._apply_clock(user_id):
                        return
                    status = await self.get_clock_status(user_id)
                    delay = 30 if status["format"] in {"seconds", "jalali_seconds"} else 60
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.exception("Clock update failed; retrying on next interval")
                    delay = 60
                await asyncio.sleep(delay)
        except asyncio.CancelledError:
            raise
        finally:
            self._running = False
            if self._clock_task is asyncio.current_task():
                self._clock_task = None

    async def set_name(self, first_name: str, last_name: str = None):
        first_name = first_name.strip()
        if not first_name:
            raise ValueError("اسم نمی‌تواند خالی باشد")
        me = await self.client.get_me()
        update_clock = False
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == me.id)
            )
            obj = result.scalar_one_or_none()
            if obj and obj.clock_enabled and obj.clock_in_name:
                obj.original_first_name = first_name[:64]
                await session.commit()
                update_clock = True
        if update_clock:
            await self._apply_clock(me.id)
            return True
        kwargs = {"first_name": first_name[:64]}
        if last_name is not None:
            kwargs["last_name"] = last_name[:64]
        await self.client(UpdateProfileRequest(**kwargs))
        return True

    async def set_bio(self, about: str):
        about = about.strip()
        me = await self.client.get_me()
        update_clock = False
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == me.id)
            )
            obj = result.scalar_one_or_none()
            if obj and obj.clock_enabled and obj.clock_in_bio:
                obj.original_bio = about[:70]
                await session.commit()
                update_clock = True
        if update_clock:
            await self._apply_clock(me.id)
            return True
        await self.client(UpdateProfileRequest(about=about[:70]))
        return True

    async def set_profile_photo(self, file_path: str):
        if not file_path or not os.path.isfile(file_path):
            raise ValueError("فایل تصویر پیدا نشد")
        file = await self.client.upload_file(file_path)
        await self.client(UploadProfilePhotoRequest(file=file))
        return True

    async def copy_profile(self, target):
        """Copy public profile fields and optionally the current profile photo."""
        user = await self.client.get_entity(target)
        full = await self.client(functions.users.GetFullUserRequest(user))
        first = (user.first_name or "")[:64]
        last = (user.last_name or "")[:64]
        about = (getattr(full.full_user, "about", "") or "")[:70]
        me = await self.client.get_me()

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == me.id)
            )
            obj = result.scalar_one_or_none()
            if obj and obj.clock_enabled:
                obj.original_first_name = first
                obj.original_bio = about
                await session.commit()

        await self.client(UpdateProfileRequest(first_name=first, last_name=last, about=about))
        photo_path = None
        try:
            photos = await self.client.get_profile_photos(user, limit=1)
            if photos:
                with tempfile.NamedTemporaryFile(prefix="selfix-profile-", suffix=".jpg", delete=False) as tmp:
                    photo_path = tmp.name
                downloaded = await self.client.download_media(photos[0], file=photo_path)
                if downloaded:
                    upload = await self.client.upload_file(downloaded)
                    await self.client(UploadProfilePhotoRequest(file=upload))
        except Exception:
            logger.warning("Copy profile photo failed", exc_info=True)
        finally:
            if photo_path and os.path.exists(photo_path):
                try:
                    os.remove(photo_path)
                except OSError:
                    logger.warning("Could not remove temporary profile image: %s", photo_path)
        if self._running:
            await self._apply_clock(me.id)
        return True
