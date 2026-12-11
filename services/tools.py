"""
Tools Service - اطلاعات، تقلب بازی، ترجمه، پینگ، ماشین‌حساب، ارز
"""
import ast
import asyncio
import math
import operator
import time
import logging
import re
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


_BINARY_OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _safe_calculate(expression: str):
    """Evaluate basic arithmetic only; never execute Python names or calls."""
    if not expression or len(expression) > 120:
        raise ValueError("عبارت خالی یا بیش از حد طولانی است")
    tree = ast.parse(expression, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 64:
        raise ValueError("عبارت بیش از حد پیچیده است")

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
        elif isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 12:
                raise ValueError("توان باید بین -12 و 12 باشد")
            value = _BINARY_OPERATORS[type(node.op)](left, right)
        elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
            value = _UNARY_OPERATORS[type(node.op)](visit(node.operand))
        else:
            raise ValueError("فقط محاسبات عددی پایه مجاز است")

        if isinstance(value, int) and value.bit_length() > 512:
            raise ValueError("نتیجه بیش از حد بزرگ است")
        if isinstance(value, float) and (not math.isfinite(value) or abs(value) > 1e100):
            raise ValueError("نتیجه خارج از محدوده مجاز است")
        return value

    return visit(tree)


_WEATHER_CODES = {
    0: "آسمان صاف", 1: "عمدتاً صاف", 2: "نیمه‌ابری", 3: "ابری",
    45: "مه", 48: "مه یخ‌زده",
    51: "نم‌نم باران سبک", 53: "نم‌نم باران", 55: "نم‌نم باران شدید",
    56: "باران یخ‌زده سبک", 57: "باران یخ‌زده",
    61: "باران سبک", 63: "باران", 65: "باران شدید",
    66: "باران یخ‌زده سبک", 67: "باران یخ‌زده شدید",
    71: "برف سبک", 73: "برف", 75: "برف شدید", 77: "دانه‌های برف",
    80: "رگبار باران سبک", 81: "رگبار باران", 82: "رگبار شدید",
    85: "رگبار برف سبک", 86: "رگبار برف شدید", 
    95: "رعدوبرق", 96: "رعدوبرق همراه تگرگ سبک", 99: "رعدوبرق همراه تگرگ",
}


def weather_description(code):
    """Return a Persian label for a WMO weather interpretation code."""
    try:
        return _WEATHER_CODES.get(int(code), "وضعیت نامشخص")
    except (TypeError, ValueError):
        return "وضعیت نامشخص"


async def translate_text(text: str, dest: str = "fa") -> str:
    """Translate bounded plain text using the Google public translate endpoint."""
    import urllib.parse
    import aiohttp

    text = (text or "").strip()
    dest = (dest or "").strip().lower()
    if not text or len(text) > 5000:
        raise ValueError("متن ترجمه باید بین ۱ تا ۵۰۰۰ نویسه باشد.")
    if not re.fullmatch(r"[a-z]{2,3}", dest):
        raise ValueError("کد زبان مقصد معتبر نیست؛ نمونه: en، fa، fr.")

    timeout = aiohttp.ClientTimeout(total=12, connect=5)
    url = (
        "https://translate.googleapis.com/v1?client=gtx&sl=auto&tl="
        + dest + "&dt=t&q=" + urllib.parse.quote(text)
    )
    # The public translate endpoint uses the /translate_a/single path.
    url = url.replace("https://translate.googleapis.com/v1?", "https://translate.googleapis.com/translate_a/single?")
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url) as response:
            if response.status != 200:
                raise RuntimeError("سرویس ترجمه موقتاً پاسخ‌گو نیست.")
            data = await response.json(content_type=None)
    if not isinstance(data, list) or not data or not isinstance(data[0], list):
        raise RuntimeError("پاسخ سرویس ترجمه قابل‌خواندن نیست.")
    translated = "".join(
        segment[0] for segment in data[0]
        if isinstance(segment, list) and segment and isinstance(segment[0], str)
    ).strip()
    if not translated:
        raise RuntimeError("ترجمه‌ای از سرویس دریافت نشد.")
    return translated[:3500]


