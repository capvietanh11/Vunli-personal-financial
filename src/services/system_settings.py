"""Admin-toggleable runtime config (src/db/models.py SystemSetting) — checked live
on every request that cares, unlike Settings (.env), which only takes effect on
redeploy. A missing key means "never overridden": callers must fail open to normal
behavior, never fail closed, so the absence of a row can never accidentally disable
something."""

from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import SystemSetting

CHAT_ENABLED_KEY = "chat_enabled"


async def get_setting(db: AsyncSession, key: str, default: str) -> str:
    row = await db.get(SystemSetting, key)
    return row.value if row is not None else default


async def set_setting(db: AsyncSession, key: str, value: str, updated_by_user_id: int) -> SystemSetting:
    row = await db.get(SystemSetting, key)
    if row is None:
        row = SystemSetting(key=key, value=value, updated_by_user_id=updated_by_user_id)
        db.add(row)
    else:
        row.value = value
        row.updated_by_user_id = updated_by_user_id
    return row


async def is_chat_enabled(db: AsyncSession) -> bool:
    return await get_setting(db, CHAT_ENABLED_KEY, default="true") == "true"
