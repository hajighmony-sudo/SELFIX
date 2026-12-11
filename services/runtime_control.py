"""Global kill switch plus isolated per-account runtime controls."""
from sqlalchemy import select
from database.db import AsyncSessionLocal
from database.models import RuntimeControl, UserRuntimeControl


async def is_runtime_enabled(user_id: int | None = None) -> bool:
    """Global shutdown always wins; otherwise honor the optional account switch."""
    async with AsyncSessionLocal() as session:
        global_result = await session.execute(
            select(RuntimeControl).where(RuntimeControl.id == 1)
        )
        global_state = global_result.scalar_one_or_none()
        if global_state is not None and not bool(global_state.enabled):
            return False
        if user_id is None:
            return True
        account_result = await session.execute(
            select(UserRuntimeControl).where(UserRuntimeControl.user_id == int(user_id))
        )
        account_state = account_result.scalar_one_or_none()
        return True if account_state is None else bool(account_state.enabled)


async def set_runtime_enabled(enabled: bool, user_id: int | None = None) -> None:
    """Set the global switch, or one account's switch when user_id is supplied."""
    async with AsyncSessionLocal() as session:
        if user_id is None:
            result = await session.execute(
                select(RuntimeControl).where(RuntimeControl.id == 1)
            )
            state = result.scalar_one_or_none()
            if state is None:
                session.add(RuntimeControl(id=1, enabled=bool(enabled)))
            else:
                state.enabled = bool(enabled)
        else:
            result = await session.execute(
                select(UserRuntimeControl).where(
                    UserRuntimeControl.user_id == int(user_id)
                )
            )
            state = result.scalar_one_or_none()
            if state is None:
                session.add(UserRuntimeControl(
                    user_id=int(user_id), enabled=bool(enabled)
                ))
            else:
                state.enabled = bool(enabled)
        await session.commit()
