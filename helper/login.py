"""
Login Manager - لاگین با شماره + کد + ۲FA (بدون API از کاربر)
"""
import asyncio
import io
import logging
import platform
import qrcode
from cryptography.fernet import Fernet, InvalidToken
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

    @staticmethod
    def _fernet():
        key = (settings.SESSION_ENCRYPTION_KEY or "").strip()
        if not key:
            return None
        try:
            return Fernet(key.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise RuntimeError("SESSION_ENCRYPTION_KEY باید یک کلید معتبر Fernet باشد.") from exc

    def _encrypt_session(self, session_string: str) -> str:
        cipher = self._fernet()
        if cipher is None:
            raise RuntimeError("برای ذخیره امن نشست، SESSION_ENCRYPTION_KEY تنظیم نشده است.")
        return "fernet:" + cipher.encrypt(session_string.encode("utf-8")).decode("ascii")

    def _decrypt_session(self, stored: str) -> str:
        if not stored.startswith("fernet:"):
            return stored  # backward compatibility for older local databases
        cipher = self._fernet()
        if cipher is None:
            raise RuntimeError("برای بازکردن نشست رمزگذاری‌شده، SESSION_ENCRYPTION_KEY لازم است.")
        try:
            return cipher.decrypt(stored[len("fernet:"):].encode("ascii")).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError, ValueError) as exc:
            raise RuntimeError("رمزگشایی نشست ناموفق بود؛ کلید نشست را بررسی کن.") from exc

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
        if self._fernet() is None:
            return False, (
                "برای نگهداری امن نشست، SESSION_ENCRYPTION_KEY را در Secretهای میزبان تنظیم کن. "
                "کلید را در تلگرام یا مخزن قرار نده."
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
            # A QR may be scanned by a different Telegram account than the
            # user who requested it. Never bind that session to the requester.
            if me is None or int(me.id) != int(user_id):
                logger.warning(
                    "QR account mismatch: requested owner=%s authenticated account=%s",
                    user_id,
                    getattr(me, "id", None),
                )
                return False, (
                    "این QR با حساب تلگرام دیگری تأیید شد. برای جلوگیری از قاطی‌شدن حساب‌ها، "
                    "نشست ذخیره نشد. دوباره از حساب درست خودت QR بگیر."
                )
            session_string = client.session.save()
            await self._save_session(user_id, "QR", session_string)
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
            sd.session_string = self._encrypt_session(session_string)
            sd.is_active = True
            await session.commit()

    async def get_active_sessions(self) -> dict[int, str]:
        """Return decrypted sessions for currently enabled, explicitly authorized users."""
        from database.models import AuthorizedSelfbotUser
        from sqlalchemy import or_
        async with AsyncSessionLocal() as db:
            rows = (await db.execute(
                select(SessionData).where(SessionData.is_active.is_(True))
            )).scalars().all()
            grants = (await db.execute(
                select(AuthorizedSelfbotUser.user_id).where(AuthorizedSelfbotUser.enabled.is_(True))
            )).scalars().all()
        allowed = {int(settings.OWNER_ID), *(int(value) for value in grants)}
        active = {}
        for row in rows:
            if int(row.user_id) not in allowed or not row.session_string:
                continue
            try:
                active[int(row.user_id)] = self._decrypt_session(row.session_string)
            except Exception:
                logger.exception("Could not decrypt session for account %s", row.user_id)
        return active

    async def get_session(self, user_id: int) -> str | None:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(SessionData).where(
                    SessionData.user_id == user_id,
                    SessionData.is_active == True,
                )
            )
            sd = result.scalar_one_or_none()
            if not sd or not sd.session_string:
                return None
            stored = sd.session_string
            decoded = self._decrypt_session(stored)
            # Upgrade legacy plaintext sessions to encrypted-at-rest storage.
            if not stored.startswith("fernet:") and self._fernet() is not None:
                sd.session_string = self._encrypt_session(decoded)
                await session.commit()
            return decoded


login_manager = LoginManager()
