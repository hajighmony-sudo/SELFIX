"""
Self Client - هسته اصلی
دستورات با نقطه `.` — فارسی + انگلیسی (سبک tgself)
"""
import asyncio
import logging
import re
from telethon import TelegramClient, events, types, types
from telethon.sessions import StringSession
from config.settings import settings
from database.db import init_db
from services.profile import ProfileService
from services.messaging import MessagingService
from services.security import SecurityService
from services.groups import GroupsService
from services.media import MediaService
from services.tools import ToolsService

logger = logging.getLogger(__name__)


class SelfBot:
    def __init__(self, session_string: str = None):
        if session_string:
            self.client = TelegramClient(StringSession(session_string), settings.API_ID, settings.API_HASH)
        else:
            self.client = TelegramClient(settings.SESSION_NAME, settings.API_ID, settings.API_HASH)
        self.profile = ProfileService(self.client)
        self.messaging = MessagingService(self.client)
        self.security = SecurityService(self.client)
        self.groups = GroupsService(self.client)
        self.media = MediaService(self.client)
        self.tools = ToolsService(self.client)

    def cmd(self, pattern: str):
        return events.NewMessage(outgoing=True, pattern=re.compile(pattern, re.S | re.I))

    def register_handlers(self):
        c = self.client

        # ---- پنل ----
        @c.on(self.cmd(r"^(?:\.?پنل|\.?panel)$"))
        async def panel_handler(event):
            await event.edit(
                "🎛 **پنل سلف**\n\n"
                "از ربات هلپر: /start یا /panel\n"
                "لیست دستورات: فایل COMMANDS.md"
            )

        # ---- پروفایل ----
        @c.on(self.cmd(r"^(?:\.?کپی پروفایل|\.?copy)(?:\s+(.+))?$"))
        async def copy_cmd(event):
            target = event.pattern_match.group(1)
            if not target and event.is_reply:
                reply = await event.get_reply_message()
                sender = await reply.get_sender()
                target = sender.id if sender else None
            if not target:
                return await event.edit("ریپلای کن یا @username/آیدی بده")
            try:
                await self.profile.copy_profile(target)
                await event.edit("✅ اطلاعات پروفایل کپی شد")
            except Exception as exc:
                logger.exception("Profile copy failed")
                await event.edit(f"❌ کپی پروفایل ناموفق بود: {str(exc)[:120]}")

        @c.on(self.cmd(r"^(?:\.?اسم|\.?setname)\s+(.+)$"))
        async def set_name_cmd(event):
            try:
                await self.profile.set_name(event.pattern_match.group(1))
                await event.edit("✅ اسم پروفایل تغییر کرد")
            except Exception as exc:
                await event.edit(f"❌ تغییر اسم ناموفق بود: {str(exc)[:100]}")

        @c.on(self.cmd(r"^(?:\.?بیو|\.?setbio)\s+(.+)$"))
        async def set_bio_cmd(event):
            try:
                await self.profile.set_bio(event.pattern_match.group(1))
                await event.edit("✅ بیو تغییر کرد")
            except Exception as exc:
                await event.edit(f"❌ تغییر بیو ناموفق بود: {str(exc)[:100]}")

        @c.on(self.cmd(r"^(?:\.?لوگو|\.?عکس پروفایل|\.?setphoto)$"))
        async def set_photo_cmd(event):
            if not event.is_reply:
                return await event.edit("برای تغییر عکس، روی یک عکس ریپلای کن و دستور .لوگو را بفرست")
            reply = await event.get_reply_message()
            if not reply or not reply.photo:
                return await event.edit("فقط پیام دارای عکس پشتیبانی می‌شود")
            path = None
            try:
                path = await reply.download_media()
                if not path:
                    return await event.edit("❌ دریافت عکس ناموفق بود")
                await self.profile.set_profile_photo(path)
                await event.edit("✅ عکس پروفایل تغییر کرد")
            except Exception as exc:
                await event.edit(f"❌ تغییر عکس ناموفق بود: {str(exc)[:100]}")
            finally:
                if path:
                    import os
                    try:
                        os.remove(path)
                    except OSError:
                        logger.warning("Could not remove temporary photo: %s", path)

        @c.on(self.cmd(r"^(?:\.?ساعت\s+(روشن|خاموش)(?:\s+(اسم|بیو|هر دو))?|\.?clock\s+(on|off)(?:\s+(name|bio|both))?)$"))
        async def clock_cmd(event):
            me = await c.get_me()
            action = event.pattern_match.group(1) or event.pattern_match.group(3)
            mode = event.pattern_match.group(2) or event.pattern_match.group(4)
            if action in ("روشن", "on"):
                in_name = mode in (None, "اسم", "هر دو", "name", "both")
                in_bio = mode in ("بیو", "هر دو", "bio", "both")
                await self.profile.enable_clock(me.id, in_name=in_name, in_bio=in_bio)
                await event.edit("✅ ساعت زنده فعال شد")
            else:
                await self.profile.disable_clock(me.id)
                await event.edit("⏹ ساعت خاموش شد و بخش‌های تغییرکرده به حالت قبل برگشت")

        @c.on(self.cmd(r"^(?:\.?ساعت\s+فرمت|\.?clock\s+format)\s+(ساعت|ثانیه|تاریخ|شمسی|شمسی‌کامل|time|seconds|date|jalali|jalali_seconds)$"))
        async def clock_format_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1).lower()
            mapping = {
                "ساعت": "time", "ثانیه": "seconds", "تاریخ": "date",
                "شمسی": "jalali", "شمسی‌کامل": "jalali_seconds",
            }
            await self.profile.set_clock_format(me.id, mapping.get(value, value))
            await event.edit("✅ قالب ساعت ذخیره شد")

        @c.on(self.cmd(r"^(?:\.?ساعت\s+وضعیت|\.?clock\s+status)$"))
        async def clock_status_cmd(event):
            me = await c.get_me()
            status = await self.profile.get_clock_status(me.id)
            location = "اسم" if status["in_name"] else ""
            if status["in_bio"]:
                location = (location + " و " if location else "") + "بیو"
            await event.edit(
                "⏰ **وضعیت ساعت**\n"
                f"فعال: {'بله' if status['enabled'] else 'خیر'}\n"
                f"محل نمایش: {location or 'هیچ‌کدام'}\n"
                f"قالب: {status['format']}"
            )

        # ---- منشی / پاسخ ----
        @c.on(self.cmd(r"^(?:\.?منشی (روشن|خاموش)|\.?secretary (on|off))$"))
        async def secretary_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.messaging.set_secretary(me.id, enabled=en)
            await event.edit(f"✅ منشی {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?متن منشی|\.?secretary text)\s+(.+)$"))
        async def secretary_text(event):
            me = await c.get_me()
            await self.messaging.set_secretary(me.id, text=event.pattern_match.group(1))
            await event.edit("✅ متن منشی ذخیره شد")

        @c.on(self.cmd(r"^(?:\.?تایم منشی|\.?secretary delay)\s+(\d+)$"))
        async def secretary_delay(event):
            me = await c.get_me()
            await self.messaging.set_secretary(me.id, delay=int(event.pattern_match.group(1)))
            await event.edit("✅ تایم منشی تنظیم شد")

        @c.on(self.cmd(r"^(?:\.?پاسخ|\.?ar)\s+(.+?)\s*=\s*(.+)$"))
        async def ar_cmd(event):
            me = await c.get_me()
            kw, rep = event.pattern_match.group(1).strip(), event.pattern_match.group(2).strip()
            await self.messaging.add_auto_reply(me.id, kw, rep)
            await event.edit(f"✅ پاسخ: `{kw}`")

        @c.on(self.cmd(r"^(?:\.?لیست پاسخ|\.?arlist)$"))
        async def arlist_cmd(event):
            me = await c.get_me()
            items = await self.messaging.list_auto_replies(me.id)
            text = "\n".join([f"#{i.id} [{i.match_type}] {i.keyword} = {i.reply_text[:40]}" for i in items]) or "خالی"
            await event.edit(f"💬 **لیست پاسخ:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?حذف پاسخ|\.?ardel)\s+(.+)$"))
        async def ardelete_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1).strip()
            if value.isdigit():
                await self.messaging.delete_auto_reply(me.id, int(value))
            else:
                await self.messaging.delete_auto_reply_by_keyword(me.id, value)
            await event.edit("✅ پاسخ حذف شد")

        @c.on(self.cmd(r"^(?:\.?نوع پاسخ|\.?armatch)\s+(شامل|دقیق|ابتدا|contains|exact|startswith)$"))
        async def ar_match_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            mapping = {"شامل": "contains", "دقیق": "exact", "ابتدا": "startswith"}
            await self.messaging.set_auto_reply_match(me.id, mapping.get(mode, mode))
            await event.edit("✅ حالت تطبیق پاسخ‌ها تغییر کرد")

        @c.on(self.cmd(r"^(?:\.?پاسخ|\.?ar)\s+(روشن|خاموش|on|off)$"))
        async def ar_toggle_cmd(event):
            me = await c.get_me()
            enabled = event.pattern_match.group(1) in ("روشن", "on")
            await self.messaging.set_auto_replies_enabled(me.id, enabled)
            await event.edit("✅ پاسخ خودکار " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?پاکسازی پاسخ|\.?arclear)$"))
        async def arclear_cmd(event):
            me = await c.get_me()
            await self.messaging.clear_auto_replies(me.id)
            await event.edit("✅ پاکسازی شد")

        @c.on(self.cmd(r"^(?:\.?سین (روشن|خاموش)|\.?seen (on|off))$"))
        async def seen_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.messaging.set_auto_seen(me.id, en)
            await event.edit(f"✅ سین {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?آنلاین (روشن|خاموش)|\.?online (on|off))$"))
        async def online_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.messaging.set_always_online(me.id, en)
            await event.edit(f"✅ آنلاین {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?اکشن|\.?action)\s+(\S+)$"))
        async def action_cmd(event):
            me = await c.get_me()
            act = event.pattern_match.group(1)
            mapping = {"تایپ": "typing", "ویس": "record_voice", "گرد": "record_round",
                       "عکس": "upload_photo", "ویدیو": "upload_video", "سند": "upload_document",
                       "استیکر": "choose_sticker", "بازی": "game", "خاموش": "none"}
            await self.messaging.set_action(me.id, mapping.get(act, act))
            await event.edit(f"✅ اکشن: `{act}`")

        @c.on(self.cmd(r"^(?:\.?ریکشن (روشن|خاموش)|\.?react (on|off))$"))
        async def react_toggle(event):
            me = await c.get_me()
            value = event.pattern_match.group(1) or event.pattern_match.group(2)
            enabled = value in ("روشن", "on")
            await self.messaging.set_reacts_enabled(me.id, enabled)
            await event.edit("✅ ریکشن خودکار " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?ریکشن لیست|\.?reactlist)$"))
        async def react_list(event):
            me = await c.get_me()
            items = await self.messaging.list_reacts(me.id)
            lines = [f"#{item.id}  {item.emoji}  {'روشن' if item.enabled else 'خاموش'}" for item in items]
            await event.edit("✨ **فهرست ریکشن‌ها:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?ریکشن حذف|\.?reactdel)\s+(\d+)$"))
        async def react_delete(event):
            me = await c.get_me()
            await self.messaging.delete_react(me.id, int(event.pattern_match.group(1)))
            await event.edit("✅ ریکشن حذف شد")

        @c.on(self.cmd(r"^(?:\.?ریکشن پاکسازی|\.?reactclear)$"))
        async def react_clear(event):
            me = await c.get_me()
            await self.messaging.clear_reacts(me.id)
            await event.edit("✅ فهرست ریکشن‌ها پاک شد")

        @c.on(self.cmd(r"^(?:\.?ریکشن ایموجی|\.?react emoji)\s+(\S+)$"))
        async def react_emoji(event):
            me = await c.get_me()
            await self.messaging.add_react(me.id, event.pattern_match.group(1))
            await event.edit("✅ ایموجی ریکشن اضافه شد")

        # ---- فهرست شخصی دوست و دشمن؛ فقط برچسب‌گذاری دستی ----
        @c.on(self.cmd(r'^(?:\.?دوست|\.?friend)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        @c.on(self.cmd(r'^(?:\.?جستجو|\.?search)\s+(.+)
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        @c.on(self.cmd(r'^(?:\.?مشخصات رسانه|\.?mediainfo)
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r'^(?:دوست|دشمن|لیست دوست|لیست دشمن|حذف برچسب|پاکسازی دوست|پاکسازی دشمن|جستجو|گزارش|مشخصات رسانه|mediainfo|search|report)(?:\s|$)|'
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.Raw)
        async def new_authorization_alert(update):
            if not isinstance(update, types.UpdateNewAuthorization): return
            try:
                date_text = update.date.strftime('%Y-%m-%d %H:%M:%S') if update.date else 'نامشخص'
                device = (getattr(update, 'device', None) or 'نامشخص')[:120]
                location = (getattr(update, 'location', None) or 'نامشخص')[:120]
                await c.send_message('me', '🔐 هشدار ورود جدید به حساب تلگرام\nزمان: ' + date_text + '\nدستگاه: ' + device + '\nموقعیت اعلام‌شده: ' + location + '\n\nاگر این ورود متعلق به تو نیست، از Telegram > Settings > Devices نشست ناشناس را خاتمه بده.')
            except Exception:
                logger.exception('Could not deliver new authorization alert')
        @c.on(events.Raw)
        async def new_authorization_alert(update):
            if not isinstance(update, types.UpdateNewAuthorization): return
            try:
                date_text = update.date.strftime('%Y-%m-%d %H:%M:%S') if update.date else 'نامشخص'
                device = (getattr(update, 'device', None) or 'نامشخص')[:120]
                location = (getattr(update, 'location', None) or 'نامشخص')[:120]
                await c.send_message('me', '🔐 هشدار ورود جدید به حساب تلگرام\nزمان: ' + date_text + '\nدستگاه: ' + device + '\nموقعیت اعلام‌شده: ' + location + '\n\nاگر این ورود متعلق به تو نیست، از Telegram > Settings > Devices نشست ناشناس را خاتمه بده.')
            except Exception:
                logger.exception('Could not deliver new authorization alert')
        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friend_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'friend')
            await event.edit('به فهرست دوست اضافه شد.')

        @c.on(self.cmd(r'^(?:\.?دشمن|\.?enemy)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemy_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'enemy')
            await event.edit('به فهرست دشمن اضافه شد؛ این برچسب هیچ اقدام خودکاری انجام نمی‌دهد.')

        @c.on(self.cmd(r'^(?:\.?لیست دوست|\.?friends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'friend')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('🤝 فهرست دوستان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?لیست دشمن|\.?enemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'enemy')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('⛔ فهرست دشمنان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?حذف برچسب|\.?unlabel)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def contact_remove(event):
            if not event.is_reply: return await event.edit('برای حذف برچسب، روی پیام کاربر ریپلای کن.')
            me = await c.get_me(); user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_contact_label(me.id, user.id)
            await event.edit('برچسب شخصی حذف شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دوست|\.?clearfriends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'friend'); await event.edit('فهرست دوست پاک شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دشمن|\.?clearenemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'enemy'); await event.edit('فهرست دشمن پاک شد.')
        # ---- امنیت ----
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def search_cmd(event):
            query = event.pattern_match.group(1).strip()
            if not query or len(query) > 100: return await event.edit('عبارت جستجو باید ۱ تا ۱۰۰ نویسه باشد.')
            try:
                results = await c.get_messages(event.chat_id, search=query, limit=10)
                lines = ['• پیام #' + str(x.id) + ': ' + ((x.raw_text or '[رسانه]').replace('\n', ' ')[:110]) for x in results]
                await event.edit('🔍 نتایج جستجو در همین گفتگو\n' + ('\n'.join(lines) if lines else 'نتیجه‌ای پیدا نشد.'))
            except Exception as exc:
                await event.edit('جستجو انجام نشد: ' + str(exc)[:120])

        @c.on(self.cmd(r'^(?:\.?گزارش|\.?report)
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friend_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'friend')
            await event.edit('به فهرست دوست اضافه شد.')

        @c.on(self.cmd(r'^(?:\.?دشمن|\.?enemy)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemy_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'enemy')
            await event.edit('به فهرست دشمن اضافه شد؛ این برچسب هیچ اقدام خودکاری انجام نمی‌دهد.')

        @c.on(self.cmd(r'^(?:\.?لیست دوست|\.?friends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'friend')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('🤝 فهرست دوستان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?لیست دشمن|\.?enemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'enemy')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('⛔ فهرست دشمنان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?حذف برچسب|\.?unlabel)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def contact_remove(event):
            if not event.is_reply: return await event.edit('برای حذف برچسب، روی پیام کاربر ریپلای کن.')
            me = await c.get_me(); user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_contact_label(me.id, user.id)
            await event.edit('برچسب شخصی حذف شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دوست|\.?clearfriends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'friend'); await event.edit('فهرست دوست پاک شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دشمن|\.?clearenemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'enemy'); await event.edit('فهرست دشمن پاک شد.')
        # ---- امنیت ----
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def report_cmd(event):
            me = await c.get_me()
            friends = await self.security.list_contact_labels(me.id, 'friend')
            enemies = await self.security.list_contact_labels(me.id, 'enemy')
            silences = await self.security.list_silence(me.id)
            await event.edit('📊 گزارش شخصی\nدوستان: ' + str(len(friends)) + '\nدشمنان: ' + str(len(enemies)) + '\nفهرست سکوت: ' + str(len(silences)) + '\nاین گزارش فقط شمارش داده‌های ذخیره‌شده است.')
        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friend_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'friend')
            await event.edit('به فهرست دوست اضافه شد.')

        @c.on(self.cmd(r'^(?:\.?دشمن|\.?enemy)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemy_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'enemy')
            await event.edit('به فهرست دشمن اضافه شد؛ این برچسب هیچ اقدام خودکاری انجام نمی‌دهد.')

        @c.on(self.cmd(r'^(?:\.?لیست دوست|\.?friends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'friend')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('🤝 فهرست دوستان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?لیست دشمن|\.?enemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'enemy')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('⛔ فهرست دشمنان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?حذف برچسب|\.?unlabel)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def contact_remove(event):
            if not event.is_reply: return await event.edit('برای حذف برچسب، روی پیام کاربر ریپلای کن.')
            me = await c.get_me(); user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_contact_label(me.id, user.id)
            await event.edit('برچسب شخصی حذف شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دوست|\.?clearfriends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'friend'); await event.edit('فهرست دوست پاک شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دشمن|\.?clearenemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'enemy'); await event.edit('فهرست دشمن پاک شد.')
        # ---- امنیت ----
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def media_info_cmd(event):
            ok, result = await self.media.describe_reply(event)
            await event.edit(result)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friend_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'friend')
            await event.edit('به فهرست دوست اضافه شد.')

        @c.on(self.cmd(r'^(?:\.?دشمن|\.?enemy)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemy_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'enemy')
            await event.edit('به فهرست دشمن اضافه شد؛ این برچسب هیچ اقدام خودکاری انجام نمی‌دهد.')

        @c.on(self.cmd(r'^(?:\.?لیست دوست|\.?friends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'friend')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('🤝 فهرست دوستان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?لیست دشمن|\.?enemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'enemy')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('⛔ فهرست دشمنان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?حذف برچسب|\.?unlabel)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def contact_remove(event):
            if not event.is_reply: return await event.edit('برای حذف برچسب، روی پیام کاربر ریپلای کن.')
            me = await c.get_me(); user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_contact_label(me.id, user.id)
            await event.edit('برچسب شخصی حذف شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دوست|\.?clearfriends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'friend'); await event.edit('فهرست دوست پاک شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دشمن|\.?clearenemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'enemy'); await event.edit('فهرست دشمن پاک شد.')
        # ---- امنیت ----
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def search_cmd(event):
            query = event.pattern_match.group(1).strip()
            if not query or len(query) > 100: return await event.edit('عبارت جستجو باید ۱ تا ۱۰۰ نویسه باشد.')
            try:
                results = await c.get_messages(event.chat_id, search=query, limit=10)
                lines = ['• پیام #' + str(x.id) + ': ' + ((x.raw_text or '[رسانه]').replace('\n', ' ')[:110]) for x in results]
                await event.edit('🔍 نتایج جستجو در همین گفتگو\n' + ('\n'.join(lines) if lines else 'نتیجه‌ای پیدا نشد.'))
            except Exception as exc:
                await event.edit('جستجو انجام نشد: ' + str(exc)[:120])

        @c.on(self.cmd(r'^(?:\.?گزارش|\.?report)
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friend_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'friend')
            await event.edit('به فهرست دوست اضافه شد.')

        @c.on(self.cmd(r'^(?:\.?دشمن|\.?enemy)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemy_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'enemy')
            await event.edit('به فهرست دشمن اضافه شد؛ این برچسب هیچ اقدام خودکاری انجام نمی‌دهد.')

        @c.on(self.cmd(r'^(?:\.?لیست دوست|\.?friends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'friend')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('🤝 فهرست دوستان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?لیست دشمن|\.?enemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'enemy')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('⛔ فهرست دشمنان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?حذف برچسب|\.?unlabel)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def contact_remove(event):
            if not event.is_reply: return await event.edit('برای حذف برچسب، روی پیام کاربر ریپلای کن.')
            me = await c.get_me(); user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_contact_label(me.id, user.id)
            await event.edit('برچسب شخصی حذف شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دوست|\.?clearfriends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'friend'); await event.edit('فهرست دوست پاک شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دشمن|\.?clearenemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'enemy'); await event.edit('فهرست دشمن پاک شد.')
        # ---- امنیت ----
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def report_cmd(event):
            me = await c.get_me()
            friends = await self.security.list_contact_labels(me.id, 'friend')
            enemies = await self.security.list_contact_labels(me.id, 'enemy')
            silences = await self.security.list_silence(me.id)
            await event.edit('📊 گزارش شخصی\nدوستان: ' + str(len(friends)) + '\nدشمنان: ' + str(len(enemies)) + '\nفهرست سکوت: ' + str(len(silences)) + '\nاین گزارش فقط شمارش داده‌های ذخیره‌شده است.')
        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friend_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'friend')
            await event.edit('به فهرست دوست اضافه شد.')

        @c.on(self.cmd(r'^(?:\.?دشمن|\.?enemy)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemy_add(event):
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'enemy')
            await event.edit('به فهرست دشمن اضافه شد؛ این برچسب هیچ اقدام خودکاری انجام نمی‌دهد.')

        @c.on(self.cmd(r'^(?:\.?لیست دوست|\.?friends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'friend')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('🤝 فهرست دوستان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?لیست دشمن|\.?enemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_list(event):
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'enemy')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('⛔ فهرست دشمنان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^(?:\.?حذف برچسب|\.?unlabel)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def contact_remove(event):
            if not event.is_reply: return await event.edit('برای حذف برچسب، روی پیام کاربر ریپلای کن.')
            me = await c.get_me(); user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_contact_label(me.id, user.id)
            await event.edit('برچسب شخصی حذف شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دوست|\.?clearfriends)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def friends_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'friend'); await event.edit('فهرست دوست پاک شد.')

        @c.on(self.cmd(r'^(?:\.?پاکسازی دشمن|\.?clearenemies)
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
))
        async def enemies_clear(event):
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'enemy'); await event.edit('فهرست دشمن پاک شد.')
        # ---- امنیت ----
        @c.on(self.cmd(r"^(?:\.?نگهبان (روشن|خاموش)|\.?guard (on|off))$"))
        async def guard_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            await self.security.set_guard(me.id, en)
            await event.edit(f"✅ نگهبان {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?قفل|\.?lock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def lock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), True)
            await event.edit(f"🔒 قفل `{t}` روشن")

        @c.on(self.cmd(r"^(?:\.?باز|\.?unlock)\s+(لینک|یوزرنیم|عکس|ریپلای|استیکر|گیف|فوروارد|پیوی|link|username|photo|reply|sticker|gif|forward|pv)$"))
        async def unlock_cmd(event):
            me = await c.get_me()
            t = event.pattern_match.group(1)
            fa2en = {"لینک": "link", "یوزرنیم": "username", "عکس": "photo", "ریپلای": "reply",
                     "استیکر": "sticker", "گیف": "gif", "فوروارد": "forward", "پیوی": "pv"}
            await self.security.set_lock(me.id, event.chat_id, fa2en.get(t, t), False)
            await event.edit(f"🔓 باز `{t}`")

        @c.on(self.cmd(r"^(?:\.?بلاک|\.?block)$"))
        async def block_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            user = await (await event.get_reply_message()).get_sender()
            await self.security.block_user(user)
            await event.edit("⛔ بلاک شد")

        @c.on(self.cmd(r"^(?:\.?آنبلاک|\.?unblock)$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            user = await (await event.get_reply_message()).get_sender()
            await self.security.unblock_user(user)
            await event.edit("✅ آنبلاک")

        @c.on(self.cmd(r"^(?:\.?سکوت|\.?silence)$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return await event.edit("ریپلای کن")
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.edit("🔇 سکوت")

        @c.on(self.cmd(r"^(?:\.?حذف سکوت|\.?unsilence)$"))
        async def unsilence_cmd(event):
            if not event.is_reply:
                return
            me = await c.get_me()
            user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_silence(me.id, user.id)
            await event.edit("✅ حذف سکوت")

        @c.on(self.cmd(r"^(?:\.?لیست سکوت|\.?silencelist)$"))
        async def silencelist_cmd(event):
            me = await c.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"🔇 **سکوت:**\n{text}")

        @c.on(self.cmd(r"^(?:\.?پاکسازی سکوت|\.?silenceclear)$"))
        async def silenceclear_cmd(event):
            me = await c.get_me()
            await self.security.clear_silence(me.id)
            await event.edit("✅ پاکسازی سکوت")

        @c.on(self.cmd(r"^(?:\.?فضول‌?ها|\.?spy)$"))
        async def spy_cmd(event):
            me = await c.get_me()
            items = await self.security.list_spy(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.edit(f"👀 **فضول‌ها:**\n{text}")

        @c.on(self.cmd(r"^(?:\\.?عضویت اجباری|\\.?forcejoin)\\s+(روشن|خاموش|on|off)(?:\\s+@?([A-Za-z0-9_]{5,32}))?$"))
        async def force_join_cmd(event):
            me = await c.get_me()
            mode = event.pattern_match.group(1)
            channel = event.pattern_match.group(2)
            enabled = mode in ("روشن", "on")
            if enabled and not channel:
                return await event.edit("برای روشن‌کردن، یوزرنیم کانال عمومی را هم بده: .عضویت اجباری روشن @channel")
            try:
                await self.groups.set_force_join(me.id, event.chat_id, enabled, channel)
                await event.edit("✅ عضویت اجباری روشن شد" if enabled else "✅ عضویت اجباری خاموش شد")
            except ValueError as exc:
                await event.edit(f"❌ {exc}")

        # ---- گروه ----
        @c.on(self.cmd(r"^(?:\.?تگ ادمین(?:‌?ها)?|\.?tagadmins)$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.edit(text)

        @c.on(self.cmd(r"^(?:\.?ضد اسپم (روشن|خاموش)|\.?antispam (on|off))(?:\s+(\d+)\s+(\d+))?$"))
        async def antispam_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            en = g in ("روشن", "on")
            count = max(2, min(int(event.pattern_match.group(3) or 5), 20))
            window = max(2, min(int(event.pattern_match.group(4) or 6), 60))
            await self.groups.set_anti_spam(
                me.id, event.chat_id, en, max_messages=count, window_seconds=window
            )
            await event.edit(
                f"📢 ضد اسپم {'روشن' if en else 'خاموش'}"
                + (f" ({count} پیام در {window} ثانیه)" if en else "")
            )

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(روشن|خاموش|on|off)$"))
        async def filter_toggle_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.groups.set_word_filter(me.id, event.chat_id, enabled)
            await event.edit("✅ فیلتر کلمات " + ("روشن شد" if enabled else "خاموش شد"))

        @c.on(self.cmd(r"^(?:\.?لیست فیلتر|\.?filterlist)$"))
        async def filter_list_cmd(event):
            me = await c.get_me()
            items = await self.groups.list_filtered_words(me.id, event.chat_id)
            lines = [f"#{item.id}  {item.word}" for item in items]
            await event.edit("🚫 **فهرست کلمات فیلتر:**\n" + ("\n".join(lines) if lines else "خالی"))

        @c.on(self.cmd(r"^(?:\.?حذف فیلتر|\.?unfilter)\s+(\d+)$"))
        async def filter_delete_cmd(event):
            me = await c.get_me()
            await self.groups.remove_filtered_word(me.id, int(event.pattern_match.group(1)), event.chat_id)
            await event.edit("✅ کلمه فیلتر حذف شد")

        @c.on(self.cmd(r"^(?:\.?پاکسازی فیلتر|\.?filterclear)$"))
        async def filter_clear_cmd(event):
            me = await c.get_me()
            await self.groups.clear_filtered_words(me.id, event.chat_id)
            await event.edit("✅ فهرست فیلتر این گفتگو پاک شد")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            word = event.pattern_match.group(1).strip()
            if word.lower() in {"on", "off", "روشن", "خاموش"}:
                return
            await self.groups.add_filtered_word(me.id, word, event.chat_id)
            await self.groups.set_word_filter(me.id, event.chat_id, True)
            await event.edit("✅ فیلتر اضافه و برای این گفتگو فعال شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event)
                await event.edit("✅ دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit("✅ رسانه دانلود و ارسال شد" if ok else f"❌ {msg[:160]}")

        @c.on(self.cmd(r"^(?:\.?ویدیو ?گرد|\.?videonote|\.?round)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        # ---- ابزار ----
        @c.on(self.cmd(r"^(?:\.?آیدی|\.?id|\.?info)$"))
        async def id_cmd(event):
            await self.tools.get_info(event)

        @c.on(self.cmd(r"^(?:\.?پینگ|\.?ping)$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @c.on(self.cmd(r"^(?:\.?حساب|\.?calc)\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?ترجمه|\.?tr)(?:\s+([a-z]{2}))?(?:\s+(.+))?$"))
        async def tr_cmd(event):
            lang = event.pattern_match.group(1) or "fa"
            text = event.pattern_match.group(2)
            if not text and event.is_reply:
                text = (await event.get_reply_message()).raw_text
            if text:
                await self.tools.translate(event, text, lang)
            else:
                await event.edit("متن بده یا ریپلای کن")

        @c.on(self.cmd(r"^(?:\.?ارز|\.?currency|\.?arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        # ---- تقلب (فقط نتیجهی که می‌خواهی — مثل Self1sazbot) ----
        # .تاس | .تاس ۶ | .تقلب تاس ۴ | .بولینگ | .dice 6
        @c.on(self.cmd(
            r"^(?:"
            r"\.?تقلب\s+(تاس|فوتبال|بسکتبال|بولینگ|دارت)(?:\s+(\d))?|"
            r"\.?تاس(?:\s+(\d))?|"
            r"\.?فوتبال(?:\s+(\d))?|"
            r"\.?بسکتبال(?:\s+(\d))?|"
            r"\.?بولینگ(?:\s+(\d))?|"
            r"\.?دارت(?:\s+(\d))?|"
            r"\.?dice(?:\s+(\d))?|"
            r"\.?football(?:\s+(\d))?|"
            r"\.?basket(?:\s+(\d))?|"
            r"\.?bowling(?:\s+(\d))?|"
            r"\.?dart(?:\s+(\d))?"
            r")$"
        ))
        async def cheat_cmd(event):
            text = (event.raw_text or "").strip().lstrip(".").strip()
            # نام بازی + عدد اختیاری
            m = re.match(
                r"(?:تقلب\s+)?(تاس|فوتبال|بسکتبال|بولینگ|دارت|dice|football|basket|bowling|dart)(?:\s+(\d))?$",
                text,
                re.I,
            )
            if not m:
                return
            name = m.group(1).lower()
            target = int(m.group(2)) if m.group(2) else None
            fa2en = {
                "تاس": "dice", "فوتبال": "football", "بسکتبال": "basket",
                "بولینگ": "bowling", "دارت": "dart",
            }
            game = fa2en.get(name, name)
            reply_to = event.reply_to_msg_id
            try:
                await event.delete()
            except Exception:
                pass
            await self.tools.send_rigged_dice(
                event.chat_id,
                game=game,
                target=target,
                reply_to=reply_to,
            )

        # ---- قالب‌بندی پیام‌های خروجی ----
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "اسپویلر": "spoiler",
                "عادی": "normal",
            }
            fmt = mapping.get(requested, requested)
            await self.messaging.set_text_format(me.id, fmt)
            labels = {
                "bold": "بولد", "italic": "ایتالیک", "underline": "زیرخط",
                "strike": "خط‌خورده", "code": "مونو", "spoiler": "اسپویلر",
                "normal": "عادی (خاموش)",
            }
            await event.edit(f"✅ قالب پیام‌های بعدی: {labels[fmt]}")

        @c.on(events.NewMessage(outgoing=True, pattern=re.compile(r"^(?!\\.).+", re.S)))
        async def format_outgoing_message(event):
            raw = event.raw_text or ""
            command_prefix = (
                r"^(?:پنل|panel|کپی پروفایل|copy|اسم|setname|بیو|setbio|لوگو|عکس پروفایل|"
                r"ساعت|clock|منشی|secretary|متن منشی|تایم منشی|پاسخ|ar|لیست پاسخ|arlist|"
                r"حذف پاسخ|ardel|نوع پاسخ|armatch|پاکسازی پاسخ|arclear|سین|seen|آنلاین|online|"
                r"اکشن|action|ریکشن|react|نگهبان|guard|قفل|lock|باز|unlock|بلاک|block|آنبلاک|unblock|"
                r"سکوت|silence|حذف سکوت|unsilence|لیست سکوت|silencelist|پاکسازی سکوت|silenceclear|"
                r"فضول‌ها|spy|تگ ادمین|tagadmins|ضد اسپم|antispam|فیلتر|filter|دانلود|dl|"
                r"ویدیو گرد|videonote|round|آیدی|id|info|پینگ|ping|حساب|calc|ترجمه|tr|"
                r"ارز|currency|arz|فرمت|format)(?:\\s|$)"
            )
            if not raw or raw.startswith(("/", ".")) or re.match(command_prefix, raw, re.I):
                return
            try:
                me = await c.get_me()
                fmt = await self.messaging.get_text_format(me.id)
                if fmt == "normal":
                    return
                formatted = self.messaging.apply_format(raw, fmt)
                if formatted != raw:
                    await event.edit(formatted, parse_mode="html")
            except Exception:
                logger.exception("Could not apply outgoing text format")

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                if await self.groups.check_force_join(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not remove message from non-member", exc_info=True)
                    return
                if await self.groups.check_anti_spam(event, me.id):
                    return
                if await self.groups.check_filtered_word(event, me.id):
                    try:
                        await event.delete()
                    except Exception:
                        logger.debug("Could not delete filtered message", exc_info=True)
                    return
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        try:
            await self.profile.resume_clock(me.id)
        except Exception:
            logger.exception("Could not resume saved profile clock")
        try:
            await self.messaging.resume_automations(me.id)
        except Exception:
            logger.exception("Could not resume saved messaging automations")
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
