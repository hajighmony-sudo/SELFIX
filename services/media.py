"""
Media Service - امن‌تر کردن دانلود و مدیریت فایل‌های موقت
"""
import asyncio
import ipaddress
import logging
import os
import shutil
import socket
import tempfile
from urllib.parse import urlsplit

from telethon import TelegramClient

logger = logging.getLogger(__name__)


class MediaService:
    MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024

    def __init__(self, client: TelegramClient):
        self.client = client
        self.download_dir = "downloads"
        os.makedirs(self.download_dir, exist_ok=True)

    async def _validate_url(self, url: str):
        parsed = urlsplit((url or "").strip())
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("فقط لینک‌های HTTP و HTTPS معتبر هستند")
        if parsed.username or parsed.password:
            raise ValueError("لینک دارای اطلاعات ورود پذیرفته نیست")

        host = parsed.hostname.rstrip(".").lower()
        if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
            raise ValueError("آدرس‌های محلی مجاز نیستند")

        try:
            addresses = await asyncio.to_thread(socket.getaddrinfo, host, None)
        except OSError as exc:
            raise ValueError("دامنه قابل بررسی نیست") from exc

        for item in addresses:
            address = ipaddress.ip_address(item[4][0])
            if not address.is_global:
                raise ValueError("آدرس‌های شبکه داخلی یا غیرعمومی مجاز نیستند")
        return parsed.geturl()

    async def download_from_url(self, url: str, event=None):
        try:
            import yt_dlp
        except ImportError:
            return False, "yt-dlp نصب نشده است"

        status_msg = None
        filename = None
        work_dir = tempfile.mkdtemp(prefix="selfix-url-", dir=self.download_dir)
        try:
            safe_url = await self._validate_url(url)
            if event:
                status_msg = await event.respond("در حال بررسی و دانلود لینک...")

            ydl_opts = {
                "outtmpl": os.path.join(work_dir, "%(id)s.%(ext)s"),
                "format": "best[height<=720]/best",
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "max_filesize": self.MAX_DOWNLOAD_BYTES,
                "socket_timeout": 15,
                "retries": 2,
                "fragment_retries": 2,
            }

            def _download():
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(safe_url, download=True)
                    return ydl.prepare_filename(info)

            filename = await asyncio.to_thread(_download)
            if not os.path.exists(filename):
                base = os.path.splitext(filename)[0]
                for ext in (".mp4", ".webm", ".mkv", ".mov", ".m4a", ".mp3"):
                    if os.path.exists(base + ext):
                        filename = base + ext
                        break

            if not filename or not os.path.isfile(filename):
                raise FileNotFoundError("فایل دانلودشده پیدا نشد")
            if os.path.getsize(filename) > self.MAX_DOWNLOAD_BYTES:
                raise ValueError("حجم فایل از سقف ۱۰۰ مگابایت بیشتر است")

            caption = f"Downloaded from: {safe_url[:100]}"
            await self.client.send_file(
                event.chat_id if event else "me",
                filename,
                caption=caption,
                supports_streaming=True,
            )
            if status_msg:
                await status_msg.edit("✅ دانلود و ارسال انجام شد")
            return True, "ok"
        except Exception as exc:
            logger.warning("Download failed: %s", exc, exc_info=True)
            if status_msg:
                try:
                    await status_msg.edit(f"❌ دانلود ناموفق بود: {str(exc)[:180]}")
                except Exception:
                    logger.debug("Could not update download status message", exc_info=True)
            return False, str(exc)
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    async def download_replied(self, event):
        if not event.is_reply:
            return False, "به پیام رسانه‌ای ریپلای کن"

        reply = await event.get_reply_message()
        if not reply or not reply.media:
            return False, "پیام ریپلای‌شده رسانه ندارد"

        status = await event.respond("در حال دریافت رسانه...")
        path = None
        work_dir = tempfile.mkdtemp(prefix="selfix-reply-", dir=self.download_dir)
        try:
            path = await self.client.download_media(reply, file=work_dir)
            if not path:
                raise RuntimeError("دریافت فایل ناموفق بود")
            if os.path.getsize(path) > self.MAX_DOWNLOAD_BYTES:
                raise ValueError("حجم رسانه از سقف ۱۰۰ مگابایت بیشتر است")

            await self.client.send_file(
                event.chat_id,
                path,
                caption="Downloaded media",
                reply_to=event.id,
            )
            await status.edit("✅ رسانه ارسال شد")
            return True, "ok"
        except Exception as exc:
            logger.warning("Reply media download failed: %s", exc, exc_info=True)
            await status.edit(f"❌ خطا: {str(exc)[:150]}")
            return False, str(exc)
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    async def describe_reply(self, event):
        if not event.is_reply:
            return False, "به پیام دارای رسانه ریپلای کن"
        reply = await event.get_reply_message()
        if not reply or not reply.media:
            return False, "پیام ریپلای‌شده رسانه ندارد"
        file = getattr(reply, "file", None)
        lines = [
            "📎 مشخصات رسانه",
            "نوع MIME: " + str(getattr(file, "mime_type", None) or "نامشخص"),
            "نام: " + str(getattr(file, "name", None) or "بدون نام"),
            "حجم: " + str(getattr(file, "size", None) or "نامشخص") + " بایت",
            "شناسه پیام: " + str(reply.id),
        ]
        for label, attr in (("مدت", "duration"), ("عرض", "width"), ("ارتفاع", "height")):
            value = getattr(file, attr, None)
            if value is not None: lines.append(f"{label}: {value}")
        for label, attr in (("تصویر", "photo"), ("ویدیو", "video"), ("صوت", "audio"),
                            ("ویس", "voice"), ("فایل", "document"), ("استیکر", "sticker")):
            if getattr(reply, attr, False):
                lines.append("رسانه: " + label)
                break
        return True, "\n".join(lines)

    async def download_reply(self, event):
        """Backward-compatible alias for the reply download command."""
        return await self.download_replied(event)

    async def send_as_video_note(self, event):
        """Backward-compatible alias for the video-note command."""
        return await self.to_video_note(event)

    async def to_video_note(self, event):
        if not event.is_reply:
            return False, "به یک ویدیو ریپلای کن"

        reply = await event.get_reply_message()
        if not reply or not reply.video:
            return False, "پیام ریپلای‌شده ویدیو نیست"

        status = await event.respond("در حال تبدیل به ویدیو گرد...")
        path = None
        work_dir = tempfile.mkdtemp(prefix="selfix-round-", dir=self.download_dir)
        try:
            path = await self.client.download_media(reply, file=work_dir)
            if not path:
                raise RuntimeError("دریافت ویدیو ناموفق بود")
            if os.path.getsize(path) > self.MAX_DOWNLOAD_BYTES:
                raise ValueError("حجم ویدیو از سقف ۱۰۰ مگابایت بیشتر است")

            await self.client.send_file(
                event.chat_id,
                path,
                video_note=True,
                reply_to=event.id,
            )
            await status.edit("✅ ویدیو گرد ارسال شد")
            return True, "ok"
        except Exception as exc:
            logger.warning("Video note conversion failed: %s", exc, exc_info=True)
            await status.edit(f"❌ خطا: {str(exc)[:150]}")
            return False, str(exc)
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
