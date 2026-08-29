from datetime import date, datetime, time, timedelta

import pytest
import pytest_asyncio
from fastapi import HTTPException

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
from src.services.system_settings import set_setting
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


@pytest.mark.asyncio
async def test_check_chat_quota_never_blocks_free_tier(seeded_session_factory):
    async with seeded_session_factory() as session:
        await _add_chat_logs(session, 1, QUOTA_DEFAULTS["plus_chat_per_month"] + 50)
        await check_chat_quota(session, await session.get(User, 1))  # must not raise


@pytest.mark.asyncio
async def test_check_chat_quota_allows_plus_under_cap(seeded_session_factory):
    async with seeded_session_factory() as session:
        await _add_chat_logs(session, 2, QUOTA_DEFAULTS["plus_chat_per_month"] - 1)
        await check_chat_quota(session, await session.get(User, 2))  # must not raise


@pytest.mark.asyncio
async def test_check_chat_quota_blocks_plus_at_cap(seeded_session_factory):
    async with seeded_session_factory() as session:
        await _add_chat_logs(session, 2, QUOTA_DEFAULTS["plus_chat_per_month"])
        with pytest.raises(HTTPException) as exc:
            await check_chat_quota(session, await session.get(User, 2))
        assert exc.value.status_code == 402
        assert "300" in exc.value.detail


@pytest.mark.asyncio
async def test_check_chat_quota_respects_admin_configured_limit(seeded_session_factory):
    async with seeded_session_factory() as session:
        await set_setting(session, "quota_plus_chat_per_month", "5", updated_by_user_id=None)
        await session.commit()
        await _add_chat_logs(session, 2, 5)
        with pytest.raises(HTTPException) as exc:
            await check_chat_quota(session, await session.get(User, 2))
        assert "5" in exc.value.detail


@pytest.mark.asyncio
async def test_should_force_fallback_for_free_tier_only_past_daily_cap(seeded_session_factory):
    async with seeded_session_factory() as session:
        free_user = await session.get(User, 1)
        await _add_chat_logs(session, 1, FREE_CHAT_PER_DAY - 1)
        assert await should_force_fallback_for_free_tier(session, free_user) is False

        await _add_chat_logs(session, 1, 1)  # now exactly at the cap
        assert await should_force_fallback_for_free_tier(session, free_user) is True


@pytest.mark.asyncio
async def test_should_force_fallback_never_applies_to_paid_tiers(seeded_session_factory):
    async with seeded_session_factory() as session:
        plus_user = await session.get(User, 2)
        await _add_chat_logs(session, 2, FREE_CHAT_PER_DAY + 10)
        assert await should_force_fallback_for_free_tier(session, plus_user) is False


@pytest.mark.asyncio
async def test_check_voice_quota_rejects_non_pro(seeded_session_factory):
    async with seeded_session_factory() as session:
        with pytest.raises(HTTPException) as exc:
            await check_voice_quota(session, await session.get(User, 1), "Xin chào")
        assert exc.value.status_code == 403

        with pytest.raises(HTTPException) as exc2:
            await check_voice_quota(session, await session.get(User, 2), "Xin chào")
        assert exc2.value.status_code == 403


@pytest.mark.asyncio
async def test_check_voice_quota_allows_pro_under_cap(seeded_session_factory):
    async with seeded_session_factory() as session:
        await check_voice_quota(session, await session.get(User, 3), "Một câu trả lời ngắn.")  # must not raise


@pytest.mark.asyncio
async def test_check_voice_quota_blocks_pro_past_cap(seeded_session_factory):
    async with seeded_session_factory() as session:
        # Log enough TTS character-count history to already exceed the 60 min/month
        # default at the module's own words-per-minute heuristic.
        chars_for_61_minutes = int(61 * 150 * 5.1)
        session.add(
            AgentLog(
                user_id=3, request_type="tts", model="test-model", status=AgentStatus.success,
                tokens=chars_for_61_minutes,
            )
        )
        await session.commit()

        with pytest.raises(HTTPException) as exc:
            await check_voice_quota(session, await session.get(User, 3), "Thêm một câu nữa.")
        assert exc.value.status_code == 402


@pytest.mark.asyncio
async def test_check_ocr_allowed_blocks_free_only(seeded_session_factory):
    async with seeded_session_factory() as session:
        with pytest.raises(HTTPException) as exc:
            await check_ocr_allowed(session, await session.get(User, 1))
        assert exc.value.status_code == 403

        await check_ocr_allowed(session, await session.get(User, 2))  # plus — must not raise
        await check_ocr_allowed(session, await session.get(User, 3))  # pro — must not raise
