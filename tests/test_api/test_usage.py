from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from src.db.models import (
    AgentLog,
    AgentStatus,
    ApprovalStatus,
    BillingCycle,
    Subscription,
    SubscriptionTier,
    SubscriptionUpgradeRequest,
)


@pytest.mark.asyncio
async def test_get_subscription_returns_the_users_real_tier(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        sub = (await session.scalars(select(Subscription))).one()
        sub.tier = SubscriptionTier.plus
        await session.commit()

    r = await client.get("/api/v1/subscription")
    assert r.status_code == 200
    assert r.json()["tier"] == "plus"


@pytest.mark.asyncio
async def test_get_subscription_defaults_to_free_when_no_row(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        await session.execute(Subscription.__table__.delete())
        await session.commit()

    r = await client.get("/api/v1/subscription")
    assert r.status_code == 200
    assert r.json()["tier"] == "free"


@pytest.mark.asyncio
async def test_get_subscription_free_tier_reports_daily_chat_quota(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        sub = (await session.scalars(select(Subscription))).one()
        sub.tier = SubscriptionTier.free
        session.add(AgentLog(user_id=sub.user_id, request_type="chat", model="test-model", status=AgentStatus.success))
        session.add(AgentLog(user_id=sub.user_id, request_type="chat", model="test-model", status=AgentStatus.success))
        await session.commit()

    r = await client.get("/api/v1/subscription")
    body = r.json()
    assert body["chat_used_today"] == 2
    assert body["chat_limit_today"] == 10
    assert body["chat_used_this_month"] is None
    assert body["voice_minutes_limit_this_month"] is None


@pytest.mark.asyncio
async def test_get_subscription_plus_tier_reports_monthly_chat_quota(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        sub = (await session.scalars(select(Subscription))).one()
        sub.tier = SubscriptionTier.plus
        session.add(AgentLog(user_id=sub.user_id, request_type="chat", model="test-model", status=AgentStatus.success))
        await session.commit()

    r = await client.get("/api/v1/subscription")
    body = r.json()
    assert body["chat_used_this_month"] == 1
    assert body["chat_limit_this_month"] == 300
    assert body["chat_used_today"] is None
    assert body["voice_minutes_limit_this_month"] is None


@pytest.mark.asyncio
async def test_get_subscription_pro_tier_also_reports_voice_quota(client_with_db):
    client, _ = client_with_db  # default fixture demo user is already Pro

    r = await client.get("/api/v1/subscription")
    body = r.json()
    assert body["chat_limit_this_month"] == 300
    assert body["voice_minutes_limit_this_month"] == 60
    assert body["voice_minutes_used_this_month"] == 0


@pytest.mark.asyncio
async def test_request_subscription_upgrade_applies_immediately(client_with_db):
    client, session_factory = client_with_db
    r = await client.post("/api/v1/subscription/upgrade-request", json={"tier": "plus"})
    assert r.status_code == 200
    body = r.json()
    assert body["tier"] == "plus"
    assert body["pending_upgrade_request_tier"] is None

    async with session_factory() as session:
        subscription = (await session.scalars(select(Subscription))).one()
        assert subscription.tier == SubscriptionTier.plus
        assert subscription.billing_cycle == BillingCycle.monthly
        # Timed off the real cycle length, not a flat far-future placeholder.
        assert subscription.current_period_end == date.today() + timedelta(days=30)


@pytest.mark.asyncio
async def test_request_subscription_upgrade_yearly_sets_365_day_period(client_with_db):
    client, session_factory = client_with_db
    r = await client.post("/api/v1/subscription/upgrade-request", json={"tier": "plus", "billing_cycle": "yearly"})
    assert r.status_code == 200
    assert r.json()["billing_cycle"] == "yearly"

    async with session_factory() as session:
        subscription = (await session.scalars(select(Subscription))).one()
        assert subscription.billing_cycle == BillingCycle.yearly
        assert subscription.current_period_end == date.today() + timedelta(days=365)


@pytest.mark.asyncio
async def test_request_subscription_downgrade_to_free_applies_immediately(client_with_db):
    client, _ = client_with_db  # default fixture demo user is already Pro
    r = await client.post("/api/v1/subscription/upgrade-request", json={"tier": "free"})
    assert r.status_code == 200
    assert r.json()["tier"] == "free"


@pytest.mark.asyncio
async def test_request_subscription_upgrade_resolves_stale_pending_request(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        sub = (await session.scalars(select(Subscription))).one()
        session.add(SubscriptionUpgradeRequest(user_id=sub.user_id, requested_tier=SubscriptionTier.plus))
        await session.commit()

    r = await client.post("/api/v1/subscription/upgrade-request", json={"tier": "pro"})
    assert r.status_code == 200
    assert r.json()["tier"] == "pro"

    async with session_factory() as session:
        req = (await session.scalars(select(SubscriptionUpgradeRequest))).one()
        assert req.status == ApprovalStatus.approved


@pytest.mark.asyncio
async def test_usage_summary_empty(client_with_db):
    client, _ = client_with_db
    r = await client.get("/api/v1/usage/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["calls_this_month"] == 0
    assert body["tokens_this_month"] == 0
    assert body["calls_total"] == 0
    assert body["tokens_total"] == 0
    assert body["cost_usd_this_month"] is None
    assert body["cost_usd_total"] is None
    assert body["success_rate_this_month"] == 0.0
    assert body["avg_latency_ms_this_month"] is None
    # by_day spans from the 1st of the month through today, all zeroed
    assert len(body["by_day"]) >= 1
    assert all(d["calls"] == 0 for d in body["by_day"])


@pytest.mark.asyncio
async def test_usage_summary_counts_this_month_only(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        # "this month" — default created_at (server_default=func.now()) lands today.
        session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success, latency_ms=1000, tokens=500))
        session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success, latency_ms=2000, tokens=300))
        # explicitly outside this month — must count toward totals but not the monthly figures.
        session.add(AgentLog(
            user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success,
            latency_ms=1500, tokens=9000, created_at=datetime(2020, 1, 15),
        ))
        await session.commit()

    r = await client.get("/api/v1/usage/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["calls_this_month"] == 2
    assert body["tokens_this_month"] == 800
    assert body["avg_latency_ms_this_month"] == 1500  # (1000 + 2000) / 2
    assert body["success_rate_this_month"] == 100.0
    assert body["calls_total"] == 3
    assert body["tokens_total"] == 9800


@pytest.mark.asyncio
async def test_usage_summary_cost_sums_only_priced_logs(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        # gemini-3.1-flash-lite is priced (0.0375, 0.15 USD/1M) — see src/services/cost.py.
        session.add(AgentLog(
            user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success,
            tokens=1_000_000, prompt_tokens=1_000_000, completion_tokens=0, cost_usd=0.0375,
        ))
        # An unpriced/unknown model still counts toward calls/tokens but contributes
        # nothing to cost — never silently guessed (see compute_cost_usd).
        session.add(AgentLog(
            user_id=1, request_type="chat", model="some-unpriced-model", status=AgentStatus.success,
            tokens=500, prompt_tokens=500, completion_tokens=0, cost_usd=None,
        ))
        session.add(AgentLog(
            user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success,
            tokens=1_000_000, prompt_tokens=1_000_000, completion_tokens=0, cost_usd=0.0375,
            created_at=datetime(2020, 1, 15),
        ))
        await session.commit()

    r = await client.get("/api/v1/usage/summary")
    body = r.json()
    assert body["cost_usd_this_month"] == pytest.approx(0.0375)
    assert body["cost_usd_total"] == pytest.approx(0.075)


@pytest.mark.asyncio
async def test_usage_summary_success_rate_counts_errors(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success, tokens=100))
        session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success, tokens=100))
        session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.error, error_message="boom"))
        await session.commit()

    r = await client.get("/api/v1/usage/summary")
    body = r.json()
    assert body["calls_this_month"] == 3
    assert body["success_rate_this_month"] == pytest.approx(66.7, abs=0.1)


@pytest.mark.asyncio
async def test_usage_summary_scoped_to_current_user_only(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        from src.db.models import Role, User

        other = User(full_name="Other", email="other@finmate.vn", password_hash="x", role=Role.user)
        session.add(other)
        await session.commit()
        await session.refresh(other)

        session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success, tokens=100))
        session.add(AgentLog(user_id=other.id, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success, tokens=99999))
        await session.commit()

    r = await client.get("/api/v1/usage/summary")
    body = r.json()
    assert body["calls_this_month"] == 1
    assert body["tokens_this_month"] == 100


@pytest.mark.asyncio
async def test_usage_summary_requires_auth(auth_client):
    client, _ = auth_client
    r = await client.get("/api/v1/usage/summary")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_usage_summary_reports_cached_tokens(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(AgentLog(
            user_id=1, request_type="chat", model="gpt-4o-mini", status=AgentStatus.success,
            tokens=18000, prompt_tokens=17950, completion_tokens=50, cached_tokens=17800,
        ))
        await session.commit()

    r = await client.get("/api/v1/usage/summary")
    body = r.json()
    assert body["prompt_tokens_this_month"] == 17950
    assert body["cached_tokens_this_month"] == 17800
