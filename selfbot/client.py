"""
Self Client - هسته اصلی
دستورات با نقطه `.` — فارسی + انگلیسی (سبک tgself)
"""
import asyncio
import logging
import re
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from config.settings import settings
from database.db import init_db
from services.profile import ProfileService
from services.messaging import MessagingService
from services.security import SecurityService
from services.groups import GroupsService
from services.media import MediaService
from services.tools import ToolsService
from services.ai import AIService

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
        self.ai = AIService()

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
                target = (await reply.get_sender()).id
            if not target:
                return await event.edit("ریپلای کن یا @user/آیدی بده")
            await self.profile.copy_profile(target)
            await event.edit("✅ پروفایل کپی شد")

        @c.on(self.cmd(r"^(?:\.?ساعت (روشن|خاموش)|\.?clock (on|off))$"))
        async def clock_cmd(event):
            me = await c.get_me()
            g = event.pattern_match.group(1) or event.pattern_match.group(2)
            if g in ("روشن", "on"):
                await self.profile.enable_clock(me.id, in_name=True, in_bio=False)
                await event.edit("✅ ساعت زنده روشن")
            else:
                await self.profile.disable_clock(me.id)
                await event.edit("⏹ ساعت خاموش")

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
            text = "\n".join([f"• {i.keyword} = {i.reply_text[:40]}" for i in items]) or "خالی"
            await event.edit(f"💬 **لیست پاسخ:**\n{text}")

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
            await event.edit("✅ ریکشن (از پنل یا `.ریکشن ایموجی 🔥`)")

        @c.on(self.cmd(r"^(?:\.?ریکشن ایموجی|\.?react emoji)\s+(\S+)$"))
        async def react_emoji(event):
            me = await c.get_me()
            await self.messaging.add_react(me.id, event.pattern_match.group(1))
            await event.edit("✅ ایموجی ریکشن اضافه شد")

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
            await self.groups.set_anti_spam(me.id, event.chat_id, en)
            await event.edit(f"📢 ضد اسپم {'روشن' if en else 'خاموش'}")

        @c.on(self.cmd(r"^(?:\.?فیلتر|\.?filter)\s+(.+)$"))
        async def filter_cmd(event):
            me = await c.get_me()
            await self.groups.add_filtered_word(me.id, event.pattern_match.group(1))
            await event.edit("✅ فیلتر اضافه شد")

        # ---- رسانه ----
        @c.on(self.cmd(r"^(?:\.?دانلود|\.?dl)(?:\s+(https?://\S+))?$"))
        async def dl_cmd(event):
            url = event.pattern_match.group(1)
            if url:
                ok, msg = await self.media.download_from_url(url, event.chat_id)
                await event.edit(msg)
            else:
                ok, msg = await self.media.download_reply(event)
                await event.edit(msg)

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

        # ---- هوش مصنوعی و متخصص ----
        async def run_ai_reply(event, prompt, specialist="general"):
            me = await c.get_me()
            await event.edit("🤖 در حال دریافت پاسخ...")
            try:
                answer = await self.ai.ask(
                    me.id, event.chat_id, prompt, specialist=specialist
                )
            except Exception as exc:
                logger.warning("AI request failed: %s", exc)
                return await event.edit(
                    f"خطا در هوش مصنوعی: {str(exc)[:300]}",
                    parse_mode=None,
                )

            chunks = [answer[i:i + 3800] for i in range(0, len(answer), 3800)]
            if not chunks:
                return await event.edit("پاسخی دریافت نشد.")
            await event.edit(chunks[0], parse_mode=None)
            for chunk in chunks[1:]:
                await c.send_message(event.chat_id, chunk, parse_mode=None)

        @c.on(self.cmd(r"^(?:\.هوش|\.ai)(?:\s+(.+))?$"))
        async def ai_command(event):
            me = await c.get_me()
            command_text = (event.pattern_match.group(1) or "").strip()
            normalized = command_text.replace("ي", "ی").replace("ك", "ک")
            if normalized.lower() in ("وضعیت", "status"):
                return await event.edit(await self.ai.status(me.id), parse_mode=None)
            if normalized.lower() in ("پاکسازی", "clear"):
                await self.ai.clear_history(me.id, event.chat_id)
                return await event.edit("✅ سابقه‌ی گفت‌وگوی AI در این چت پاک شد.")

            prompt = command_text
            if not prompt and event.is_reply:
                reply = await event.get_reply_message()
                prompt = (reply.raw_text or "").strip()
            if not prompt:
                return await event.edit(
                    "برای پرسیدن سؤال بنویس: .هوش <متن سؤال>\n"
                    "یا روی یک پیام ریپلای کن و فقط .هوش را بفرست.\n"
                    "وضعیت: .هوش وضعیت | پاکسازی: .هوش پاکسازی",
                    parse_mode=None,
                )
            await run_ai_reply(event, prompt)

        @c.on(self.cmd(r"^(?:\.متخصص|\.expert)(?:\s+(.+))?$"))
        async def specialist_command(event):
            raw = (event.pattern_match.group(1) or "").strip()
            mode = "general"
            prompt = raw
            if raw:
                parts = raw.split(maxsplit=1)
                candidate = self.ai.normalize_specialist(parts[0])
                known_aliases = {
                    "برنامه نویسی", "کدنویسی", "programming", "ترجمه", "مترجم",
                    "translation", "نویسندگی", "نویسنده", "writing",
                    "آموزشی", "معلم", "teacher", "تحلیل", "تحلیلگر", "analysis",
                    "عمومی", "general",
                }
                role_token = parts[0].replace("\u200c", " ")
                if role_token in known_aliases:
                    mode = candidate
                    prompt = parts[1] if len(parts) > 1 else ""
            if not prompt and event.is_reply:
                reply = await event.get_reply_message()
                prompt = (reply.raw_text or "").strip()
            if not prompt:
                return await event.edit(
                    "متخصص‌ها:\n"
                    "• .متخصص برنامه‌نویسی <سؤال>\n"
                    "• .متخصص ترجمه <متن>\n"
                    "• .متخصص نویسندگی <موضوع>\n"
                    "• .متخصص آموزشی <سؤال>\n"
                    "• .متخصص تحلیل <متن>\n"
                    "• .متخصص عمومی <سؤال>",
                    parse_mode=None,
                )
            await run_ai_reply(event, prompt, specialist=mode)

        # ---- incoming ----
        @c.on(events.NewMessage(incoming=True))
        async def incoming(event):
            await self.security.cache_message(event)
            await self.security.handle_silence(event)
            await self.security.check_locks(event)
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
        logger.info("SelfBot started as %s (%s)", me.first_name, me.id)
        print(f"✅ سلف روشن: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
