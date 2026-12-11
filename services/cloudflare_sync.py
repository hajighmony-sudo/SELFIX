"""Optional Cloudflare heartbeat integration.

Only sends the SELFIX version and process state. Telegram session data, messages,
profile information and owner identifiers are never uploaded.
"""
import asyncio
import logging
from typing import Optional

import aiohttp

from config.settings import settings

logger = logging.getLogger(__name__)


class CloudflareSyncService:
    def __init__(self) -> None:
        self.base_url = (settings.CLOUDFLARE_API_URL or "").strip().rstrip("/")
        self.token = (settings.CLOUDFLARE_API_TOKEN or "").strip()
        self.interval = max(30, min(settings.CLOUDFLARE_SYNC_INTERVAL_SECONDS, 3600))
        self.enabled = bool(self.base_url and self.token)
        if self.enabled and not self.base_url.startswith("https://"):
            logger.warning("Cloudflare sync disabled: CLOUDFLARE_API_URL must use HTTPS")
            self.enabled = False

    async def get_status(self) -> dict:
        """Read the latest heartbeat without exposing credentials or user data."""
        if not self.enabled:
            raise RuntimeError("Cloudflare sync is not configured")

        timeout = aiohttp.ClientTimeout(total=10)
        headers = {"Authorization": f"Bearer {self.token}"}
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            async with session.get(f"{self.base_url}/v1/status") as response:
                response.raise_for_status()
                payload = await response.json()

        if not isinstance(payload, dict):
            raise ValueError("Cloudflare returned an invalid status payload")
        return {
            "connected": payload.get("connected") is True,
            "state": str(payload.get("state") or "unknown")[:24],
            "version": str(payload.get("version") or "unknown")[:40],
            "last_seen": str(payload.get("last_seen") or "")[:40],
        }

    async def run(self) -> None:
        if not self.enabled:
            return

        timeout = aiohttp.ClientTimeout(total=10)
        headers = {"Authorization": f"Bearer {self.token}"}
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            while True:
                try:
                    async with session.post(
                        f"{self.base_url}/v1/heartbeat",
                        json={"version": "0.8.0", "state": "online"},
                    ) as response:
                        response.raise_for_status()
                        await response.read()
                    logger.debug("Cloudflare heartbeat delivered")
                except asyncio.CancelledError:
                    raise
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
                    logger.warning("Cloudflare heartbeat failed; local SELFIX remains available")
                await asyncio.sleep(self.interval)
