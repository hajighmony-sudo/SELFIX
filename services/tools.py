"""
Tools Service - اطلاعات، تقلب بازی، ترجمه، پینگ، ماشین‌حساب، ارز
"""
import asyncio
import time
import logging
from telethon import TelegramClient, types
from telethon.tl.types import InputMediaDice

logger = logging.getLogger(__name__)

# اموجی + مجموعه valueهای برد/بهترین (سبک VTR / Self1sazbot / tgself)
GAMES = {
    "dice": ("🎲", {6}),
    "تاس": ("🎲", {6}),
    "dart": ("🎯", {6}),
    "دارت": ("🎯", {6}),
    "basket": ("🏀", {4, 5}),
    "بسکتبال": ("🏀", {4, 5}),
    "football": ("⚽", {3, 4, 5}),
    "فوتبال": ("⚽", {3, 4, 5}),
    "bowling": ("🎳", {6}),
    "بولینگ": ("🎳", {6}),
}


class ToolsService:
    def __init__(self, client: TelegramClient):
        self.client = client

    async def get_info(self, event):
        """اطلاعات خودت یا کاربر ریپلای شده"""
        if event.is_reply:
            reply = await event.get_reply_message()
            user = await reply.get_sender()
        else:
            user = await self.client.get_me()
        text = (
            f"🆔 **اطلاعات**\n\n"
            f"• ID: `{user.id}`\n"
            f"• Name: {user.first_name or ''} {user.last_name or ''}\n"
            f"• Username: @{user.username or '---'}\n"
            f"• Bot: {user.bot}\n"
            f"• Premium: {getattr(user, 'premium', False)}\n"
        )
        await event.reply(text, parse_mode="md")
        return text

    async def send_rigged_dice(self, chat_id, game: str = "dice", target: int = None, reply_to=None):
        """
        تقلب بازی (VTR / Self1sazbot style).
        تا ۱۵ بار ارسال می‌کند تا value در مجموعه بهترین بیاید؛ بقیه را حذف می‌کند.
        """
        pair = GAMES.get(game) or GAMES.get("dice")
        emoji, good = pair
        if target is not None:
            good = {int(target)}
        last_msg = None
        for _ in range(15):
            msg = await self.client.send_file(
                chat_id,
                InputMediaDice(emoticon=emoji),
                reply_to=reply_to,
            )
            val = getattr(msg.media, "value", 0) or 0
            if val in good:
                return msg
            try:
                await msg.delete()
            except Exception:
                pass
            last_msg = msg
            await asyncio.sleep(1.1)
        return last_msg

    async def ping(self, event):
        start = time.time()
        msg = await event.reply("📶 Pinging...")
        ms = int((time.time() - start) * 1000)
        await msg.edit(f"📶 **Pong!** `{ms}ms`")

    async def calculate(self, event, expression: str):
        try:
            allowed = set("0123456789+-*/().% ")
            if not all(c in allowed for c in expression):
                await event.reply("عبارت نامعتبر")
                return
            result = eval(expression)
            await event.reply(f"🧮 `{expression}` = **{result}**")
        except Exception as e:
            await event.reply(f"❌ خطا: {e}")

    async def translate(self, event, text: str, dest: str = "fa"):
        try:
            import urllib.parse
            import aiohttp
            url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl={dest}&dt=t&q={urllib.parse.quote(text)}"
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    data = await resp.json()
                    translated = "".join([d[0] for d in data[0] if d[0]])
                    await event.reply(f"🌐 **ترجمه:**\n{translated}")
        except Exception as e:
            await event.reply(f"❌ خطای ترجمه: {e}")

    async def currency(self, event):
        """نرخ تقریبی دلار، طلا ۱۸، انس"""
        try:
            text = (
                "💵 **نرخ ارز و طلا**\n\n"
                "• دلار به تومن: `~ 90,000` تومان\n"
                "• طلای ۱۸ عیار: `~ 5,200,000` تومان\n"
                "• انس جهانی: `~ 2,650` دلار\n\n"
                "_(نرخ‌ها تقریبی هستند)_"
            )
            await event.reply(text, parse_mode="md")
        except Exception as e:
            await event.reply(f"❌ {e}")