async def current_weather_text(city: str) -> str:
    """Return current weather for a named city; no forecast is implied."""
    import aiohttp

    city = (city or "").strip()
    if not city or len(city) > 80 or any(ord(char) < 32 for char in city):
        raise ValueError("نام شهر باید بین ۱ تا ۸۰ نویسه باشد.")

    timeout = aiohttp.ClientTimeout(total=12, connect=5)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1, "language": "fa", "format": "json"},
        ) as response:
            if response.status != 200:
                raise RuntimeError("سرویس مکان‌یابی موقتاً در دسترس نیست.")
            locations = (await response.json()).get("results") or []

        if not locations:
            raise ValueError("شهری با این نام پیدا نشد.")

        place = locations[0]
        latitude, longitude = place.get("latitude"), place.get("longitude")
        if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
            raise RuntimeError("مختصات شهر معتبر نیست.")

        async with session.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": latitude,
                "longitude": longitude,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
                "timezone": "auto",
            },
        ) as response:
            if response.status != 200:
                raise RuntimeError("دریافت وضعیت هوا ناموفق بود.")
            data = await response.json()

    current = data.get("current") or {}
    temperature = current.get("temperature_2m")
    if temperature is None:
        raise RuntimeError("اطلاعات فعلی هوا کامل نیست.")
    place_name = place.get("name") or city
    country = place.get("country") or ""
    label = f"{place_name}، {country}" if country else place_name
    return (
        f"🌦 وضعیت هوای {label}\n\n"
        f"وضعیت: {weather_description(current.get('weather_code'))}\n"
        f"دما: {temperature}°C\n"
        f"دمای احساسی: {current.get('apparent_temperature', '—')}°C\n"
        f"رطوبت: {current.get('relative_humidity_2m', '—')}%\n"
        f"سرعت باد: {current.get('wind_speed_10m', '—')} km/h\n"
        f"بارش: {current.get('precipitation', '—')} mm\n"
        f"زمان محلی گزارش: {current.get('time', 'نامشخص')}\n"
        "منبع: Open-Meteo؛ وضعیت فعلی است، نه پیش‌بینی چندروزه."
    )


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
        Backward-compatible name. Telegram determines dice results randomly;
        send exactly one roll and never retry/delete messages to force a value.
        The target argument is accepted only for compatibility and is ignored.
        """
        pair = GAMES.get(game) or GAMES.get(str(game).lower()) or GAMES["dice"]
        emoji, _ = pair
        if target is not None:
            logger.info("Ignoring requested dice target; Telegram controls random results")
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
            normalized = expression.translate(_FA_DIGITS).replace("٫", ".").strip()
            result = _safe_calculate(normalized)
            await event.reply(f"🧮 `{expression}` = **{result}**")
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError) as exc:
            await event.reply(f"❌ عبارت نامعتبر: {str(exc)[:120]}")

    async def translate(self, event, text: str, dest: str = "fa"):
        try:
            translated = await translate_text(text, dest)
            await event.reply(f"🌐 ترجمه:\\n{translated}")
        except Exception as exc:
            logger.warning("Translation failed: %s", type(exc).__name__)
            await event.reply("❌ ترجمه انجام نشد: " + str(exc)[:180])

    async def currency(self, event):
        """Never present hard-coded sample prices as live market data.

        A live Iran-market provider has not been configured for this deployment.
        Keep the command honest until a provider with a documented API is selected.
        """
        await event.reply(
            "💵 **نرخ ارز و طلا**\\n\\n"
            "اتصال منبع معتبر و زنده قیمت بازار ایران هنوز پیکربندی نشده است؛ "
            "برای جلوگیری از نمایش قیمت ساختگی، فعلاً عددی گزارش نمی‌شود.\\n\\n"
            "موارد در انتظار اتصال منبع: دلار به تومان، طلای ۱۸ عیار و انس جهانی.\\n"
            "پس از تنظیم ارائه‌دهنده و آزمون پاسخ آن، این بخش نرخ و زمان آخرین به‌روزرسانی را نمایش می‌دهد.",
            parse_mode="md",
        )


    async def weather(self, event, city: str):
        """Show current weather for a city using Open-Meteo."""
        try:
            message = await current_weather_text(city)
            await event.edit(message, parse_mode=None)
        except Exception as exc:
            logger.warning("Weather lookup failed: %s", type(exc).__name__)
            await event.edit("❌ دریافت آب‌وهوا انجام نشد: " + str(exc)[:180])
