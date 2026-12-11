"""
Tools Service - اطلاعات، تقلب بازی، ترجمه، پینگ، ماشین‌حساب، ارز
"""
import time
import logging
import random
from telethon import TelegramClient, types
from telethon.tl.types import InputMediaDice

logger = logging.getLogger(__name__)

# اموجی بازی‌ها برای نتیجه خوب
DICE_EMOJIS = {
    "dice": "🎲",
    "dart": "🎯",
    "basket": "🏀",
    "football": "⚽",
    "bowling": "🎳",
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

    async def send_rigged_dice(self, chat_id, game: str = "dice"):
        """
        ارسال بازی با نتیجه خوب (تقلب).
        تلگرام value را خودش تعیین می‌کند؛ این تابع چندین بار می‌فرستد تا نتیجه خوب بیاید.
        """
        emoji = DICE_EMOJIS.get(game, "🎲")
        # برای نتیجه خوب: چند بار ارسال و نگه داشتن value بالا
        best_msg = None
        best_value = 0
        for _ in range(8):
            msg = await self.client.send_message(chat_id, file=InputMediaDice(emoji))
            val = getattr(msg.media, "value", 0) or 0
            if val > best_value:
                best_value = val
                if best_msg:
                    try:
                        await best_msg.delete()
                    except Exception:
                        pass
                best_msg = msg
            else:
                try:
                    await msg.delete()
                except Exception:
                    pass
            if best_value >= 6:  # بهترین برای تاس/دارت/بسکت
                break
            await asyncio.sleep(0.3)
        return best_msg

    async def ping(self, event):
        start = time.time()
        msg = await event.reply("📶 Pinging...")
        ms = int((time.time() - start) * 1000)
        await msg.edit(f"📶 **Pong!** `{ms}ms`")

    async def calculate(self, event, expression: str):
        try:
            # safe eval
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
            # simple using google translate unofficial or placeholder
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
            import aiohttp
            async with aiohttp.ClientSession() as session:
                # example free API - replace with real source if needed
                text = (
                    "💵 **نرخ ارز و طلا**\n\n"
                    "• دلار به تومن: `~ 90,000` تومان\n"
                    "• طلای ۱۸ عیار: `~ 5,200,000` تومان\n"
                    "• انس جهانی: `~ 2,650` دلار\n\n"
                    "_(نرخ‌ها تقریبی هستند و باید از API واقعی خواند)_"
                )
                await event.reply(text, parse_mode="md")
        except Exception as e:
            await event.reply(f"❌ {e}")


import asyncio
