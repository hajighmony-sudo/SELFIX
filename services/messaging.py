"""
Messaging Service - منشی، پاسخ خودکار، سین خودکار، ریکت، اکشن، فرمت متن
"""
import asyncio
import random
import html
from datetime import datetime, timedelta
from telethon import TelegramClient, events, functions, types
from telethon.tl.functions.messages import SetTypingRequest, ReadHistoryRequest
from telethon.tl.types import SendMessageTypingAction, SendMessageRecordAudioAction, SendMessageRecordVideoAction, SendMessageUploadPhotoAction, SendMessageUploadVideoAction, SendMessageUploadDocumentAction, SendMessageChooseStickerAction, SendMessageGamePlayAction, SendMessageRecordRoundAction, SendMessageCancelAction
from sqlalchemy import select, delete
from database.db import AsyncSessionLocal
from database.models import UserSettings, AutoReply, AutoReact, ActionStatus, AutomationSettings
import logging

logger = logging.getLogger(__name__)

ACTION_MAP = {
    "typing": SendMessageTypingAction(),
    "record_voice": SendMessageRecordAudioAction(),
    "record_video": SendMessageRecordVideoAction(),
    "record_round": SendMessageRecordRoundAction(),
    "upload_photo": SendMessageUploadPhotoAction(1),
    "upload_video": SendMessageUploadVideoAction(1),
    "upload_document": SendMessageUploadDocumentAction(1),
    "choose_sticker": SendMessageChooseStickerAction(),
    "game": SendMessageGamePlayAction(),
    "none": SendMessageCancelAction(),
}


