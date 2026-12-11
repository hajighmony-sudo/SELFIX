"""
Security Service - نگهبان چت، قفل‌ها، بلاک، سکوت، فضول‌ها
"""
import asyncio
import logging
import re
from telethon import TelegramClient, events, functions, types
from telethon.tl.functions.contacts import BlockRequest, UnblockRequest
from sqlalchemy import select, delete
from database.db import AsyncSessionLocal
from database.models import ChatGuard, LockSettings, SilenceList, SpyList, ContactLabel, LoginAlertSettings

logger = logging.getLogger(__name__)


class SecurityService:
    def __init__(self, client: TelegramClient):
        self.client = client
        self._message_cache = {}  # for deleted message recovery

    async def set_login_alerts(self, user_id: int, enabled: bool):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(LoginAlertSettings).where(LoginAlertSettings.user_id == user_id)
            )
            setting = result.scalar_one_or_none()
            if setting is None:
                setting = LoginAlertSettings(user_id=user_id, enabled=enabled)
                session.add(setting)
            else:
                setting.enabled = enabled
            await session.commit()
        return True

    async def login_alerts_enabled(self, user_id: int) -> bool:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(LoginAlertSettings).where(LoginAlertSettings.user_id == user_id)
            )
            setting = result.scalar_one_or_none()
            return True if setting is None else bool(setting.enabled)

    # ---------- Chat Guard ----------
    async def set_guard(self, user_id: int, enabled: bool):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ChatGuard).where(ChatGuard.user_id == user_id))
            g = result.scalar_one_or_none()
            if not g:
                g = ChatGuard(user_id=user_id)
                session.add(g)
            g.enabled = enabled
            await session.commit()

    async def cache_message(self, event):
        """Cache message content only while the owner has enabled chat guard."""
        try:
            me = await self.client.get_me()
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(ChatGuard).where(ChatGuard.user_id == me.id)
                )
                guard = result.scalar_one_or_none()
                if not guard or not guard.enabled:
                    return
            key = (event.chat_id, event.id)
            self._message_cache[key] = {
                "text": event.raw_text,
                "sender_id": event.sender_id,
                "date": event.date,
                "media": bool(event.media),
            }
            # limit cache size
            if len(self._message_cache) > 5000:
                oldest = list(self._message_cache.keys())[:1000]
                for k in oldest:
                    del self._message_cache[k]
        except Exception:
            pass

    async def handle_deleted(self, event):
        me = await self.client.get_me()
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ChatGuard).where(ChatGuard.user_id == me.id))
            g = result.scalar_one_or_none()
            if not g or not g.enabled or not g.log_deleted:
                return
        for msg_id in event.deleted_ids:
            key = (event.chat_id, msg_id)
            cached = self._message_cache.get(key)
            if cached:
                text = cached.get("text") or "[media/empty]"
                await self.client.send_message(
                    "me",
                    f"🛡 پیام حذف شده\n\nChat: {event.chat_id}\nFrom: {cached.get('sender_id')}\n\n{text[:3500]}",
                    parse_mode=None,
                )

    async def handle_edited(self, event):
        me = await self.client.get_me()
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ChatGuard).where(ChatGuard.user_id == me.id))
            g = result.scalar_one_or_none()
            if not g or not g.enabled or not g.log_edited:
                return
        key = (event.chat_id, event.id)
        cached = self._message_cache.get(key)
        old_text = cached.get("text") if cached else "?"
        new_text = event.raw_text or ""
        await self.client.send_message(
            "me",
            f"🛡 پیام ویرایش شده\n\nChat: {event.chat_id}\n\nقبل:\n{(old_text or '')[:1700]}\n\nبعد:\n{(new_text or '')[:1700]}",
            parse_mode=None,
        )
        await self.cache_message(event)

    # ---------- Locks ----------
    async def set_lock(self, user_id: int, chat_id: int, lock_type: str, enabled: bool):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(LockSettings).where(LockSettings.user_id == user_id, LockSettings.chat_id == chat_id)
            )
            lock = result.scalar_one_or_none()
            if not lock:
                lock = LockSettings(user_id=user_id, chat_id=chat_id)
                session.add(lock)
            attr = f"lock_{lock_type}"
            if hasattr(lock, attr):
                setattr(lock, attr, enabled)
            await session.commit()

    async def check_locks(self, event):
        if event.out:
            return False
        me = await self.client.get_me()
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(LockSettings).where(
                    LockSettings.user_id == me.id,
                    LockSettings.chat_id == event.chat_id
                )
            )
            lock = result.scalar_one_or_none()
            if not lock:
                return False
            text = event.raw_text or ""
            if lock.lock_pv and event.is_private:
                await event.delete()
                return True
            if lock.lock_link and re.search(r"(?:https?://|www\\.|t\\.me/|telegram\\.me/)", text, re.I):
                await event.delete()
                return True
            if lock.lock_username and "@" in text:
                await event.delete()
                return True
            if lock.lock_photo and event.photo:
                await event.delete()
                return True
            if lock.lock_sticker and event.sticker:
                await event.delete()
                return True
            if lock.lock_gif and event.gif:
                await event.delete()
                return True
            if lock.lock_forward and event.fwd_from:
                await event.delete()
                return True
            if lock.lock_reply and event.is_reply:
                await event.delete()
                return True
        return False

    # ---------- Block / Unblock ----------
    async def block_user(self, user):
        await self.client(BlockRequest(id=user))
        return True

    async def unblock_user(self, user):
        await self.client(UnblockRequest(id=user))
        return True

    # ---------- Silence ----------
    async def add_silence(self, user_id: int, target_id: int, target_name: str = None):
        async with AsyncSessionLocal() as session:
            s = SilenceList(user_id=user_id, target_id=target_id, target_name=target_name)
            session.add(s)
            await session.commit()

    async def remove_silence(self, user_id: int, target_id: int):
        async with AsyncSessionLocal() as session:
            await session.execute(
                delete(SilenceList).where(SilenceList.user_id == user_id, SilenceList.target_id == target_id)
            )
            await session.commit()

    async def list_silence(self, user_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(SilenceList).where(SilenceList.user_id == user_id))
            return result.scalars().all()

    async def clear_silence(self, user_id: int):
        async with AsyncSessionLocal() as session:
            await session.execute(delete(SilenceList).where(SilenceList.user_id == user_id))
            await session.commit()

    async def handle_silence(self, event):
        if event.out:
            return False
        me = await self.client.get_me()
        silences = await self.list_silence(me.id)
        target_ids = {s.target_id for s in silences}
        if event.sender_id in target_ids:
            try:
                await event.delete()
            except Exception:
                logger.debug("Could not delete message from silenced sender", exc_info=True)
            return True
        return False

    @staticmethod
    def normalize_contact_label(label: str) -> str:
        aliases = {'دوست': 'friend', 'friend': 'friend', 'دشمن': 'enemy', 'enemy': 'enemy'}
        value = (label or '').strip().casefold()
        if value not in aliases: raise ValueError('نوع مخاطب باید دوست یا دشمن باشد')
        return aliases[value]

    async def set_contact_label(self, user_id: int, target_id: int, target_name: str, label: str):
        label = self.normalize_contact_label(label)
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ContactLabel).where(ContactLabel.user_id == user_id, ContactLabel.target_id == target_id))
            item = result.scalar_one_or_none()
            if item is None:
                item = ContactLabel(user_id=user_id, target_id=target_id)
                session.add(item)
            item.target_name = (target_name or '')[:128]
            item.label = label
            await session.commit()
        return True

    async def remove_contact_label(self, user_id: int, target_id: int):
        async with AsyncSessionLocal() as session:
            await session.execute(delete(ContactLabel).where(ContactLabel.user_id == user_id, ContactLabel.target_id == target_id))
            await session.commit()
        return True

    async def list_contact_labels(self, user_id: int, label: str):
        normalized = self.normalize_contact_label(label)
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ContactLabel).where(ContactLabel.user_id == user_id, ContactLabel.label == normalized).order_by(ContactLabel.created_at.desc()))
            return result.scalars().all()

    async def clear_contact_labels(self, user_id: int, label: str = None):
        query = delete(ContactLabel).where(ContactLabel.user_id == user_id)
        if label: query = query.where(ContactLabel.label == self.normalize_contact_label(label))
        async with AsyncSessionLocal() as session:
            await session.execute(query)
            await session.commit()
        return True
    # ---------- Spy List (placeholder) ----------
    async def add_spy(self, user_id: int, target_id: int, target_name: str = None):
        async with AsyncSessionLocal() as session:
            s = SpyList(user_id=user_id, target_id=target_id, target_name=target_name)
            session.add(s)
            await session.commit()

    async def remove_spy(self, user_id: int, target_id: int):
        async with AsyncSessionLocal() as session:
            await session.execute(
                delete(SpyList).where(SpyList.user_id == user_id, SpyList.target_id == target_id)
            )
            await session.commit()

    async def list_spy(self, user_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(SpyList).where(SpyList.user_id == user_id))
            return result.scalars().all()

    async def clear_spy(self, user_id: int):
        async with AsyncSessionLocal() as session:
            await session.execute(delete(SpyList).where(SpyList.user_id == user_id))
            await session.commit()
