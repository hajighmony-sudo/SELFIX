#!/usr/bin/env python3
"""Run the Telegram helper and self-account supervisor in one persistent container.

Railway runs one service per container. This process supervisor keeps the helper
and the Telethon account runtime independent while sharing the persistent
SQLite data directory. Missing credentials disable only the relevant process;
secrets are never printed.
"""
import asyncio
import logging
import os
import sys

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("selfix.supervisor")

PROCESSES = {
    "helper": (["python", "run_helper.py"], ("BOT_TOKEN", "OWNER_ID")),
    "selfbot": (["python", "run_selfbot.py"], ("API_ID", "API_HASH")),
}


async def supervise(name: str, command: list[str], required: tuple[str, ...]) -> None:
    while True:
        missing = [key for key in required if not os.getenv(key, "").strip()]
        if missing:
            logger.info("%s is waiting for required server variables: %s", name, ", ".join(missing))
            await asyncio.sleep(15)
            continue

        logger.info("Starting %s process", name)
        try:
            process = await asyncio.create_subprocess_exec(*command)
            code = await process.wait()
            logger.warning("%s exited with code %s; retrying shortly", name, code)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("%s could not be started; retrying shortly", name)
        await asyncio.sleep(5)


async def main() -> None:
    tasks = [
        asyncio.create_task(supervise(name, command, required), name=name)
        for name, (command, required) in PROCESSES.items()
    ]
    try:
        await asyncio.gather(*tasks)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
