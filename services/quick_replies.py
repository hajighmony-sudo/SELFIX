"""Owner-scoped quick replies with bounded matching and per-chat cooldowns."""
import logging
import time

from sqlalchemy import delete, select
from database.db import AsyncSessionLocal
from database.models import QuickReply

logger = logging.getLogger(__name__)


class QuickReplyService:
    def __init__(self, client, *, cooldown_seconds: int = 30):
        self.client = client
        self.cooldown_seconds = max(5, min(int(cooldown_seconds), 3600))
        self._last_sent = {}

    async def add(self, user_id: int, keyword: str, reply_text: str):
        keyword = (keyword or "").strip()
        reply_text = (reply_text or "").strip()
        if not keyword or len(keyword) > 100:
            raise ValueError("کلیدواژه باید بین ۱ تا ۱۰۰ نویسه باشد.")
        if not reply_text or len(reply_text) > 1500:
            raise ValueError("متن پاسخ باید بین ۱ تا ۱۵۰۰ نویسه باشد.")
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(QuickReply).where(
                    QuickReply.user_id == user_id,
                    QuickReply.keyword == keyword,
                )
            )
            row = result.scalar_one_or_none()
            if row:
                row.reply_text = reply_text
                row.enabled = True
            else:
                row = QuickReply(user_id=user_id, keyword=keyword, reply_text=reply_text, enabled=True)
                session.add(row)
            await session.commit()
            await session.refresh(row)
            return row

    async def list(self, user_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(QuickReply).where(QuickReply.user_id == user_id).order_by(QuickReply.id.asc())
            )
            return result.scalars().all()

    async def delete(self, user_id: int, reply_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                delete(QuickReply).where(QuickReply.user_id == user_id, QuickReply.id == reply_id)
            )
            await session.commit()
            return bool(result.rowcount)

    async def clear(self, user_id: int):
        async with AsyncSessionLocal() as session:
            result = await session.execute(delete(QuickReply).where(QuickReply.user_id == user_id))
            await session.commit()
            return result.rowcount or 0

    async def set_enabled(self, user_id: int, enabled: bool):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(QuickReply).where(QuickReply.user_id == user_id))
            rows = result.scalars().all()
            for row in rows:
                row.enabled = enabled
            await session.commit()
            return len(rows)

    async def handle_incoming(self, event, user_id: int):
        if event.out or not event.is_private or getattr(event, "via_bot_id", None):
            return False
        sender = await event.get_sender()
        if not sender or getattr(sender, "bot", False):
            return False
        message = (event.raw_text or "").strip()
        if not message or len(message) > 100:
            return False

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(QuickReply).where(QuickReply.user_id == user_id, QuickReply.enabled.is_(True))
            )
            rows = result.scalars().all()

        normalized = message.casefold()
        match = next((row for row in rows if row.keyword.casefold() == normalized), None)
        if not match:
            return False

        now = time.monotonic()
        chat_id = event.chat_id
        previous = self._last_sent.get(chat_id, 0)
        if now - previous < self.cooldown_seconds:
            return False
        if len(self._last_sent) > 1000:
            cutoff = now - self.cooldown_seconds * 4
            self._last_sent = {key: value for key, value in self._last_sent.items() if value >= cutoff}
        self._last_sent[chat_id] = now
        try:
            await event.reply(match.reply_text)
            return True
        except Exception:
            logger.exception("Quick reply delivery failed")
            self._last_sent.pop(chat_id, None)
            return False
