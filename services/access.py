"""Per-user access control for isolated SELFIX self accounts."""
from sqlalchemy import select
from database.db import AsyncSessionLocal
from database.models import AuthorizedSelfbotUser, SessionData

async def grant_access(user_id: int, granted_by: int) -> bool:
    async with AsyncSessionLocal() as db:
        row = await db.get(AuthorizedSelfbotUser, user_id)
        if row and row.enabled:
            return False
        if row:
            row.enabled = True
            row.granted_by = granted_by
        else:
            db.add(AuthorizedSelfbotUser(user_id=user_id, granted_by=granted_by, enabled=True))
        await db.commit()
        return True

async def revoke_access(user_id: int) -> bool:
    async with AsyncSessionLocal() as db:
        row = await db.get(AuthorizedSelfbotUser, user_id)
        if not row or not row.enabled:
            return False
        row.enabled = False
        session_row = await db.scalar(select(SessionData).where(SessionData.user_id == user_id))
        if session_row:
            session_row.is_active = False
            session_row.session_string = None
            session_row.phone = None
        await db.commit()
        return True

async def list_authorized_users() -> list[AuthorizedSelfbotUser]:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(AuthorizedSelfbotUser)
            .where(AuthorizedSelfbotUser.enabled.is_(True))
            .order_by(AuthorizedSelfbotUser.created_at.asc())
        )
        return list(result.scalars().all())

async def is_authorized(user_id: int, owner_id: int) -> bool:
    if int(user_id) == int(owner_id):
        return True
    async with AsyncSessionLocal() as db:
        row = await db.get(AuthorizedSelfbotUser, int(user_id))
        return bool(row and row.enabled)
