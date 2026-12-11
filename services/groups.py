"""
Groups & Channels Service - ضد اسپم، عضویت اجباری، فیلتر کلمات، تگ ادمین‌ها
"""
import logging
import re
import time
from collections import defaultdict, deque
from telethon import TelegramClient, functions, types
from sqlalchemy import select, delete, and_, or_
from database.db import AsyncSessionLocal
from database.models import GroupSettings, GroupAntiSpamConfig, FilteredWord

logger = logging.getLogger(__name__)


class GroupsService:
    def __init__(self, client: TelegramClient):
        self.client = client
        self.spam_tracker = defaultdict(lambda: deque(maxlen=50))
        self.spam_limits = {}

    @staticmethod
    def normalize_anti_spam_limits(max_messages: int = 5, window_seconds: int = 6):
        """Keep configured rate limits inside safe operational bounds."""
        return (
            max(2, min(int(max_messages), 20)),
            max(2, min(int(window_seconds), 60)),
        )

    async def set_anti_spam(
        self, user_id: int, chat_id: int, enabled: bool,
        max_messages: int = 5, window_seconds: int = 6
    ):
        count, window = self.normalize_anti_spam_limits(max_messages, window_seconds)
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(GroupSettings).where(
                    and_(GroupSettings.user_id == user_id, GroupSettings.chat_id == chat_id)
                )
            )
            group = result.scalar_one_or_none()
            if not group:
                group = GroupSettings(user_id=user_id, chat_id=chat_id)
                session.add(group)
            group.anti_spam = enabled

            config_result = await session.execute(
                select(GroupAntiSpamConfig).where(
                    and_(
                        GroupAntiSpamConfig.user_id == user_id,
                        GroupAntiSpamConfig.chat_id == chat_id,
                    )
                )
            )
            config = config_result.scalar_one_or_none()
            if config is None:
                config = GroupAntiSpamConfig(
                    user_id=user_id,
                    chat_id=chat_id,
                    max_messages=count,
                    window_seconds=window,
                )
                session.add(config)
            else:
                config.max_messages = count
                config.window_seconds = window
            await session.commit()

        key = (user_id, chat_id)
        if enabled:
            self.spam_limits[key] = (count, window)
        else:
            self.spam_limits.pop(key, None)
            for tracker_key in [item for item in self.spam_tracker if item[0] == chat_id]:
                self.spam_tracker.pop(tracker_key, None)
        return True

    async def check_anti_spam(self, event, me_id: int) -> bool:
        if not event.is_group or event.out or not event.sender_id or event.sender_id == me_id:
            return False

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(GroupSettings).where(
                    and_(GroupSettings.user_id == me_id, GroupSettings.chat_id == event.chat_id)
                )
            )
            group_settings = result.scalar_one_or_none()
            if not group_settings or not group_settings.anti_spam:
                return False

            config_result = await session.execute(
                select(GroupAntiSpamConfig).where(
                    and_(
                        GroupAntiSpamConfig.user_id == me_id,
                        GroupAntiSpamConfig.chat_id == event.chat_id,
                    )
                )
            )
            config = config_result.scalar_one_or_none()

        limits = self.normalize_anti_spam_limits(
            config.max_messages if config else 5,
            config.window_seconds if config else 6,
        )
        self.spam_limits[(me_id, event.chat_id)] = limits
        limit, window = limits
        now = time.monotonic()
        key = (event.chat_id, event.sender_id)
        timestamps = self.spam_tracker[key]
        while timestamps and now - timestamps[0] > window:
            timestamps.popleft()
        timestamps.append(now)

        if len(timestamps) <= limit:
            if len(self.spam_tracker) > 5000:
                cutoff = now - window
                stale = [
                    tracker_key for tracker_key, values in self.spam_tracker.items()
                    if not values or values[-1] < cutoff
                ]
                for stale_key in stale[:1000]:
                    self.spam_tracker.pop(stale_key, None)
            return False

        try:
            await event.delete()
        except Exception:
            logger.debug("Could not delete burst message in chat %s", event.chat_id, exc_info=True)
        return True

    async def set_force_join(self, user_id: int, chat_id: int, enabled: bool, channel: str = None):
        normalized_channel = self.normalize_force_join_channel(channel) if enabled else None
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(GroupSettings).where(
                    and_(GroupSettings.user_id == user_id, GroupSettings.chat_id == chat_id)
                )
            )
            group = result.scalar_one_or_none()
            if not group:
                group = GroupSettings(user_id=user_id, chat_id=chat_id)
                session.add(group)
            group.force_join = enabled
            if enabled:
                group.force_join_channel = normalized_channel
            await session.commit()
        return True

    @staticmethod
    def normalize_force_join_channel(channel: str) -> str:
        """Normalize a public channel username for membership checks."""
        value = (channel or "").strip()
        if value.startswith("https://t.me/"):
            value = value[len("https://t.me/"):]
        if value.startswith("@"):
            value = value[1:]
        value = value.strip("/")
        if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", value):
            raise ValueError("یوزرنیم کانال عمومی معتبر نیست")
        return value

    async def check_force_join(self, event, user_id: int) -> bool:
        """Return True only when a configured user is confirmed not to be a member.

        Telegram lookup failures are fail-open: transient API errors must not
        silently delete ordinary messages.
        """
        if not event.is_group or event.out or not event.sender_id or event.sender_id == user_id:
            return False
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(GroupSettings).where(
                    and_(GroupSettings.user_id == user_id, GroupSettings.chat_id == event.chat_id)
                )
            )
            config = result.scalar_one_or_none()
            if not config or not config.force_join or not config.force_join_channel:
                return False
            channel = config.force_join_channel
        try:
            entity = await self.client.get_entity("@" + self.normalize_force_join_channel(channel))
            await self.client.get_permissions(entity, event.sender_id)
            return False
        except Exception as exc:
            from telethon.errors import UserNotParticipantError
            if isinstance(exc, UserNotParticipantError):
                return True
            logger.warning("Force-join membership lookup failed; allowing message: %s", exc)
            return False

    async def set_word_filter(self, user_id: int, chat_id: int, enabled: bool):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(GroupSettings).where(
                    and_(GroupSettings.user_id == user_id, GroupSettings.chat_id == chat_id)
                )
            )
            group = result.scalar_one_or_none()
            if not group:
                group = GroupSettings(user_id=user_id, chat_id=chat_id)
                session.add(group)
            group.word_filter = enabled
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
            filtered_word = FilteredWord(user_id=user_id, word=word, chat_id=chat_id)
            session.add(filtered_word)
            await session.commit()
            return filtered_word.id

    async def list_filtered_words(self, user_id: int, chat_id: int = None):
        async with AsyncSessionLocal() as session:
            query = select(FilteredWord).where(FilteredWord.user_id == user_id)
            if chat_id is not None:
                query = query.where(FilteredWord.chat_id == chat_id)
            result = await session.execute(query)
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
            query = delete(FilteredWord).where(FilteredWord.user_id == user_id)
            if chat_id is not None:
                query = query.where(FilteredWord.chat_id == chat_id)
            await session.execute(query)
            await session.commit()
        return True

    async def check_filtered_word(self, event, me_id: int) -> bool:
        if not event.raw_text or event.sender_id == me_id or not event.is_group:
            return False
        text = event.raw_text.casefold()
        async with AsyncSessionLocal() as session:
            settings_result = await session.execute(
                select(GroupSettings).where(
                    and_(GroupSettings.user_id == me_id, GroupSettings.chat_id == event.chat_id)
                )
            )
            group_settings = settings_result.scalar_one_or_none()
            if not group_settings or not group_settings.word_filter:
                return False
            result = await session.execute(
                select(FilteredWord).where(
                    FilteredWord.user_id == me_id,
                    or_(
                        FilteredWord.chat_id.is_(None),
                        FilteredWord.chat_id == event.chat_id,
                    ),
                )
            )
            words = result.scalars().all()
        return any(item.word and item.word.casefold() in text for item in words)
        return False

    async def tag_admins(self, chat_id: int) -> str:
        try:
            participants = await self.client.get_participants(
                chat_id, filter=types.ChannelParticipantsAdmins
            )
            tags = []
            for participant in participants:
                if participant.bot:
                    continue
                name = participant.first_name or "Admin"
                tags.append(f"[{name}](tg://user?id={participant.id})")
            if not tags:
                return "ادمینی پیدا نشد."
            return "🏷 **ادمین‌ها:**\n" + " ".join(tags)
        except Exception:
            logger.exception("Tag admins failed")
            return "❌ دریافت فهرست ادمین‌ها ممکن نشد."
