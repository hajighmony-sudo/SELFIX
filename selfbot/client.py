"""
Self Client - هسته اصلی سلف‌بات با Telethon
"""
import asyncio
import logging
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

logger = logging.getLogger(__name__)


class SelfBot:
    def __init__(self, session_string: str = None):
        if session_string:
            self.client = TelegramClient(
                StringSession(session_string),
                settings.API_ID,
                settings.API_HASH,
            )
        else:
            self.client = TelegramClient(
                settings.SESSION_NAME,
                settings.API_ID,
                settings.API_HASH,
            )
        self.profile = ProfileService(self.client)
        self.messaging = MessagingService(self.client)
        self.security = SecurityService(self.client)
        self.groups = GroupsService(self.client)
        self.media = MediaService(self.client)
        self.tools = ToolsService(self.client)

    def register_handlers(self):
        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^(?i)(پنل|panel|/panel)$"))
        async def panel_handler(event):
            await event.reply(
                "🎛 **پنل سلف‌بات VTR**\n\n"
                "از ربات هلپر برای منوی کامل استفاده کن:\n"
                "/start یا /panel در ربات هلپر",
                parse_mode="md",
            )

        # Profile commands
        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/clock\s+(on|off)(?:\s+(name|bio|both))?$"))
        async def clock_cmd(event):
            me = await self.client.get_me()
            parts = event.pattern_match.groups()
            action, where = parts[0], parts[1] or "name"
            if action == "on":
                in_name = where in ("name", "both")
                in_bio = where in ("bio", "both")
                await self.profile.enable_clock(me.id, in_name=in_name, in_bio=in_bio)
                await event.reply(f"✅ ساعت زنده فعال شد ({where})")
            else:
                await self.profile.disable_clock(me.id)
                await event.reply("⏹ ساعت خاموش شد")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/setname\s+(.+)$"))
        async def setname_cmd(event):
            await self.profile.set_name(event.pattern_match.group(1))
            await event.reply("✅ اسم تغییر کرد")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/setbio\s+(.+)$"))
        async def setbio_cmd(event):
            await self.profile.set_bio(event.pattern_match.group(1))
            await event.reply("✅ بیو تغییر کرد")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/copy\s+(.+)$"))
        async def copy_cmd(event):
            await self.profile.copy_profile(event.pattern_match.group(1))
            await event.reply("✅ پروفایل کپی شد")

        # Messaging
        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/secretary\s+(on|off)$"))
        async def secretary_cmd(event):
            me = await self.client.get_me()
            en = event.pattern_match.group(1) == "on"
            await self.messaging.set_secretary(me.id, enabled=en)
            await event.reply(f"✅ منشی {'فعال' if en else 'خاموش'}")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/ar\s+(.+?)\s*=\s*(.+)$"))
        async def ar_cmd(event):
            me = await self.client.get_me()
            kw, rep = event.pattern_match.group(1).strip(), event.pattern_match.group(2).strip()
            await self.messaging.add_auto_reply(me.id, kw, rep)
            await event.reply(f"✅ پاسخ خودکار: `{kw}`")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/arlist$"))
        async def arlist_cmd(event):
            me = await self.client.get_me()
            items = await self.messaging.list_auto_replies(me.id)
            if not items:
                await event.reply("لیست خالی است")
                return
            text = "\n".join([f"`{i.id}` | {i.keyword} = {i.reply_text[:30]}" for i in items])
            await event.reply(f"💬 **پاسخ‌های خودکار:**\n{text}")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/seen\s+(on|off)$"))
        async def seen_cmd(event):
            me = await self.client.get_me()
            en = event.pattern_match.group(1) == "on"
            await self.messaging.set_auto_seen(me.id, en)
            await event.reply(f"✅ سین خودکار {'فعال' if en else 'خاموش'}")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/online\s+(on|off)$"))
        async def online_cmd(event):
            me = await self.client.get_me()
            en = event.pattern_match.group(1) == "on"
            await self.messaging.set_always_online(me.id, en)
            await event.reply(f"✅ همیشه آنلاین {'فعال' if en else 'خاموش'}")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/action\s+(\w+)$"))
        async def action_cmd(event):
            me = await self.client.get_me()
            act = event.pattern_match.group(1)
            await self.messaging.set_action(me.id, act)
            await event.reply(f"✅ اکشن: `{act}`")

        # Security
        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/guard\s+(on|off)$"))
        async def guard_cmd(event):
            me = await self.client.get_me()
            en = event.pattern_match.group(1) == "on"
            await self.security.set_guard(me.id, en)
            await event.reply(f"✅ نگهبان چت {'فعال' if en else 'خاموش'}")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/block$"))
        async def block_cmd(event):
            if not event.is_reply:
                await event.reply("روی پیام کاربر ریپلای کن")
                return
            reply = await event.get_reply_message()
            user = await reply.get_sender()
            await self.security.block_user(user)
            await event.reply("⛔ بلاک شد")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/unblock$"))
        async def unblock_cmd(event):
            if not event.is_reply:
                return
            reply = await event.get_reply_message()
            user = await reply.get_sender()
            await self.security.unblock_user(user)
            await event.reply("✅ آن‌بلاک شد")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/silence$"))
        async def silence_cmd(event):
            if not event.is_reply:
                return
            me = await self.client.get_me()
            reply = await event.get_reply_message()
            user = await reply.get_sender()
            await self.security.add_silence(me.id, user.id, user.first_name)
            await event.reply("🔇 سکوت شد")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/silencelist$"))
        async def silencelist_cmd(event):
            me = await self.client.get_me()
            items = await self.security.list_silence(me.id)
            text = "\n".join([f"• {i.target_name or i.target_id}" for i in items]) or "خالی"
            await event.reply(f"🔇 **لیست سکوت:**\n{text}")

        # Tools
        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/(id|info)$"))
        async def info_cmd(event):
            await self.tools.get_info(event)

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/ping$"))
        async def ping_cmd(event):
            await self.tools.ping(event)

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/calc\s+(.+)$"))
        async def calc_cmd(event):
            await self.tools.calculate(event, event.pattern_match.group(1))

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/(currency|arz)$"))
        async def currency_cmd(event):
            await self.tools.currency(event)

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/(dice|تاس)$"))
        async def dice_cmd(event):
            await self.tools.send_rigged_dice(event.chat_id, "dice")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/(dart|دارت)$"))
        async def dart_cmd(event):
            await self.tools.send_rigged_dice(event.chat_id, "dart")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/(basket|بسکتبال)$"))
        async def basket_cmd(event):
            await self.tools.send_rigged_dice(event.chat_id, "basket")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/(football|فوتبال)$"))
        async def football_cmd(event):
            await self.tools.send_rigged_dice(event.chat_id, "football")

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/(bowling|بولینگ)$"))
        async def bowling_cmd(event):
            await self.tools.send_rigged_dice(event.chat_id, "bowling")

        # Media
        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/dl\s+(https?://\S+)$"))
        async def dl_url_cmd(event):
            ok, msg = await self.media.download_from_url(event.pattern_match.group(1), event.chat_id)
            await event.reply(msg)

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^(ویدیو گرد|/videonote)$"))
        async def videonote_cmd(event):
            await self.media.send_as_video_note(event)

        @self.client.on(events.NewMessage(outgoing=True, pattern=r"^/tagadmins$"))
        async def tagadmins_cmd(event):
            text = await self.groups.tag_admins(event.chat_id)
            await event.reply(text, parse_mode="md")

        # Incoming handlers
        @self.client.on(events.NewMessage(incoming=True))
        async def incoming_handler(event):
            await self.security.cache_message(event)
            await self.security.handle_silence(event)
            await self.security.check_locks(event)
            await self.messaging.handle_auto_seen(event)
            await self.messaging.handle_auto_reply(event)
            await self.messaging.handle_auto_react(event)
            await self.messaging.handle_secretary(event)
            await self.groups.handle_word_filter(event) if hasattr(self.groups, "handle_word_filter") else None

        @self.client.on(events.MessageDeleted)
        async def deleted_handler(event):
            await self.security.handle_deleted(event)

        @self.client.on(events.MessageEdited)
        async def edited_handler(event):
            await self.security.handle_edited(event)

    async def start(self):
        await init_db()
        await self.client.start()
        self.register_handlers()
        me = await self.client.get_me()
        logger.info(f"SelfBot started as {me.first_name} ({me.id})")
        print(f"✅ سلف روشن شد: {me.first_name} | {me.id}")
        await self.client.run_until_disconnected()


async def run_selfbot(session_string: str = None):
    bot = SelfBot(session_string=session_string)
    await bot.start()