class MessagingService:
    def __init__(self, client: TelegramClient):
        self.client = client
        self._online_task = None
        self._action_task = None
        self._running_online = False
        self._secretary_last_sent = {}

    def _prune_secretary_cooldowns(
        self,
        now: float,
        *,
        incoming_chat_id: int = None,
        max_entries: int = 1000,
        max_age_seconds: float = 3600,
    ) -> None:
        """Keep per-chat secretary cooldown state bounded during long-running sessions."""
        stale_chats = [
            chat_id
            for chat_id, sent_at in self._secretary_last_sent.items()
            if now - sent_at >= max_age_seconds
        ]
        for chat_id in stale_chats:
            self._secretary_last_sent.pop(chat_id, None)

        if incoming_chat_id not in self._secretary_last_sent:
            while len(self._secretary_last_sent) >= max_entries:
                oldest_chat = min(
                    self._secretary_last_sent,
                    key=self._secretary_last_sent.get,
                )
                self._secretary_last_sent.pop(oldest_chat, None)

    async def pause_runtime(self):
        """Stop background messaging watchers without erasing saved preferences."""
        self._running_online = False
        task = self._online_task
        self._online_task = None
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self._secretary_last_sent.clear()

    # ---------- Secretary ----------
    async def set_secretary(self, user_id: int, enabled: bool = None, text: str = None, delay: int = None):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UserSettings).where(UserSettings.user_id == user_id))
            s = result.scalar_one_or_none()
            if not s:
                s = UserSettings(user_id=user_id)
                session.add(s)
            if enabled is not None:
                s.secretary_enabled = enabled
            if text is not None:
                s.secretary_text = text
            if delay is not None:
                s.secretary_delay = delay
            await session.commit()
            return s

    async def handle_secretary(self, event):
        if not event.is_private or event.out:
            return
        sender = await event.get_sender()
        if not sender or getattr(sender, "bot", False):
            return
        me = await self.client.get_me()
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UserSettings).where(UserSettings.user_id == me.id))
            obj = result.scalar_one_or_none()
            if not obj or not obj.secretary_enabled:
                return
            delay = max(0, min(int(obj.secretary_delay or 10), 300))
            reply_text = obj.secretary_text or "سلام، فعلاً آنلاین نیستم."
        await asyncio.sleep(delay)
        now = asyncio.get_running_loop().time()
        chat_id = event.chat_id
        self._prune_secretary_cooldowns(now, incoming_chat_id=chat_id)
        last_sent = self._secretary_last_sent.get(chat_id, 0)
        if now - last_sent < max(delay, 10):
            return
        self._secretary_last_sent[chat_id] = now
        try:
            await event.reply(reply_text)
        except Exception:
            logger.debug("Secretary reply failed", exc_info=True)

    # ---------- Auto Reply ----------
    async def add_auto_reply(self, user_id: int, keyword: str, reply: str, match_type: str = "contains"):
        keyword = (keyword or "").strip()
        reply = (reply or "").strip()
        if not keyword or len(keyword) > 255:
            raise ValueError("کلمه کلیدی باید بین ۱ تا ۲۵۵ نویسه باشد")
        if not reply or len(reply) > 4096:
            raise ValueError("متن پاسخ باید بین ۱ تا ۴۰۹۶ نویسه باشد")
        if match_type not in {"contains", "exact", "startswith"}:
            raise ValueError("حالت تطبیق نامعتبر است")
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AutoReply).where(AutoReply.user_id == user_id))
            for existing in result.scalars().all():
                if existing.keyword.casefold() == keyword.casefold():
                    existing.reply_text = reply
                    existing.match_type = match_type
                    existing.enabled = True
                    await session.commit()
                    return existing
            ar = AutoReply(user_id=user_id, keyword=keyword, reply_text=reply, match_type=match_type)
            session.add(ar)
            await session.commit()
            return ar

    async def list_auto_replies(self, user_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AutoReply).where(AutoReply.user_id == user_id))
            return result.scalars().all()

    async def delete_auto_reply(self, user_id: int, reply_id: int):
        async with AsyncSessionLocal() as session:
            await session.execute(delete(AutoReply).where(AutoReply.id == reply_id, AutoReply.user_id == user_id))
            await session.commit()

    async def clear_auto_replies(self, user_id: int):
        async with AsyncSessionLocal() as session:
            await session.execute(delete(AutoReply).where(AutoReply.user_id == user_id))
            await session.commit()

    async def _set_automation_flag(self, user_id: int, field: str, enabled: bool):
        if field not in {"auto_reply_enabled", "auto_react_enabled"}:
            raise ValueError("Unsupported automation flag")
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(AutomationSettings).where(AutomationSettings.user_id == user_id)
            )
            obj = result.scalar_one_or_none()
            if obj is None:
                obj = AutomationSettings(user_id=user_id)
                session.add(obj)
            setattr(obj, field, enabled)
            await session.commit()

    async def _automation_is_enabled(self, user_id: int, field: str) -> bool:
        if field not in {"auto_reply_enabled", "auto_react_enabled"}:
            return False
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(AutomationSettings).where(AutomationSettings.user_id == user_id)
            )
            obj = result.scalar_one_or_none()
            return bool(getattr(obj, field, True)) if obj else True

    async def set_auto_replies_enabled(self, user_id: int, enabled: bool):
        await self._set_automation_flag(user_id, "auto_reply_enabled", enabled)
        if enabled:
            # Re-enable rows disabled by older versions of the global toggle.
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(AutoReply).where(AutoReply.user_id == user_id))
                for item in result.scalars().all():
                    item.enabled = True
                await session.commit()

    async def set_auto_reply_match(self, user_id: int, match_type: str):
        if match_type not in {"contains", "exact", "startswith"}:
            raise ValueError("Invalid match type")
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AutoReply).where(AutoReply.user_id == user_id))
            for item in result.scalars().all():
                item.match_type = match_type
            await session.commit()

    async def delete_auto_reply_by_keyword(self, user_id: int, keyword: str):
        target = (keyword or "").strip().casefold()
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AutoReply).where(AutoReply.user_id == user_id))
            ids = [item.id for item in result.scalars().all() if item.keyword.casefold() == target]
            if ids:
                await session.execute(delete(AutoReply).where(
                    AutoReply.user_id == user_id, AutoReply.id.in_(ids)
                ))
                await session.commit()

    async def handle_auto_reply(self, event):
        if event.out:
            return
        text = (event.raw_text or "").casefold()
        if not text:
            return
        me = await self.client.get_me()
        if not await self._automation_is_enabled(me.id, "auto_reply_enabled"):
            return
        replies = await self.list_auto_replies(me.id)
        for ar in replies:
            if not ar.enabled:
                continue
            kw = ar.keyword.casefold()
            match = False
            if ar.match_type == "contains" and kw in text:
                match = True
            elif ar.match_type == "exact" and text == kw:
                match = True
            elif ar.match_type == "startswith" and text.startswith(kw):
                match = True
            if match:
                await event.reply(ar.reply_text)
                break

    # ---------- Auto Seen ----------
    async def set_auto_seen(self, user_id: int, enabled: bool):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UserSettings).where(UserSettings.user_id == user_id))
            s = result.scalar_one_or_none()
            if not s:
                s = UserSettings(user_id=user_id)
                session.add(s)
            s.auto_seen_enabled = enabled
            await session.commit()

    async def handle_auto_seen(self, event):
        if event.out:
            return
        me = await self.client.get_me()
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UserSettings).where(UserSettings.user_id == me.id))
            s = result.scalar_one_or_none()
            if s and s.auto_seen_enabled:
                try:
                    await self.client(ReadHistoryRequest(peer=await event.get_input_chat(), max_id=event.id))
                except Exception:
                    pass

    # ---------- Auto React ----------
    async def add_react(self, user_id: int, emoji: str):
        emoji = (emoji or "").strip()
        if not emoji or len(emoji) > 50:
            raise ValueError("ایموجی معتبر نیست")
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(AutoReact).where(AutoReact.user_id == user_id, AutoReact.emoji == emoji)
            )
            existing = result.scalar_one_or_none()
            if existing:
                existing.enabled = True
                await session.commit()
                return existing
            r = AutoReact(user_id=user_id, emoji=emoji)
            session.add(r)
            await session.commit()
            return r

    async def list_reacts(self, user_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AutoReact).where(AutoReact.user_id == user_id))
            return result.scalars().all()

    async def delete_react(self, user_id: int, react_id: int):
        async with AsyncSessionLocal() as session:
            await session.execute(delete(AutoReact).where(AutoReact.id == react_id, AutoReact.user_id == user_id))
            await session.commit()

    async def clear_reacts(self, user_id: int):
        async with AsyncSessionLocal() as session:
            await session.execute(delete(AutoReact).where(AutoReact.user_id == user_id))
            await session.commit()

    async def set_reacts_enabled(self, user_id: int, enabled: bool):
        await self._set_automation_flag(user_id, "auto_react_enabled", enabled)
        if enabled:
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(AutoReact).where(AutoReact.user_id == user_id))
                for item in result.scalars().all():
                    item.enabled = True
                await session.commit()

    async def handle_auto_react(self, event):
        if event.out:
            return
        me = await self.client.get_me()
        if not await self._automation_is_enabled(me.id, "auto_react_enabled"):
            return
        reacts = await self.list_reacts(me.id)
        enabled = [item.emoji for item in reacts if item.enabled]
        if not enabled:
            return
        try:
            await event.message.react(random.choice(enabled))
        except Exception as exc:
            logger.debug("Auto reaction failed: %s", exc)

    # ---------- Chat actions ----------
    async def set_action(self, user_id: int, action_type: str):
        """Persist the action to display briefly when a new message arrives."""
        action_type = (action_type or "none").strip().lower()
        if action_type not in ACTION_MAP:
            raise ValueError("نوع اکشن پشتیبانی نمی‌شود")
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ActionStatus).where(ActionStatus.user_id == user_id))
            setting = result.scalar_one_or_none()
            if setting is None:
                setting = ActionStatus(user_id=user_id)
                session.add(setting)
            setting.action_type = action_type
            setting.enabled = action_type != "none"
            await session.commit()
        return action_type

    async def handle_action(self, event):
        """Execute the selected Telegram chat action for the incoming chat.

        Telegram chat actions are temporary indicators (for example, typing),
        not messages. Sending one per incoming event avoids an unbounded loop.
        """
        if event.out or not event.chat_id:
            return False
        me = await self.client.get_me()
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(ActionStatus).where(ActionStatus.user_id == me.id)
            )
            setting = result.scalar_one_or_none()
            action_type = setting.action_type if setting and setting.enabled else "none"
        action = ACTION_MAP.get(action_type)
        if action is None or action_type == "none":
            return False
        try:
            await self.client(SetTypingRequest(
                peer=await event.get_input_chat(),
                action=action,
            ))
            return True
        except Exception as exc:
            logger.debug("Telegram chat action %s failed: %s", action_type, type(exc).__name__)
            return False

    async def set_always_online(self, user_id: int, enabled: bool):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UserSettings).where(UserSettings.user_id == user_id))
            setting = result.scalar_one_or_none()
            if setting is None:
                setting = UserSettings(user_id=user_id)
                session.add(setting)
            setting.always_online = enabled
            await session.commit()

        # Keep a lightweight watcher alive so changes made by the helper panel
        # are applied without restarting the selfbot process.
        if self._online_task is None or self._online_task.done():
            self._running_online = True
            self._online_task = asyncio.create_task(self._online_loop(user_id))
        return enabled

    async def resume_automations(self, user_id: int):
        """Start the setting watcher and restore persisted always-online status."""
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UserSettings).where(UserSettings.user_id == user_id))
            obj = result.scalar_one_or_none()
            should_run_online = bool(obj and obj.always_online)
        if self._online_task is None or self._online_task.done():
            self._running_online = True
            self._online_task = asyncio.create_task(self._online_loop(user_id))
        return should_run_online

    async def _online_loop(self, user_id: int):
        try:
            while self._running_online:
                try:
                    async with AsyncSessionLocal() as session:
                        result = await session.execute(
                            select(UserSettings).where(UserSettings.user_id == user_id)
                        )
                        setting = result.scalar_one_or_none()
                        should_be_online = bool(setting and setting.always_online)
                    if should_be_online:
                        await self.client(functions.account.UpdateStatusRequest(offline=False))
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.debug("Always-online status watcher failed", exc_info=True)
                await asyncio.sleep(30)
        except asyncio.CancelledError:
            raise
        finally:
            self._running_online = False
            if self._online_task is asyncio.current_task():
                self._online_task = None

    # ---------- Text Format ----------
    async def set_text_format(self, user_id: int, fmt: str):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UserSettings).where(UserSettings.user_id == user_id))
            s = result.scalar_one_or_none()
            if not s:
                s = UserSettings(user_id=user_id)
                session.add(s)
            s.text_format = fmt
            await session.commit()

    async def get_text_format(self, user_id: int) -> str:
        """Return the owner's persisted outgoing-message format."""
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            obj = result.scalar_one_or_none()
            return (obj.text_format if obj and obj.text_format else "normal")

    def apply_format(self, text: str, fmt: str) -> str:
        """Format plain text as Telegram-compatible HTML, escaping user content."""
        safe = html.escape(text or "")
        wrappers = {
            "bold": ("<b>", "</b>"),
            "italic": ("<i>", "</i>"),
            "underline": ("<u>", "</u>"),
            "spoiler": ("<tg-spoiler>", "</tg-spoiler>"),
            "code": ("<code>", "</code>"),
            "strike": ("<s>", "</s>"),
        }
        wrapper = wrappers.get(fmt)
        return f"{wrapper[0]}{safe}{wrapper[1]}" if wrapper else safe
