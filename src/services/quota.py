"""Fair-use caps per subscription tier — Free/Plus/Pro numbers as published on the
pricing page. Limits are admin-editable via SystemSetting (see
src/services/system_settings.py) rather than hardcoded, falling back to
QUOTA_DEFAULTS below when never set. No payment gateway exists yet — a user's tier
comes from a Subscription row set by hand (demo seed data or the admin endpoint), not
a real checkout flow."""

from datetime import date, datetime, time

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import AgentLog, Subscription, SubscriptionTier, User
from src.services.period import period_bounds
from src.services.system_settings import get_setting

QUOTA_DEFAULTS = {
    "plus_chat_per_month": 300,
    "pro_voice_minutes_per_month": 60,
}

FREE_CHAT_PER_DAY = 10

# Rough Vietnamese speech rate used to estimate spoken duration from reply text length
# — OpenAI's TTS endpoint returns raw audio bytes, no duration/usage figure to compute
# an exact one from (see src/api/tts.py's cost_usd comment). Documented as an
# estimate, not a measured cost, same discipline as ml_categorization.py's known gaps.
_WORDS_PER_MINUTE_SPOKEN = 150
_CHARS_PER_WORD_VI = 5.1


async def get_user_tier(db: AsyncSession, user_id: int) -> SubscriptionTier:
    """A plain query rather than `user.subscription` — `get_current_user` doesn't
    eager-load that relationship, and async SQLAlchemy has no implicit lazy load.
    Every user has a Subscription row from the moment their account exists
    (backfilled at migration time, created alongside signup going forward) — the
    `None` fallback is defense-in-depth, not an expected path."""
    tier = await db.scalar(select(Subscription.tier).where(Subscription.user_id == user_id))
    return tier or SubscriptionTier.free


async def get_quota_limit(db: AsyncSession, key: str) -> int:
    default = QUOTA_DEFAULTS[key]
    raw = await get_setting(db, f"quota_{key}", default=str(default))
    try:
        return int(raw)
    except ValueError:
        return default


async def get_monthly_count(db: AsyncSession, user_id: int, request_type: str) -> int:
    month_start, _month_end = period_bounds(date.today().strftime("%Y-%m"))
    month_start_dt = datetime.combine(month_start, time.min)
    return (
        await db.scalar(
            select(func.count(AgentLog.id)).where(
                AgentLog.user_id == user_id,
                AgentLog.request_type == request_type,
                AgentLog.created_at >= month_start_dt,
            )
        )
        or 0
    )


async def get_today_chat_count(db: AsyncSession, user_id: int) -> int:
    today_start = datetime.combine(date.today(), time.min)
    return (
        await db.scalar(
            select(func.count(AgentLog.id)).where(
                AgentLog.user_id == user_id,
                AgentLog.request_type == "chat",
                AgentLog.created_at >= today_start,
            )
        )
        or 0
    )


async def check_chat_quota(db: AsyncSession, user: User) -> None:
    """Raises 402 for Plus/Pro users past their monthly chat cap. Free tier is never
    blocked here — see `should_force_fallback_for_free_tier` for its (softer)
    day-based downgrade instead, matching the pricing page's wording."""
    if await get_user_tier(db, user.id) == SubscriptionTier.free:
        return
    limit = await get_quota_limit(db,"plus_chat_per_month")
    used = await get_monthly_count(db, user.id, "chat")
    if used >= limit:
        raise HTTPException(
            status_code=402,
            detail=f"Bạn đã dùng hết {limit} tin nhắn AI tháng này. Nâng cấp gói hoặc chờ tháng sau.",
        )


async def should_force_fallback_for_free_tier(db: AsyncSession, user: User) -> bool:
    """True once a Free-tier user has hit their 10 msgs/day — they keep chatting,
    just on the cheaper fallback model, since the pricing page never promises a hard
    block past the cap, only a lower tier of service."""
    if await get_user_tier(db, user.id) != SubscriptionTier.free:
        return False
    return await get_today_chat_count(db, user.id) >= FREE_CHAT_PER_DAY


async def get_monthly_voice_minutes(db: AsyncSession, user_id: int) -> float:
    """Estimated, not measured (see module docstring). Reconstructs each past TTS
    call's estimated minutes from AgentLog.tokens (the character count src/api/tts.py
    logs there) with the same heuristic used to estimate a single new call, so the
    running total stays internally consistent."""
    month_start, _month_end = period_bounds(date.today().strftime("%Y-%m"))
    month_start_dt = datetime.combine(month_start, time.min)
    char_counts = (
        await db.scalars(
            select(AgentLog.tokens).where(
                AgentLog.user_id == user_id,
                AgentLog.request_type == "tts",
                AgentLog.created_at >= month_start_dt,
            )
        )
    ).all()
    total_words = sum(c or 0 for c in char_counts) / _CHARS_PER_WORD_VI
    return total_words / _WORDS_PER_MINUTE_SPOKEN


async def check_voice_quota(db: AsyncSession, user: User, text: str) -> None:
    """Voice replies (TTS) are Pro-only. Raises 403 for Free/Plus (tier gate), 402 for
    Pro past the monthly voice-minutes cap."""
    if await get_user_tier(db, user.id) != SubscriptionTier.pro:
        raise HTTPException(status_code=403, detail="Chế độ giọng nói chỉ dành cho gói Pro.")
    limit_minutes = await get_quota_limit(db,"pro_voice_minutes_per_month")
    used_minutes = await get_monthly_voice_minutes(db, user.id)
    estimated_minutes = (len(text) / _CHARS_PER_WORD_VI) / _WORDS_PER_MINUTE_SPOKEN
    if used_minutes + estimated_minutes > limit_minutes:
        raise HTTPException(
            status_code=402,
            detail=f"Bạn đã dùng hết {limit_minutes} phút giọng nói AI tháng này. Nâng cấp hoặc chờ tháng sau.",
        )


async def check_ocr_allowed(db: AsyncSession, user: User) -> None:
    """OCR is Plus+/Pro — no monthly cap published on the pricing page, just a tier
    gate."""
    if await get_user_tier(db, user.id) == SubscriptionTier.free:
        raise HTTPException(status_code=403, detail="Quét hoá đơn bằng camera (OCR) chỉ dành cho gói Plus/Pro.")
