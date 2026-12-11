"""Shared runtime switch for the helper bot and the Telegram user client."""
from sqlalchemy import select

from database.db import AsyncSessionLocal
from database.models import RuntimeControl


async def is_runtime_enabled() -> bool:
    """Return whether normal bot/selfbot features are allowed to run."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(RuntimeControl).where(RuntimeControl.id == 1)
        )
        state = result.scalar_one_or_none()
        return True if state is None else bool(state.enabled)


async def set_runtime_enabled(enabled: bool) -> None:
    """Persist the global runtime switch shared by both processes."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(RuntimeControl).where(RuntimeControl.id == 1)
        )
        state = result.scalar_one_or_none()
        if state is None:
            state = RuntimeControl(id=1, enabled=bool(enabled))
            session.add(state)
        else:
            state.enabled = bool(enabled)
        await session.commit()
