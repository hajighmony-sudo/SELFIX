"""
Login Manager - لاگین با شماره + کد + ۲FA (بدون API از کاربر)
"""
import asyncio
import io
import logging
import platform
import qrcode
from telethon import TelegramClient
from telethon.sessions import StringSession
from sqlalchemy import select
from database.db import AsyncSessionLocal
from database.models import SessionData
from config.settings import settings

logger = logging.getLogger(__name__)


class LoginManager:
    """QR-only account linking. OTP and 2FA secrets are never collected by the helper bot."""

    def __init__(self):
        self._pending = {}  # owner_id -> {client, qr, task}

    def _new_client(self):
        return TelegramClient(
            StringSession(),
            settings.API_ID,
            settings.API_HASH,
            device_model="SELFIX",
            system_version=f"{platform.system()} {platform.release()}",
            app_version="0.9.0",
            lang_code="fa",
            system_lang_code="fa",
        )

    async def start_qr_login(self, user_id: int):
        await self.cancel_login(user_id)
        if not settings.API_ID or not settings.API_HASH:
            return False, (
                "تنظیمات برنامه تلگرام روی میزبان کامل نیست. API_ID و API_HASH باید فقط "
                "در Secretهای خصوصی محیط اجرا تنظیم شوند؛ آن‌ها را در چت نفرست."
            ), None
        client = self._new_client()
        try:
            await client.connect()
            qr = await client.qr_login()
            image = qrcode.make(qr.url)
            output = io.BytesIO()
            image.save(output, format="PNG")
            output.seek(0)
            self._pending[user_id] = {"client": client, "qr": qr}
            return True, (
                "برای اتصال، در برنامه رسمی تلگرام به Settings → Devices → Link Desktop Device برو "
                "و این QR را اسکن کن. کد ورود و رمز دومرحله‌ای را در ربات ارسال نکن. "
                "QR موقت است و در صورت انقضا دوباره درخواست بده."
            ), output
        except Exception:
            logger.exception("Could not start QR login")
            try:
                await client.disconnect()
            except Exception:
                pass
            return False, "شروع اتصال QR ناموفق بود؛ تنظیمات و اتصال میزبان را بررسی کن.", None

    async def finish_qr_login(self, user_id: int):
        data = self._pending.get(user_id)
        if not data:
            return False, "درخواست QR فعالی پیدا نشد."
        client = data["client"]
        try:
            await asyncio.wait_for(data["qr"].wait(), timeout=180)
            me = await client.get_me()
            session_string = client.session.save()
            await self._save_session(user_id, getattr(me, "phone", None) or "QR", session_string)
            return True, "اتصال حساب تأیید شد. هسته Python در صورت فعال‌بودن، به‌صورت خودکار متصل می‌شود."
        except asyncio.TimeoutError:
            return False, "QR منقضی شد؛ از پنل دوباره اتصال QR را آغاز کن."
        except Exception:
            logger.exception("QR login did not complete")
            return False, "تأیید QR انجام نشد یا توسط تلگرام رد شد."
        finally:
            self._pending.pop(user_id, None)
            try:
                await client.disconnect()
            except Exception:
                logger.debug("QR client disconnect failed", exc_info=True)

    async def cancel_login(self, user_id: int):
        data = self._pending.pop(user_id, None)
        if not data:
            return False
        client = data.get("client")
        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                logger.warning("Could not disconnect pending QR login", exc_info=True)
        return True

    async def _save_session(self, user_id: int, phone: str, session_string: str):
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(SessionData).where(SessionData.user_id == user_id))
            sd = result.scalar_one_or_none()
            if not sd:
                sd = SessionData(user_id=user_id)
                session.add(sd)
            sd.phone = phone
            sd.session_string = session_string
            sd.is_active = True
            await session.commit()

    async def get_session(self, user_id: int) -> str | None:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(SessionData).where(
                    SessionData.user_id == user_id,
                    SessionData.is_active == True,
                )
            )
            sd = result.scalar_one_or_none()
            return sd.session_string if sd else None


login_manager = LoginManager()
