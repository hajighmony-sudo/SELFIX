"""entry"""
import asyncio
from manager import Manager
from panel import register as register_panel
import logging
logging.basicConfig(level=logging.INFO)

async def main():
    mgr = Manager()
    await mgr.start()
    register_panel(mgr.bot, mgr)
    print("Helper + Self ready")
    await mgr.bot.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
