"""
Tools Service - اطلاعات، تقلب بازی، ترجمه، پینگ، ماشین‌حساب، ارز
"""
import asyncio
import time
import logging
from telethon import TelegramClient
from telethon.tl.types import InputMediaDice

logger = logging.getLogger(__name__)

# اموجی + valueهای پیش‌فرض بهترین (وقتی عدد نداده باشد)
GAMES = {
    "dice": ("🎲", {6}),
    "تاس": ("🎲", {6}),
    "dart": ("🎯", {6}),
    "دارت": ("🎯", {6}),
    "basket": ("🏀", {5}),
    "بسکتبال": ("🏀", {5}),
    "football": ("⚽", {5}),
    "فوتبال": ("⚽", {5}),
    "bowling": ("🎳", {6}),
    "بولینگ": ("🎳", {6}),
}

_FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def _to_int(s):
    if s is None:
        return None
    return int(str(s).translate(_FA_DIGITS))


class ToolsService:
    def __init__(self, client: TelegramClient):
        self.client = client

    async def get_info(self, event):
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
        تقلب مثل Self1sazbot / VTR:
        - `.تاس 6` → فقط تاس ۶ (بقیه حذف می‌شود، کاربر فقط یک نتیجه می‌بیند)
        - `.بولینگ` → همه ۶ پین (بهترین)
        تلگرام API عدد را از سمت کلاینت قبول نمی‌کند؛ این تابع تا ۳۰ بار ارسال+حذف می‌کند تا value درست بیاید.
        """
        pair = GAMES.get(game) or GAMES.get(str(game).lower()) or GAMES["dice"]
        emoji, default_good = pair
        if target is not None:
            target = _to_int(target)
            # محدوده value تاس/بازی: 1..6 (فوتبال 1..5)
            lo, hi = (1, 5) if emoji == "⚽" else (1, 6)
            if not (lo <= target <= hi):
                target = max(lo, min(hi, target))
            good = {target}
        else:
            good = set(default_good)

        # تلاش تا نتیجهی در good بیاید — فقط همان یکی در چت می‌ماند
        for attempt in range(30):
            msg = await self.client.send_file(
                chat_id,
                InputMediaDice(emoticon=emoji),
                reply_to=reply_to,
            )
            val = getattr(getattr(msg, "media", None), "value", None) or 0
            if val in good:
                return msg
            try:
                await msg.delete()
            except Exception:
                pass
            # کمی تأخیر برای کاهش فلاد / سرعت بیشتر از نسخه‌های قبل
            await asyncio.sleep(0.85 if attempt < 10 else 1.15)

        # اگر نشد: یکبار دیگه بفرست (بدون تضمین نتیجه)
        return await self.client.send_file(
            chat_id,
            InputMediaDice(emoticon=emoji),
            reply_to=reply_to,
        )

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
