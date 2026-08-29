from datetime import date, datetime, time, timedelta

import pytest
import pytest_asyncio

from src.db.models import AgentLog, AgentStatus, Subscription, SubscriptionTier, User
from src.services.quota import (
    FREE_CHAT_PER_DAY,
    QUOTA_DEFAULTS,
    check_chat_quota,
    check_ocr_allowed,
    check_voice_quota,
    get_monthly_count,
    get_user_tier,
    should_force_fallback_for_free_tier,
)
from tests.conftest import make_test_session_factory


@pytest_asyncio.fixture
async def seeded_session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Free", email="free@finmate.vn", password_hash="x"))
        session.add(User(id=2, full_name="Plus", email="plus@finmate.vn", password_hash="x"))
        session.add(User(id=3, full_name="Pro", email="pro@finmate.vn", password_hash="x"))
        session.add(User(id=4, full_name="No sub row", email="nosub@finmate.vn", password_hash="x"))
        session.add(Subscription(user_id=2, tier=SubscriptionTier.plus))
        session.add(Subscription(user_id=3, tier=SubscriptionTier.pro))
        session.add(Subscription(user_id=1, tier=SubscriptionTier.free))
        await session.commit()

    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_get_user_tier_reads_real_subscription(seeded_session_factory):
    async with seeded_session_factory() as session:
        assert await get_user_tier(session, 1) == SubscriptionTier.free
        assert await get_user_tier(session, 2) == SubscriptionTier.plus
        assert await get_user_tier(session, 3) == SubscriptionTier.pro


@pytest.mark.asyncio
async def test_get_user_tier_defaults_to_free_when_no_row(seeded_session_factory):
    async with seeded_session_factory() as session:
        assert await get_user_tier(session, 4) == SubscriptionTier.free


async def _add_chat_logs(session, user_id: int, n: int, when: datetime | None = None):
    when = when or datetime.now()  # naive-local, matching AgentLog.created_at's convention elsewhere in this app
    for _ in range(n):
        session.add(
            AgentLog(
                user_id=user_id, request_type="chat", model="test-model", status=AgentStatus.success, created_at=when,
            )
        )
    await session.commit()


@pytest.mark.asyncio
async def test_get_monthly_count_only_counts_this_month_and_type(seeded_session_factory):
    async with seeded_session_factory() as session:
        await _add_chat_logs(session, 2, 3)
        # A different request_type and a different (past) month must not count.
        session.add(AgentLog(user_id=2, request_type="tts", model="test-model", status=AgentStatus.success))
        last_month = datetime.combine(date.today().replace(day=1) - timedelta(days=1), time.min)
        session.add(
            AgentLog(
                user_id=2, request_type="chat", model="test-model", status=AgentStatus.success, created_at=last_month,
            )
        )
        await session.commit()

        assert await get_monthly_count(session, 2, "chat") == 3


# check_chat_quota/should_force_fallback_for_free_tier/check_voice_quota/check_ocr_allowed
# are intentionally permanent no-ops (see src/services/quota.py's module docstring) --
# there's no real payment gateway, so nobody has actually failed to pay for anything.
# These tests exist to pin that down: no tier or usage level, however extreme, should
# ever make these functions raise or force a downgrade.


@pytest.mark.asyncio
async def test_check_chat_quota_never_blocks_any_tier_at_any_usage(seeded_session_factory):
    async with seeded_session_factory() as session:
        await _add_chat_logs(session, 1, QUOTA_DEFAULTS["plus_chat_per_month"] + 50)
        await check_chat_quota(session, await session.get(User, 1))  # free, way over the old cap
        await _add_chat_logs(session, 2, QUOTA_DEFAULTS["plus_chat_per_month"] + 50)
        await check_chat_quota(session, await session.get(User, 2))  # plus, way over the old cap


@pytest.mark.asyncio
async def test_should_force_fallback_always_false_regardless_of_usage(seeded_session_factory):
    async with seeded_session_factory() as session:
        free_user = await session.get(User, 1)
        assert await should_force_fallback_for_free_tier(session, free_user) is False

        await _add_chat_logs(session, 1, FREE_CHAT_PER_DAY + 10)
        assert await should_force_fallback_for_free_tier(session, free_user) is False


@pytest.mark.asyncio
async def test_check_voice_quota_never_blocks_any_tier(seeded_session_factory):
    async with seeded_session_factory() as session:
        await check_voice_quota(session, await session.get(User, 1), "Xin chào")  # free
        await check_voice_quota(session, await session.get(User, 2), "Xin chào")  # plus
        await check_voice_quota(session, await session.get(User, 3), "Xin chào")  # pro


@pytest.mark.asyncio
async def test_check_voice_quota_never_blocks_even_past_the_old_cap(seeded_session_factory):
    async with seeded_session_factory() as session:
        # Log enough TTS character-count history to have exceeded the old 60 min/month
        # default at the module's own words-per-minute heuristic.
        chars_for_61_minutes = int(61 * 150 * 5.1)
        session.add(
            AgentLog(
                user_id=3, request_type="tts", model="test-model", status=AgentStatus.success,
                tokens=chars_for_61_minutes,
            )
        )
        await session.commit()

        await check_voice_quota(session, await session.get(User, 3), "Thêm một câu nữa.")


@pytest.mark.asyncio
async def test_check_ocr_allowed_never_blocks_any_tier(seeded_session_factory):
    async with seeded_session_factory() as session:
        await check_ocr_allowed(session, await session.get(User, 1))  # free
        await check_ocr_allowed(session, await session.get(User, 2))  # plus
        await check_ocr_allowed(session, await session.get(User, 3))  # pro
