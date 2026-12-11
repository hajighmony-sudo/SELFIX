"""
Self Client - هسته اصلی
دستورات با نقطه `.` — فارسی + انگلیسی (سبک tgself)
"""
import asyncio
import json
import logging
import re
from telethon import TelegramClient, events, functions, types
from telethon.sessions import StringSession
from sqlalchemy import select
from config.settings import settings
from database.db import init_db, AsyncSessionLocal
from database.models import (
    ContactLabel, SilenceList, GroupSettings, FilteredWord, SelfbotTask,
    UserSettings, AutomationSettings,
)
from services.profile import ProfileService
from services.messaging import MessagingService
from services.security import SecurityService
from services.groups import GroupsService
from services.media import MediaService
from services.tools import ToolsService
from services.utility import UtilityService, parse_duration
from services.ai import AIService, SPECIALISTS
from services.text_tools import decode_base64, encode_base64, pretty_json, sha256_text, text_statistics
from services.cloudflare_sync import CloudflareSyncService
from services.runtime_control import is_runtime_enabled, set_runtime_enabled

logger = logging.getLogger(__name__)

FORCE_JOIN_COMMAND_PATTERN = r"^(?:\.?عضویت اجباری|\.?forcejoin)\s+(روشن|خاموش|on|off)(?:\s+@?([A-Za-z0-9_]{5,32}))?$"
REPORT_COMMAND_PATTERN = r"^\.?گزارش$"


