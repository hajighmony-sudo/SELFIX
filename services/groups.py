"""
Groups & Channels Service - ضد اسپم، عضویت اجباری، فیلتر کلمات، تگ ادمین‌ها
"""
import logging
import re
import time
from collections import defaultdict, deque
from telethon import TelegramClient, functions, types
from sqlalchemy import select, delete, and_
from database.db import AsyncSessionLocal
from database.models import GroupSettings, FilteredWord

logger = logging.getLogger(__name__)


class GroupsService:
    def __init__(self, client: TelegramClient):
        self.client = client
        self.spam_tracker = defaultdict(lambda: deque(maxlen=50))
        self.spam_limits = {}

    async def set_anti_spam(
        self, user_id: int, chat_id: int, enabled: bool,
        max_messages: int = 5, window_seconds: int = 6
    ):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(GroupSettings).where(
                    and_(GroupSettings.user_id == user_id, GroupSettings.chat_id == chat_id)
                )
            )
            g = result.scalar_one_or_none()
            if not g:
                g = GroupSettings(user_id=user_id, chat_id=chat_id)
                session.add(g)
            g.anti_spam = enabled
            await session.commit()
        if enabled:
            self.spam_limits[chat_id] = (
                max(2, min(int(max_messages), 20)),
                max(2, min(int(window_seconds), 60)),
            )
        else:
            self.spam_limits.pop(chat_id, None)
            for key in [key for key in self.spam_tracker if key[0] == chat_id]:
                self.spam_tracker.pop(key, None)
        return True

    async def check_anti_spam(self, event, me_id: int) -> bool:
        if not event.is_group or event.out or not event.sender_id or event.sender_id == me_id:
            return False
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(GroupSettings).where(
                and_(GroupSettings.user_id == me_id, GroupSettings.chat_id == event.chat_id)
            ))
            group_settings = result.scalar_one_or_none()
            if not group_settings or not group_settings.anti_spam:
                return False

        limit, window = self.spam_limits.get(event.chat_id, (5, 6))
        now = time.monotonic()
        key = (event.chat_id, event.sender_id)
        timestamps = self.spam_tracker[key]
        while timestamps and now - timestamps[0] > window:
            timestamps.popleft()
        timestamps.append(now)

        if len(timestamps) <= limit:
            if len(self.spam_tracker) > 5000:
                cutoff = now - window
                stale = [k for k, values in self.spam_tracker.items() if not values or values[-1] < cutoff]
                for stale_key in stale[:1000]:
                    self.spam_tracker.pop(stale_key, None)
            return False

        try:
            await event.delete()
        except Exception:
            logger.debug("Could not delete burst message in chat %s", event.chat_id, exc_info=True)
        return True

    async def set_force_join(self, user_id: int, chat_id: int, enabled: bool, channel: str = None):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(GroupSettings).where(
                    and_(GroupSettings.user_id == user_id, GroupSettings.chat_id == chat_id)
                )
            )
            g = result.scalar_one_or_none()
            if not g:
                g = GroupSettings(user_id=user_id, chat_id=chat_id)
                session.add(g)
            g.force_join = enabled
            if channel:
                g.force_join_channel = channel.lstrip("@")
            await session.commit()
        return True

    async def set_word_filter(self, user_id: int, chat_id: int, enabled: bool):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(GroupSettings).where(
                    and_(GroupSettings.user_id == user_id, GroupSettings.chat_id == chat_id)
                )
            )
            g = result.scalar_one_or_none()
            if not g:
                g = GroupSettings(user_id=user_id, chat_id=chat_id)
                session.add(g)
            g.word_filter = enabled
            await session.commit()
        return True

    async def add_filtered_word(self, user_id: int, word: str, chat_id: int = None):
        word = (word or "").strip().casefold()
        if not word or len(word) > 100:
            raise ValueError("کلمه فیلتر باید بین ۱ تا ۱۰۰ نویسه باشد")
        async with AsyncSessionLocal() as session:
            query = select(FilteredWord).where(
                FilteredWord.user_id == user_id,
                FilteredWord.word == word,
                FilteredWord.chat_id == chat_id,
            )
            result = await session.execute(query)
            existing = result.scalar_one_or_none()
            if existing:
                return existing.id
            fw = FilteredWord(user_id=user_id, word=word, chat_id=chat_id)
            session.add(fw)
            await session.commit()
            return fw.id

    async def list_filtered_words(self, user_id: int, chat_id: int = None):
        async with AsyncSessionLocal() as session:
            q = select(FilteredWord).where(FilteredWord.user_id == user_id)
            if chat_id is not None:
                q = q.where(FilteredWord.chat_id == chat_id)
            result = await session.execute(q)
            return result.scalars().all()

    async def remove_filtered_word(self, user_id: int, word_id: int, chat_id: int = None):
        async with AsyncSessionLocal() as session:
            conditions = [FilteredWord.id == word_id, FilteredWord.user_id == user_id]
            if chat_id is not None:
                conditions.append(FilteredWord.chat_id == chat_id)
            await session.execute(delete(FilteredWord).where(and_(*conditions)))
            await session.commit()
        return True

    async def clear_filtered_words(self, user_id: int, chat_id: int = None):
        async with AsyncSessionLocal() as session:
            q = delete(FilteredWord).where(FilteredWord.user_id == user_id)
            if chat_id is not None:
                q = q.where(FilteredWord.chat_id == chat_id)
            await session.execute(q)
            await session.commit()
        return True

    async def check_filtered_word(self, event, me_id: int) -> bool:
        if not event.raw_text or event.sender_id == me_id or not event.is_group:
            return False
        text = event.raw_text.casefold()
        async with AsyncSessionLocal() as session:
            settings_result = await session.execute(select(GroupSettings).where(
                and_(GroupSettings.user_id == me_id, GroupSettings.chat_id == event.chat_id)
            ))
            group_settings = settings_result.scalar_one_or_none()
            if not group_settings or not group_settings.word_filter:
                return False
            result = await session.execute(
                select(FilteredWord).where(FilteredWord.user_id == me_id)
            )
            words = result.scalars().all()
        for w in words:
            if w.chat_id and w.chat_id != event.chat_id:
                continue
            if w.word and w.word.casefold() in text:
                return True
        return False

    async def tag_admins(self, chat_id: int) -> str:
        try:
            participants = await self.client.get_participants(chat_id, filter=types.ChannelParticipantsAdmins)
            tags = []
            for p in participants:
                if p.bot:
                    continue
                name = p.first_name or "Admin"
                tags.append(f"[{name}](tg://user?id={p.id})")
            if not tags:
                return "ادمینی پیدا نشد."
            return "🏷 **ادمین‌ها:**\n" + " ".join(tags)
        except Exception as e:
            logger.error(f"Tag admins error: {e}")
            return f"❌ خطا: {e}"
