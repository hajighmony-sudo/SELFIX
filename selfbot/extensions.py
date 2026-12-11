"""SELFIX add-on handlers: live rates, text animation and expiring messages."""
import asyncio, logging
from selfbot.client import SelfBot
from services.extension_patterns import ANIMATION_PATTERN, MAX_SELF_DESTRUCT_SECONDS, SELF_DESTRUCT_PATTERN
from services.rates import RatesConfig, format_snapshot, get_rates
from services.text_animation import animate
from services.utility import parse_duration
from services.tools import ToolsService

logger=logging.getLogger(__name__)

class LiveToolsService(ToolsService):
    async def currency(self,event):
        config=RatesConfig.from_env()
        try: snapshot=await get_rates(config)
        except Exception:
            logger.exception("Rates lookup failed")
            return await event.reply("❌ دریافت نرخ‌ها انجام نشد؛ کمی بعد دوباره تلاش کن.",parse_mode=None)
        await event.reply(format_snapshot(snapshot,config),parse_mode=None)

class ExtendedSelfBot(SelfBot):
    def __init__(self,session_string=None):
        super().__init__(session_string=session_string)
        self.tools=LiveToolsService(self.client)
        self._delete_tasks=set()

    def register_handlers(self):
        super().register_handlers()
        c=self.client
        @c.on(self.cmd(ANIMATION_PATTERN))
        async def animation_cmd(event):
            style=(event.pattern_match.group(1) or "type").lower()
            try: await animate(event,event.pattern_match.group(2),style)
            except ValueError as exc: await event.edit("❌ "+str(exc),parse_mode=None)
            except Exception: logger.exception("Text animation failed")

        @c.on(self.cmd(SELF_DESTRUCT_PATTERN))
        async def self_destruct_cmd(event):
            raw_duration=event.pattern_match.group(1)
            body=event.pattern_match.group(2)
            try: seconds=parse_duration(raw_duration.lower())
            except ValueError as exc: return await event.edit("❌ "+str(exc),parse_mode=None)
            if not 1<=seconds<=MAX_SELF_DESTRUCT_SECONDS:
                return await event.edit("❌ مدت خودحذف باید بین ۱ ثانیه تا ۱ ساعت باشد.",parse_mode=None)
            await event.edit(body,parse_mode=None)
            task=asyncio.create_task(self._delete_later(event,seconds))
            self._delete_tasks.add(task); task.add_done_callback(self._delete_tasks.discard)

    async def _delete_later(self,event,seconds):
        try:
            await asyncio.sleep(seconds); await event.delete()
        except asyncio.CancelledError: raise
        except Exception: logger.debug("Scheduled delete failed",exc_info=True)

async def run_selfbot(session_string=None):
    bot=ExtendedSelfBot(session_string=session_string)
    await bot.start()
