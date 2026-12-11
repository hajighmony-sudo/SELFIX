"""
Media Service - download TikTok/Insta, video note
"""
import os
import logging
from telethon import TelegramClient

logger = logging.getLogger(__name__)


class MediaService:
    def __init__(self, client: TelegramClient):
        self.client = client
        self.download_dir = "downloads"
        os.makedirs(self.download_dir, exist_ok=True)

    async def download_from_url(self, url: str, event=None):
        try:
            import yt_dlp
        except ImportError:
            return False, "yt-dlp not installed"

        status_msg = None
        if event:
            status_msg = await event.respond("Downloading...")

        ydl_opts = {
            "outtmpl": os.path.join(self.download_dir, "%(id)s.%(ext)s"),
            "format": "best[height<=720]/best",
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                filename = ydl.prepare_filename(info)

            if not os.path.exists(filename):
                base = os.path.splitext(filename)[0]
                for ext in [".mp4", ".webm", ".mkv", ".mov"]:
                    if os.path.exists(base + ext):
                        filename = base + ext
                        break

            if not os.path.exists(filename):
                if status_msg:
                    await status_msg.edit("File not found")
                return False, "file not found"

            caption = f"Downloaded from:\n{url[:100]}"
            await self.client.send_file(
                event.chat_id if event else "me",
                filename,
                caption=caption,
                supports_streaming=True
            )
            if status_msg:
                await status_msg.delete()
            try:
                os.remove(filename)
            except Exception:
                pass
            return True, "ok"
        except Exception as e:
            logger.error(f"Download error: {e}")
            if status_msg:
                await status_msg.edit(f"Error: {str(e)[:200]}")
            return False, str(e)

    async def download_replied(self, event):
        if not event.is_reply:
            return False, "Reply to a media message"

        reply = await event.get_reply_message()
        if not reply or not reply.media:
            return False, "No media"

        status = await event.respond("Downloading media...")
        try:
            path = await self.client.download_media(reply, file=self.download_dir)
            if not path:
                await status.edit("Download failed")
                return False, "failed"

            await self.client.send_file(
                event.chat_id,
                path,
                caption="Downloaded media",
                reply_to=event.id
            )
            await status.delete()
            try:
                os.remove(path)
            except Exception:
                pass
            return True, "ok"
        except Exception as e:
            await status.edit(f"Error: {e}")
            return False, str(e)

    async def download_reply(self, event):
        """Backward-compatible alias for the reply download command."""
        return await self.download_replied(event)

    async def send_as_video_note(self, event):
        """Backward-compatible alias for the video-note command."""
        return await self.to_video_note(event)

    async def to_video_note(self, event):
        if not event.is_reply:
            return False, "Reply to a video"

        reply = await event.get_reply_message()
        if not reply or not reply.video:
            return False, "Not a video"

        status = await event.respond("Converting to video note...")
        try:
            path = await self.client.download_media(reply, file=self.download_dir)
            if not path:
                await status.edit("Download failed")
                return False, "failed"

            await self.client.send_file(
                event.chat_id,
                path,
                video_note=True,
                reply_to=event.id
            )
            await status.delete()
            try:
                os.remove(path)
            except Exception:
                pass
            return True, "ok"
        except Exception as e:
            logger.error(f"Video note error: {e}")
            await status.edit(f"Error: {str(e)[:150]}")
            return False, str(e)
