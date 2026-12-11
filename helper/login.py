"""
Login Manager - لاگین با شماره + کد + ۲FA (بدون API از کاربر)
"""
import logging
import platform
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import SessionPasswordNeededError, PhoneCodeInvalidError, PhoneNumberInvalidError
from sqlalchemy import select
from database.db import AsyncSessionLocal
from database.models import SessionData
from config.settings import settings

logger = logging.getLogger(__name__)


class LoginManager:
    def __init__(self):
        self._pending = {}  # user_id -> {client, phone, phone_code_hash}

    async def start_login(self, user_id: int, phone: str):
        """شروع لاگین - ارسال کد به شماره"""
        await self.cancel_login(user_id)
        if not settings.API_ID or not settings.API_HASH:
            return False, (
                "⚙️ ورود حساب شخصی هنوز تنظیم نشده است. برای اتصال شماره تلفن، "
                "API_ID و API_HASH معتبر باید در فایل .env محیط اجرا قرار بگیرند. "
                "ربات هلپر بدون این دو مقدار هم قابل اجراست."
            )
        client = None
        try:
            client = TelegramClient(
                StringSession(),
                settings.API_ID,
                settings.API_HASH,
                device_model="SELFIX Desktop",
                system_version=f"{platform.system()} {platform.release()}",
                app_version="1.0.0",
                lang_code="fa",
                system_lang_code="fa",
            )
            await client.connect()
            result = await client.send_code_request(phone)
            self._pending[user_id] = {
                "client": client,
                "phone": phone,
                "phone_code_hash": result.phone_code_hash,
            }
            return True, "✅ کد تایید به تلگرام شما ارسال شد.\nکد را ارسال کنید:"
        except PhoneNumberInvalidError:
            if client is not None:
                await client.disconnect()
            return False, "❌ شماره نامعتبر است. با کد کشور وارد کنید (مثال +98912...)"
        except Exception as e:
            if client is not None:
                try:
                    await client.disconnect()
                except Exception:
                    logger.warning("Could not close failed login client", exc_info=True)
            logger.exception("start_login failed")
            return False, "❌ شروع ورود ناموفق بود. تنظیمات و اتصال شبکه را بررسی کنید."

    async def verify_code(self, user_id: int, code: str):
        """تایید کد ورودی"""
        data = self._pending.get(user_id)
        if not data:
            return False, "جلسه لاگین پیدا نشد. /login را دوباره شروع کنید.", None
        client: TelegramClient = data["client"]
        try:
            await client.sign_in(
                phone=data["phone"],
                code=code,
                phone_code_hash=data["phone_code_hash"],
            )
            session_string = client.session.save()
            await self._save_session(user_id, data["phone"], session_string)
            await client.disconnect()
            del self._pending[user_id]
            return True, "✅ لاگین موفق! سلف آماده است.\nحالا run_selfbot.py را اجرا کنید.", session_string
        except SessionPasswordNeededError:
            return False, "🔒 این اکانت رمز دو مرحله‌ای (۲FA) دارد.\nرمز را ارسال کنید:", None
        except PhoneCodeInvalidError:
            return False, "❌ کد نادرست است. دوباره تلاش کنید.", None
        except Exception as e:
            logger.exception("verify_code failed")
            return False, "❌ تأیید کد ناموفق بود. دوباره تلاش کنید یا /cancel بزنید.", None

    async def verify_password(self, user_id: int, password: str):
        """تایید رمز دو مرحله‌ای"""
        data = self._pending.get(user_id)
        if not data:
            return False, "جلسه لاگین پیدا نشد.", None
        client: TelegramClient = data["client"]
        try:
            await client.sign_in(password=password)
            session_string = client.session.save()
            await self._save_session(user_id, data["phone"], session_string)
            await client.disconnect()
            del self._pending[user_id]
            return True, "✅ لاگین با ۲FA موفق! سلف آماده است.", session_string
        except Exception as e:
            logger.exception("verify_password failed")
            return False, "❌ تأیید دومرحله‌ای ناموفق بود. دوباره تلاش کنید یا /cancel بزنید.", None

    async def cancel_login(self, user_id: int):
        """Disconnect and discard a pending login without touching saved sessions."""
        data = self._pending.pop(user_id, None)
        if not data:
            return False
        client = data.get("client")
        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                logger.warning("Could not disconnect pending login", exc_info=True)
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
            result = await session.execute(select(SessionData).where(SessionData.user_id == user_id, SessionData.is_active == True))
            sd = result.scalar_one_or_none()
            return sd.session_string if sd else None


login_manager = LoginManager()
