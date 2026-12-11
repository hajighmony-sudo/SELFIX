"""
Profile Service - ساعت زنده، تغییر پروفایل، کپی پروفایل
"""
import asyncio
from datetime import datetime
import pytz
from telethon import TelegramClient, functions, types
from telethon.tl.functions.account import UpdateProfileRequest, UpdateUsernameRequest
from telethon.tl.functions.photos import UploadProfilePhotoRequest, DeletePhotosRequest
from telethon.tl.types import InputPhoto
from sqlalchemy import select
from database.db import AsyncSessionLocal
from database.models import UserSettings
from config.settings import settings
import logging

logger = logging.getLogger(__name__)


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
            settings_obj = result.scalar_one_or_none()
            if not settings_obj:
                settings_obj = UserSettings(user_id=user_id)
                session.add(settings_obj)
                await session.commit()
                await session.refresh(settings_obj)
            return settings_obj

    async def save_original_name_bio(self, user_id: int):
        """ذخیره اسم و بیو اصلی قبل از فعال‌سازی ساعت"""
        me = await self.client.get_me()
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            s = result.scalar_one_or_none()
            if s:
                if not s.original_first_name:
                    s.original_first_name = me.first_name or ""
                if s.original_bio is None:
                    full = await self.client(functions.users.GetFullUserRequest(me))
                    s.original_bio = getattr(full.full_user, "about", "") or ""
                await session.commit()

    async def enable_clock(self, user_id: int, in_name: bool = True, in_bio: bool = False):
        await self.save_original_name_bio(user_id)
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            s = result.scalar_one_or_none()
            if not s:
                s = UserSettings(user_id=user_id)
                session.add(s)
            s.clock_enabled = True
            s.clock_in_name = in_name
            s.clock_in_bio = in_bio
            await session.commit()
        if not self._running:
            self._running = True
            self._clock_task = asyncio.create_task(self._clock_loop(user_id))
        return True

    async def disable_clock(self, user_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            s = result.scalar_one_or_none()
            if s:
                s.clock_enabled = False
                await session.commit()
                # restore original
                try:
                    kwargs = {}
                    if s.original_first_name is not None:
                        kwargs["first_name"] = s.original_first_name
                    if s.original_bio is not None:
                        kwargs["about"] = s.original_bio
                    if kwargs:
                        await self.client(UpdateProfileRequest(**kwargs))
                except Exception as e:
                    logger.error(f"Restore profile error: {e}")
        self._running = False
        if self._clock_task:
            self._clock_task.cancel()
            self._clock_task = None
        return True

    async def _clock_loop(self, user_id: int):
        tz = pytz.timezone(settings.TIMEZONE)
        while self._running:
            try:
                async with AsyncSessionLocal() as session:
                    result = await session.execute(
                        select(UserSettings).where(UserSettings.user_id == user_id)
                    )
                    s = result.scalar_one_or_none()
                    if not s or not s.clock_enabled:
                        break
                    now = datetime.now(tz).strftime(s.clock_format or "%H:%M")
                    first_name = s.original_first_name or ""
                    bio = s.original_bio or ""
                    if s.clock_in_name:
                        first_name = f"{first_name} ⏰{now}".strip()
                    if s.clock_in_bio:
                        bio = f"{bio}\n⏰ {now}".strip() if bio else f"⏰ {now}"
                    await self.client(UpdateProfileRequest(
                        first_name=first_name[:64] if first_name else None,
                        about=bio[:70] if bio else None
                    ))
            except Exception as e:
                logger.error(f"Clock update error: {e}")
            await asyncio.sleep(60)

    async def set_name(self, first_name: str, last_name: str = ""):
        await self.client(UpdateProfileRequest(
            first_name=first_name[:64],
            last_name=last_name[:64] if last_name else ""
        ))
        return True

    async def set_bio(self, about: str):
        await self.client(UpdateProfileRequest(about=about[:70]))
        return True

    async def set_profile_photo(self, file_path: str):
        file = await self.client.upload_file(file_path)
        await self.client(UploadProfilePhotoRequest(file=file))
        return True

    async def copy_profile(self, target):
        """کپی پروفایل یک نفر (اسم، بیو، عکس)"""
        user = await self.client.get_entity(target)
        full = await self.client(functions.users.GetFullUserRequest(user))
        first = user.first_name or ""
        last = user.last_name or ""
        about = getattr(full.full_user, "about", "") or ""
        await self.client(UpdateProfileRequest(
            first_name=first[:64],
            last_name=last[:64],
            about=about[:70]
        ))
        # copy photo if available
        try:
            photos = await self.client.get_profile_photos(user, limit=1)
            if photos:
                photo = photos[0]
                # download and re-upload
                path = await self.client.download_media(photo, file="temp_profile.jpg")
                if path:
                    file = await self.client.upload_file(path)
                    await self.client(UploadProfilePhotoRequest(file=file))
                    import os
                    os.remove(path)
        except Exception as e:
            logger.warning(f"Copy photo failed: {e}")
        return True