class SelfBot:
    def __init__(self, session_string: str = None):
        if not settings.API_ID or not settings.API_HASH:
            raise RuntimeError("برای اجرای حساب شخصی، API_ID و API_HASH باید در محیط اجرا تنظیم شوند.")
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
        self.utility = UtilityService(self.client)
        self.ai = AIService()
        self.cloudflare_sync = CloudflareSyncService()
        self.cloudflare_task = None
        self.timer_task = None
        self.control_task = None
        self._runtime_paused = False
        self.owner_id = None  # resolved from the authenticated Telegram session

    def cmd(self, pattern: str):
        return events.NewMessage(outgoing=True, pattern=re.compile(pattern, re.S | re.I))

    def register_handlers(self):
        c = self.client

        # ---- دروازه سراسری رویدادها ----
        # اتصال تلگرام باز می‌ماند تا پس از /start در هلپر، سلف بدون ورود مجدد فعال شود.
        @c.on(events.NewMessage)
        async def runtime_guard(event):
            if not await is_runtime_enabled(self.owner_id):
                raise events.StopPropagation

        # ---- خاموشی سراسری ----
        @c.on(self.cmd(r"^\.خاموشی$"))
        async def shutdown_handler(event):
            await event.edit("⏸ سلف همین حساب خاموش شد؛ حساب‌های دیگر تغییری نمی‌کنند. برای روشن‌کردن دوباره /start را در ربات هلپر بفرست.")
            await set_runtime_enabled(False, self.owner_id)

        # ---- پنل ----
        @c.on(self.cmd(r"^(?:\.?پنل|\.?panel)$"))
        async def panel_handler(event):
            """Send the actual helper inline panel into the current chat."""
            helper_username = (settings.HELPER_USERNAME or "").strip().lstrip("@")
            if not helper_username:
                return await event.edit(
                    "⚠️ نام کاربری هلپر تنظیم نشده است. مقدار HELPER_USERNAME را در محیط اجرا وارد کن."
                )
            try:
                results = await c.inline_query(helper_username, "/panel")
                if not results:
                    return await event.edit(
                        "⚠️ پنل Inline دریافت نشد. Inline Mode ربات هلپر را در BotFather فعال کن و دوباره تلاش کن."
                    )
                await results[0].click(event.chat_id)
                try:
                    await event.delete()
                except Exception:
                    logger.debug("Could not remove panel trigger message", exc_info=True)
            except Exception:
                logger.exception("Could not open helper inline panel")
                await event.edit(
                    "❌ ارسال پنل انجام نشد. اتصال هلپر، Inline Mode و HELPER_USERNAME را بررسی کن."
                )

        # ---- دستگاه‌ها و نشست‌های فعال (فقط‌خواندنی) ----
        @c.on(self.cmd(r"^(?:\.devices|\.?دستگاه‌ها)$"))
        async def devices_cmd(event):
            try:
                result = await c(functions.account.GetAuthorizationsRequest())
                authorizations = list(getattr(result, "authorizations", []) or [])
                authorizations.sort(
                    key=lambda item: (bool(getattr(item, "current", False)),
                                      getattr(item, "date_active", None).timestamp()
                                      if getattr(item, "date_active", None) else 0),
                    reverse=True,
                )
                lines = ["📱 نشست‌ها و دستگاه‌های حساب", ""]
                for item in authorizations[:20]:
                    current = " • دستگاه فعلی" if getattr(item, "current", False) else ""
                    device = str(getattr(item, "device_model", None) or "دستگاه نامشخص")[:80]
                    platform_name = str(getattr(item, "platform", None) or "")[:50]
                    app = str(getattr(item, "app_name", None) or "برنامه نامشخص")[:60]
                    version = str(getattr(item, "app_version", None) or "")[:30]
                    active = getattr(item, "date_active", None)
                    active_text = active.strftime("%Y-%m-%d %H:%M UTC") if active else "نامشخص"
                    lines.append(f"• {device}{current}\n  {platform_name} | {app} {version}\n  آخرین فعالیت: {active_text}")
                if not authorizations:
                    lines.append("نشستی برای نمایش پیدا نشد.")
                lines.extend(["", "برای قطع نشست ناشناس، از Telegram → Settings → Devices استفاده کن."])
                await event.edit("\n".join(lines), parse_mode=None)
            except Exception:
                logger.exception("Could not list Telegram authorizations")
                await event.edit("❌ دریافت فهرست دستگاه‌ها ناموفق بود؛ بعداً دوباره تلاش کن.")

        # ---- گزارش زنده وضعیت سلف ----
        @c.on(self.cmd(r"^\.وضعیت سلف$"))
        async def live_status_cmd(event):
            me = await c.get_me()
            runtime_enabled = await is_runtime_enabled(me.id)
            async with AsyncSessionLocal() as session:
                user_result = await session.execute(
                    select(UserSettings).where(UserSettings.user_id == me.id)
                )
                user_settings = user_result.scalar_one_or_none()
                automation_result = await session.execute(
                    select(AutomationSettings).where(AutomationSettings.user_id == me.id)
                )
                automation = automation_result.scalar_one_or_none()
                group_result = await session.execute(
                    select(GroupSettings).where(GroupSettings.user_id == me.id)
                )
                groups = list(group_result.scalars().all())
                task_result = await session.execute(
                    select(SelfbotTask).where(
                        SelfbotTask.owner_id == me.id,
                        SelfbotTask.status.in_(["pending", "running"]),
                    )
                )
                active_tasks = len(task_result.scalars().all())

            ai_status = await self.ai.status(me.id)
            try:
                clock = await self.profile.get_clock_status(me.id)
                clock_enabled = bool(clock.get("enabled"))
            except Exception:
                clock_enabled = False

            lines = [
                "🩺 گزارش زنده SELFIX",
                f"حساب: {me.first_name or 'بدون نام'}",
                f"شناسه: {me.id}",
                f"اتصال تلگرام: {'🟢 برقرار' if c.is_connected() else '🔴 قطع'}",
                f"اجرای امکانات: {'🟢 روشن' if runtime_enabled else '⏸ خاموش'}",
                "",
                "پروفایل و پیام‌رسانی:",
                f"ساعت زنده: {'روشن' if clock_enabled else 'خاموش'}",
                f"منشی: {'روشن' if user_settings and user_settings.secretary_enabled else 'خاموش'}",
                f"سین خودکار: {'روشن' if user_settings and user_settings.auto_seen_enabled else 'خاموش'}",
                f"همیشه آنلاین: {'روشن' if user_settings and user_settings.always_online else 'خاموش'}",
                f"پاسخ خودکار: {'روشن' if automation and automation.auto_reply_enabled else 'خاموش'}",
                f"ری‌اکشن خودکار: {'روشن' if automation and automation.auto_react_enabled else 'خاموش'}",
                "",
                "گروه‌ها:",
                f"گروه‌های دارای تنظیم: {len(groups)}",
                f"ضداسپم فعال: {sum(bool(item.anti_spam) for item in groups)}",
                f"فیلتر واژه فعال: {sum(bool(item.word_filter) for item in groups)}",
                f"عضویت اجباری فعال: {sum(bool(item.force_join) for item in groups)}",
                "",
                f"هوش مصنوعی: {'روشن' if ai_status['enabled'] else 'خاموش'}",
                f"ارائه‌دهنده فعال: {ai_status['active_provider'] or 'تنظیم نشده'}",
                f"کارهای در صف: {active_tasks}",
                "",
                "این گزارش از داخل پردازش متصل سلف ساخته شده است؛ روشن‌بودن یک گزینه به معنی اجرای موفق آن در همه گفتگوها نیست.",
            ]
            await event.edit("\n".join(lines), parse_mode=None)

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

        @c.on(self.cmd(r"^(?:\.?اکشن|\.?action)\s+(تایپ|ویس|گرد|ویدیوگرد|عکس|ویدیو|سند|استیکر|بازی|خاموش|typing|voice|round|photo|video|doc|sticker|game|off)$"))
        async def action_cmd(event):
            me = await c.get_me()
            act = event.pattern_match.group(1)
            mapping = {"تایپ": "typing", "ویس": "record_voice", "گرد": "record_round", "ویدیوگرد": "record_round",
                       "عکس": "upload_photo", "ویدیو": "upload_video", "سند": "upload_document",
                       "استیکر": "choose_sticker", "بازی": "game", "خاموش": "none", "off": "none"}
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

        # ---- فهرست شخصی دوست و دشمن ----
        @c.on(self.cmd(r'^\.?دوست'))
        async def friend_add(event):
            if event.raw_text.strip().lstrip('.') != 'دوست': return
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me(); user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'friend')
            await event.edit('به فهرست دوست اضافه شد.')

        @c.on(self.cmd(r'^\.?دشمن'))
        async def enemy_add(event):
            if event.raw_text.strip().lstrip('.') != 'دشمن': return
            if not event.is_reply: return await event.edit('برای افزودن، روی پیام کاربر ریپلای کن.')
            me = await c.get_me(); user = await (await event.get_reply_message()).get_sender()
            if not user or user.bot or user.id == me.id: return await event.edit('این کاربر قابل افزودن نیست.')
            await self.security.set_contact_label(me.id, user.id, user.first_name, 'enemy')
            await event.edit('به فهرست دشمن اضافه شد؛ این برچسب هیچ اقدام خودکاری انجام نمی‌دهد.')

        @c.on(self.cmd(r'^\.?لیست دوست'))
        async def friends_list(event):
            if event.raw_text.strip().lstrip('.') != 'لیست دوست': return
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'friend')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('🤝 فهرست دوستان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^\.?لیست دشمن'))
        async def enemies_list(event):
            if event.raw_text.strip().lstrip('.') != 'لیست دشمن': return
            me = await c.get_me(); items = await self.security.list_contact_labels(me.id, 'enemy')
            lines = ['• ' + (x.target_name or str(x.target_id)) + ' (' + str(x.target_id) + ')' for x in items]
            await event.edit('⛔ فهرست دشمنان\n' + ('\n'.join(lines) if lines else 'خالی'))

        @c.on(self.cmd(r'^\.?حذف برچسب'))
        async def contact_remove(event):
            if event.raw_text.strip().lstrip('.') != 'حذف برچسب': return
            if not event.is_reply: return await event.edit('برای حذف برچسب، روی پیام کاربر ریپلای کن.')
            me = await c.get_me(); user = await (await event.get_reply_message()).get_sender()
            await self.security.remove_contact_label(me.id, user.id)
            await event.edit('برچسب شخصی حذف شد.')

        @c.on(self.cmd(r'^\.?پاکسازی دوست'))
        async def friends_clear(event):
            if event.raw_text.strip().lstrip('.') != 'پاکسازی دوست': return
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'friend'); await event.edit('فهرست دوست پاک شد.')

        @c.on(self.cmd(r'^\.?پاکسازی دشمن'))
        async def enemies_clear(event):
            if event.raw_text.strip().lstrip('.') != 'پاکسازی دشمن': return
            me = await c.get_me(); await self.security.clear_contact_labels(me.id, 'enemy'); await event.edit('فهرست دشمن پاک شد.')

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

        @c.on(self.cmd(FORCE_JOIN_COMMAND_PATTERN))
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

        @c.on(self.cmd(r"^(?:\.?هشدار ورود|\.?loginalert)\s+(روشن|خاموش|on|off)$"))
        async def login_alert_cmd(event):
            me = await c.get_me()
            value = event.pattern_match.group(1)
            enabled = value in ("روشن", "on")
            await self.security.set_login_alerts(me.id, enabled)
            await event.edit("🔐 هشدار ورود جدید " + ("روشن شد" if enabled else "خاموش شد"))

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

        @c.on(self.cmd(r'^\.?جستجو'))
        async def search_cmd(event):
            raw = event.raw_text.strip()
            query = raw.split(maxsplit=1)[1].strip() if len(raw.split(maxsplit=1)) > 1 else ''
            if not query or len(query) > 100: return await event.edit('عبارت جستجو باید ۱ تا ۱۰۰ نویسه باشد.')
            try:
                results = await c.get_messages(event.chat_id, search=query, limit=10)
                lines = ['• پیام #' + str(x.id) + ': ' + ((x.raw_text or '[رسانه]').replace('\n', ' ')[:110]) for x in results]
                await event.edit('🔍 نتایج جستجو در همین گفتگو\n' + ('\n'.join(lines) if lines else 'نتیجه‌ای پیدا نشد.'))
            except Exception as exc:
                await event.edit('جستجو انجام نشد: ' + str(exc)[:120])

        @c.on(self.cmd(REPORT_COMMAND_PATTERN))
        async def report_cmd(event):
            if event.raw_text.strip().lstrip('.') != 'گزارش': return
            me = await c.get_me()
            async with AsyncSessionLocal() as session:
                friends = (await session.execute(select(ContactLabel).where(ContactLabel.user_id == me.id, ContactLabel.label == "friend"))).scalars().all()
                enemies = (await session.execute(select(ContactLabel).where(ContactLabel.user_id == me.id, ContactLabel.label == "enemy"))).scalars().all()
                silences = (await session.execute(select(SilenceList).where(SilenceList.user_id == me.id))).scalars().all()
                groups = (await session.execute(select(GroupSettings).where(GroupSettings.user_id == me.id))).scalars().all()
                filters = (await session.execute(select(FilteredWord).where(FilteredWord.user_id == me.id))).scalars().all()
            await event.edit(
                "📊 گزارش شخصی\n"
                f"دوستان: {len(friends)}\nدشمنان: {len(enemies)}\nفهرست سکوت: {len(silences)}\n"
                f"گروه‌های دارای تنظیم: {len(groups)}\n"
                f"ضداسپم فعال: {sum(bool(x.anti_spam) for x in groups)}\n"
                f"عضویت اجباری فعال: {sum(bool(x.force_join) for x in groups)}\n"
                f"فیلتر فعال: {sum(bool(x.word_filter) for x in groups)}\n"
                f"واژه‌های ثبت‌شده: {len(filters)}\n"
                "این گزارش فقط شمارش داده‌های ذخیره‌شده است و فعالیت افراد را رصد نمی‌کند."
            )

        @c.on(self.cmd(r'^\.?مشخصات رسانه'))
        async def media_info_cmd(event):
            if event.raw_text.strip().lstrip('.') != 'مشخصات رسانه': return
            ok, result = await self.media.describe_reply(event)
            await event.edit(result)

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

        # ---- هوش مصنوعی اختیاری ----
        @c.on(self.cmd(r"^(?:\.?هوش|\.?ai)(?:\s+(.+))?$"))
        async def ai_command(event):
            me = await c.get_me()
            argument = (event.pattern_match.group(1) or "").strip()
            if argument in {"روشن", "on"}:
                await self.ai.set_enabled(me.id, True)
                return await event.edit("🤖 هوش مصنوعی روشن شد.")
            if argument in {"خاموش", "off"}:
                await self.ai.set_enabled(me.id, False)
                return await event.edit("🤖 هوش مصنوعی خاموش شد.")
            if argument in {"وضعیت", "status"}:
                status = await self.ai.status(me.id)
                configured = "، ".join(status["configured"]) or "هیچ‌کدام"
                return await event.edit(
                    f"وضعیت: {'روشن' if status['enabled'] else 'خاموش'}\n"
                    f"مدل فعال: {status['active_provider'] or 'تنظیم نشده'}\n"
                    f"مدل‌های متصل: {configured}"
                )
            if argument.startswith("حذف کلید ") or argument.startswith("remove key "):
                provider = argument.split(maxsplit=2)[2]
                try:
                    normalized_provider = self.ai.normalize_provider(provider)
                    if self.ai._environment_key(normalized_provider):
                        return await event.edit(
                            "این کلید از متغیر محیطی میزبان خوانده می‌شود و از داخل تلگرام حذف نمی‌شود. "
                            "برای لغو اتصال، متغیر مربوطه را از Secret Store یا فایل .env خصوصی میزبان پاک کن و سرویس را راه‌اندازی مجدد کن."
                        )
                    await self.ai.remove_provider(me.id, normalized_provider)
                    return await event.edit("🗑 کلید قدیمی ذخیره‌شده در دیتابیس حذف شد.")
                except Exception as exc:
                    return await event.edit("❌ " + str(exc)[:220])
            if argument in {"پاکسازی", "clear"}:
                await self.ai.clear_history(me.id, event.chat_id)
                return await event.edit("🧹 تاریخچه هوش مصنوعی این گفتگو پاک شد.")
            if argument.startswith("مدل ") or argument.startswith("model "):
                provider = argument.split(maxsplit=1)[1]
                try:
                    await self.ai.set_active_provider(me.id, provider)
                    return await event.edit("✅ مدل فعال هوش مصنوعی تغییر کرد.")
                except Exception as exc:
                    return await event.edit("❌ " + str(exc)[:220])
            prompt = argument
            if not prompt and event.is_reply:
                reply = await event.get_reply_message()
                prompt = (reply.raw_text or "").strip() if reply else ""
            if not prompt:
                return await event.edit(
                    "برای پرسش بنویس: .هوش متن درخواست\n"
                    "دستورات: .هوش وضعیت | .هوش مدل gemini | .هوش پاکسازی | .هوش خاموش"
                )
            try:
                await event.edit("🤖 در حال دریافت پاسخ...")
                answer = await self.ai.generate(me.id, event.chat_id, prompt)
                await event.edit(answer[:4000])
            except Exception as exc:
                await event.edit("❌ پاسخ هوش مصنوعی دریافت نشد: " + str(exc)[:260])

        @c.on(self.cmd(r"^(?:\.?متخصص)(?:\s+(برنامه‌نویسی|برنامه نویسی|کدنویسی|نویسندگی|ترجمه|آموزشی|عمومی|programming|writing|translation|study|general)\s+(.+))?$"))
        async def specialist_command(event):
            role_value = event.pattern_match.group(1)
            prompt = event.pattern_match.group(2)
            if not role_value or not prompt:
                return await event.edit(
                    "🧠 متخصص‌ها:\n"
                    ".متخصص برنامه‌نویسی درخواستت\n"
                    ".متخصص نویسندگی موضوعت\n"
                    ".متخصص ترجمه متن و زبان مقصد\n"
                    ".متخصص آموزشی سوالت\n"
                    ".متخصص عمومی درخواستت"
                )
            role_map = {
                "برنامه‌نویسی": "programming", "برنامه نویسی": "programming",
                "کدنویسی": "programming", "نویسندگی": "writing",
                "ترجمه": "translation", "آموزشی": "study", "عمومی": "general",
            }
            role = role_map.get(role_value, role_value)
            try:
                await event.edit("🧠 متخصص در حال بررسی درخواست...")
                answer = await self.ai.generate(
                    (await c.get_me()).id,
                    event.chat_id,
                    prompt,
                    system_prompt=SPECIALISTS[role],
                )
                await event.edit(answer[:4000])
            except Exception as exc:
                await event.edit("❌ متخصص اجرا نشد: " + str(exc)[:260])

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

        @c.on(self.cmd(r"^(?:\.?هوا|\.?weather)\s+(.+)$"))
        async def weather_cmd(event):
            city = event.pattern_match.group(1).strip()
            await self.tools.weather(event, city)


        # ---- ابزارهای متن (محلی و بدون ذخیره‌سازی ورودی) ----
        @c.on(self.cmd(r"^(?:\.?base64|\.?بیس64)\s+(encode|decode|رمزگذاری|رمزگشایی)\s+(.+)$"))
        async def base64_cmd(event):
            mode, value = event.pattern_match.group(1).lower(), event.pattern_match.group(2)
            try:
                result = encode_base64(value) if mode in {"encode", "رمزگذاری"} else decode_base64(value)
                await event.edit(result, parse_mode=None)
            except ValueError as exc:
                await event.edit("❌ " + str(exc), parse_mode=None)

        @c.on(self.cmd(r"^(?:\.?هش|\.?hash)\s+(.+)$"))
        async def hash_cmd(event):
            try:
                digest = sha256_text(event.pattern_match.group(1))
                await event.edit("SHA-256:\n" + digest, parse_mode=None)
            except ValueError as exc:
                await event.edit("❌ " + str(exc), parse_mode=None)

        @c.on(self.cmd(r"^(?:\.?آمار متن|\.?textstats)(?:\s+(.+))?$"))
        async def text_stats_cmd(event):
            value = event.pattern_match.group(1)
            if not value and event.is_reply:
                reply = await event.get_reply_message()
                value = (reply.raw_text or "") if reply else ""
            try:
                stats = text_statistics(value or "")
                await event.edit(
                    "📊 آمار متن\n"
                    f"نویسه‌ها: {stats['characters']}\n"
                    f"بدون فاصله: {stats['characters_without_spaces']}\n"
                    f"کلمه‌ها: {stats['words']}\n"
                    f"خطوط: {stats['lines']}",
                    parse_mode=None,
                )
            except ValueError as exc:
                await event.edit("❌ " + str(exc), parse_mode=None)

        @c.on(self.cmd(r"^(?:\.?json|\.?جیسون)(?:\s+(.+))?$"))
        async def json_format_cmd(event):
            value = event.pattern_match.group(1)
            if not value and event.is_reply:
                reply = await event.get_reply_message()
                value = (reply.raw_text or "") if reply else ""
            try:
                await event.edit(pretty_json(value or ""), parse_mode=None)
            except ValueError as exc:
                await event.edit("❌ " + str(exc), parse_mode=None)

        # ---- ابزارهای تکمیلی برگرفته از TelegramSelf ----
        @c.on(self.cmd(r"^(?:\.?تاریخ|\.?tarikh)$"))
        async def jalali_date_cmd(event):
            await self.utility.jalali_date(event)

        @c.on(self.cmd(r"^(?:\.?زمان|\.?time)\s+([A-Za-z0-9_+./-]+)$"))
        async def world_time_cmd(event):
            await self.utility.world_time(event, event.pattern_match.group(1))

        @c.on(self.cmd(r"^(?:\.?عدد تصادفی|\.?randnum)\s+(-?\d+)\s*[-,]\s*(-?\d+)$"))
        async def random_number_cmd(event):
            await self.utility.random_number(event, event.pattern_match.group(1), event.pattern_match.group(2))

        @c.on(self.cmd(r"^(?:\.?حافظه|\.?mem)$"))
        async def memory_cmd(event):
            await self.utility.memory_usage(event)

        @c.on(self.cmd(r"^(?:\.?تایمر|\.?newtimer)\s+(.+?)\s+((?:(?:[0-9۰-۹]+[smhd])|(?:[0-9۰-۹]+(?:ثانیه|دقیقه|ساعت|روز)))+)$"))
        async def create_timer_cmd(event):
            me = await c.get_me()
            name = event.pattern_match.group(1).strip()
            try:
                seconds = parse_duration(event.pattern_match.group(2).lower())
                timer = await self.utility.create_timer(me.id, event.chat_id, name, seconds)
                await event.edit(f"⏱ تایمر «{timer.name}» ثبت شد؛ مدت: {event.pattern_match.group(2)}")
            except ValueError as exc:
                await event.edit("❌ " + str(exc))

        @c.on(self.cmd(r"^(?:\.?حذف تایمر|\.?deltimer)\s+(.+)$"))
        async def delete_timer_cmd(event):
            me = await c.get_me()
            deleted = await self.utility.delete_timer(me.id, event.pattern_match.group(1).strip())
            await event.edit("✅ تایمر حذف شد" if deleted else "تایمری با این نام پیدا نشد.")

        @c.on(self.cmd(r"^(?:\.?تایمرها|\.?timers)$"))
        async def list_timers_cmd(event):
            me = await c.get_me()
            items = await self.utility.list_timers(me.id)
            if not items:
                return await event.edit("⏱ تایمر فعالی ثبت نشده است.")
            lines = [f"• {item.name} — {self.utility.remaining_text(item.due_at)}" for item in items]
            await event.edit("⏱ تایمرهای فعال\n" + "\n".join(lines))

        @c.on(self.cmd(r"^(?:\.?پاکسازی تایمرها|\.?clean timers)$"))
        async def clear_timers_cmd(event):
            me = await c.get_me()
            count = await self.utility.clear_timers(me.id)
            await event.edit(f"🧹 {count} تایمر حذف شد.")

        @c.on(self.cmd(r"^(?:\.?کیوآر|\.?qr)\s+(.+)$"))
        async def qr_cmd(event):
            await self.utility.create_qr(event, event.pattern_match.group(1).strip())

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
        @c.on(self.cmd(r"^(?:\.?فرمت|\.?format)\s+(بولد|ایتالیک|زیرخط|خطخورده|مونو|کد|اسپویلر|عادی|bold|italic|underline|strike|code|spoiler|normal)$"))
        async def text_format_cmd(event):
            me = await c.get_me()
            requested = event.pattern_match.group(1).lower()
            mapping = {
                "بولد": "bold", "ایتالیک": "italic", "زیرخط": "underline",
                "خطخورده": "strike", "مونو": "code", "کد": "code", "اسپویلر": "spoiler",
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
            command_prefix = r"^(?:پنل|panel)(?:\s|$)"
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

        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            if await self.security.handle_silence(event):
                return
            if await self.security.check_locks(event):
                return
            me = await c.get_me()
            if event.is_group:
                # Register chats seen by the connected account so the helper can offer
                # a real group picker instead of requiring a chat-id command.
                async with AsyncSessionLocal() as session:
                    registered = await session.execute(select(GroupSettings).where(
                        GroupSettings.user_id == me.id,
                        GroupSettings.chat_id == event.chat_id,
                    ))
                    if registered.scalar_one_or_none() is None:
                        session.add(GroupSettings(user_id=me.id, chat_id=event.chat_id))
                        await session.commit()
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
            await self.messaging.handle_action(event)
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)

        @c.on(events.Raw)
        async def new_authorization_alert(update):
            if not isinstance(update, types.UpdateNewAuthorization):
                return
            try:
                me = await c.get_me()
                if not await self.security.login_alerts_enabled(me.id):
                    return
                date_value = getattr(update, "date", None)
                date_text = date_value.strftime("%Y-%m-%d %H:%M:%S UTC") if date_value else "نامشخص"
                device = str(getattr(update, "device", None) or "نامشخص")[:120]
                location = str(getattr(update, "location", None) or "نامشخص")[:120]
                unconfirmed = bool(getattr(update, "unconfirmed", False))
                await c.send_message(
                    "me",
                    "🔐 هشدار مجوز ورود جدید به حساب تلگرام\n"
                    f"زمان: {date_text}\n"
                    f"دستگاه: {device}\n"
                    f"موقعیت اعلام‌شده: {location}\n"
                    f"تأییدنشده: {'بله' if unconfirmed else 'خیر'}\n\n"
                    "اگر این ورود متعلق به تو نیست، از Telegram > Settings > Devices نشست ناشناس را خاتمه بده. "
                    "این هشدار ورود را مسدود نمی‌کند."
                )
            except Exception:
                logger.exception("Could not deliver new authorization alert")

        @c.on(events.MessageDeleted)
        async def deleted(event):
            await self.security.handle_deleted(event)

        @c.on(events.MessageEdited)
        async def edited(event):
            await self.security.handle_edited(event)

    async def run_control_tasks(self, owner_id: int):
        """Run this account's jobs and services without affecting other accounts."""
        while True:
            enabled = await is_runtime_enabled(owner_id)
            if not enabled:
                if not self._runtime_paused:
                    logger.info("Global shutdown active; pausing selfbot services")
                    self._runtime_paused = True
                    await self.profile.pause_runtime()
                    await self.messaging.pause_runtime()
                    for attr in ("timer_task", "cloudflare_task"):
                        task = getattr(self, attr, None)
                        if task is not None and not task.done():
                            task.cancel()
                            await asyncio.gather(task, return_exceptions=True)
                        setattr(self, attr, None)
                await asyncio.sleep(1)
                continue

            if self._runtime_paused:
                logger.info("Global runtime restored; resuming selfbot services")
                try:
                    await self.profile.resume_clock(owner_id)
                    await self.messaging.resume_automations(owner_id)
                except Exception:
                    logger.exception("Could not resume selfbot automations")
                self.timer_task = asyncio.create_task(self.utility.run_timer_worker())
                if self.cloudflare_sync.enabled:
                    self.cloudflare_task = asyncio.create_task(self.cloudflare_sync.run())
                self._runtime_paused = False

            task_id = None
            task_type = None
            chat_id = None
            payload_text = "{}"
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(SelfbotTask)
                    .where(SelfbotTask.owner_id == owner_id, SelfbotTask.status == "pending")
                    .order_by(SelfbotTask.created_at.asc(), SelfbotTask.id.asc())
                    .limit(1)
                )
                task = result.scalar_one_or_none()
                if task is not None:
                    task.status = "running"
                    await session.commit()
                    task_id = task.id
                    task_type = task.task_type
                    chat_id = task.chat_id
                    payload_text = task.payload or "{}"

            if task_id is None:
                await asyncio.sleep(1)
                continue

            ok = False
            detail = "نوع کار پشتیبانی نمی‌شود"
            try:
                payload = json.loads(payload_text)
                if task_type == "media_url_download":
                    ok, detail = await self.media.download_from_url(
                        payload.get("url", ""), chat_id=chat_id
                    )
                elif task_type == "media_message_link":
                    ok, detail = await self.media.download_message_link(
                        payload.get("url", ""), chat_id=chat_id
                    )
                elif task_type == "media_video_note_link":
                    ok, detail = await self.media.video_note_from_message_link(
                        payload.get("url", ""), chat_id=chat_id
                    )
                elif task_type == "profile_photo":
                    import base64
                    import os
                    import tempfile
                    encoded = str(payload.get("image_base64", ""))
                    image_bytes = base64.b64decode(encoded, validate=True)
                    if not image_bytes or len(image_bytes) > 4 * 1024 * 1024:
                        raise ValueError("عکس خالی یا بزرگ‌تر از ۴ مگابایت است")
                    temp_path = None
                    try:
                        with tempfile.NamedTemporaryFile(
                            prefix="selfix-profile-", suffix=".jpg", delete=False
                        ) as temp_file:
                            temp_file.write(image_bytes)
                            temp_path = temp_file.name
                        await self.profile.set_profile_photo(temp_path)
                        detail = "عکس پروفایل حساب شخصی تغییر کرد."
                        ok = True
                    finally:
                        if temp_path and os.path.exists(temp_path):
                            os.remove(temp_path)
                elif task_type == "selfbot_command":
                    command = str(payload.get("command", "")).strip()
                    allowed_prefixes = (
                        ".anim ", ".selfdestruct ", ".اسم ", ".بیو ", ".ساعت ",
                        ".کپی پروفایل ", ".فوتبال", ".بسکتبال", ".بولینگ", ".تاس", ".دارت",
                        ".تگ ادمین", ".آیدی", ".پینگ", ".devices", ".دستگاه‌ها", ".وضعیت سلف",
                    )
                    if not command.startswith(allowed_prefixes):
                        raise ValueError("فرمان سلف‌بات مجاز نیست")
                    target = chat_id if command == ".تگ ادمین" else "me"
                    await self.client.send_message(target, command)
                    if command == ".تگ ادمین":
                        detail = "درخواست فهرست مدیران در گروه انتخاب‌شده ارسال شد."
                    else:
                        detail = "فرمان به Saved Messages حساب شخصی فرستاده شد."
                    ok = True
                elif task_type in {"user_block", "user_unblock"}:
                    target = payload.get("target", "")
                    entity = await self.client.get_entity(int(target) if str(target).isdigit() else target)
                    if task_type == "user_block":
                        await self.security.block_user(entity)
                        detail = "کاربر بلاک شد"
                    else:
                        await self.security.unblock_user(entity)
                        detail = "بلاک کاربر برداشته شد"
                    ok = True
                else:
                    detail = "نوع کار ناشناخته است"
            except Exception as exc:
                logger.exception("Selfbot control task %s failed", task_id)
                detail = str(exc)[:240]

            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(SelfbotTask).where(
                        SelfbotTask.id == task_id,
                        SelfbotTask.owner_id == owner_id,
                    )
                )
                task = result.scalar_one_or_none()
                if task is not None:
                    task.status = "done" if ok else "failed"
                    task.result = str(detail)[:500]
                    await session.commit()

            try:
                prefix = "✅" if ok else "❌"
                readable = (
                    "دانلود رسانه انجام شد." if task_type in {"media_url_download", "media_message_link"} and ok
                    else "ویدیو گرد ساخته و ارسال شد." if task_type == "media_video_note_link" and ok
                    else str(detail)[:220]
                )
                await self.client.send_message(chat_id, prefix + " " + readable)
            except Exception:
                logger.warning("Could not send result for selfbot task %s", task_id, exc_info=True)

    async def start(self):
        await init_db()
        await self.client.start()
        me = await self.client.get_me()
        self.owner_id = int(me.id)
        self.register_handlers()
        enabled = await is_runtime_enabled(self.owner_id)
        self._runtime_paused = not enabled
        if enabled:
            try:
                await self.profile.resume_clock(me.id)
            except Exception:
                logger.exception("Could not resume saved profile clock")
            try:
                await self.messaging.resume_automations(me.id)
            except Exception:
                logger.exception("Could not resume saved messaging automations")
            self.timer_task = asyncio.create_task(self.utility.run_timer_worker())
            if self.cloudflare_sync.enabled:
                self.cloudflare_task = asyncio.create_task(self.cloudflare_sync.run())
                logger.info("Cloudflare heartbeat enabled")
        else:
            logger.info("Account runtime is disabled or global shutdown is active; entering standby")
        self.control_task = asyncio.create_task(self.run_control_tasks(me.id))
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        try:
            await self.client.run_until_disconnected()
        finally:
            tasks = [task for task in (self.cloudflare_task, self.timer_task, self.control_task) if task]
            for task in tasks:
                if not task.done():
                    task.cancel()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
            await self.profile.pause_runtime()
            await self.messaging.pause_runtime()
            try:
                await self.client.disconnect()
            except Exception:
                logger.warning("Selfbot client disconnect failed during shutdown", exc_info=True)


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
