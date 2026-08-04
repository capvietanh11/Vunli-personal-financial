from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import User

# No real auth/session flow exists yet (frontend only stores a role in localStorage).
# Until that's built, unauthenticated requests fall back to this seeded demo account.
DEMO_USER_EMAIL = "user@finmate.vn"


async def resolve_user_id(db: AsyncSession, user_id: int | None) -> int:
    if user_id is not None:
        return user_id

    demo_id = await db.scalar(select(User.id).where(User.email == DEMO_USER_EMAIL))
    if demo_id is None:
        raise HTTPException(
            status_code=503,
            detail="No demo user found — run scripts/seed_db.py first.",
        )
    return demo_id
