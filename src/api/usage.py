from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.db.base import get_db
from src.db.models import AgentLog, AgentStatus, Subscription, SubscriptionStatus, SubscriptionTier, User
from src.models.schemas import SubscriptionOut, UsageByDay, UsageSummaryOut
from src.services.auth import get_current_user
from src.services.period import period_bounds

router = APIRouter()


@router.get("/subscription", response_model=SubscriptionOut)
async def get_subscription(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    """The current user's own plan — no payment gateway yet, so this only ever reflects
    a tier granted by demo seed data or an admin (PUT /admin/users/{id}/subscription)."""
    subscription = await db.scalar(select(Subscription).where(Subscription.user_id == user.id))
    if subscription is None:
        return SubscriptionOut(tier=SubscriptionTier.free, status=SubscriptionStatus.active)
    return subscription


@router.get("/usage/summary", response_model=UsageSummaryOut)
async def get_usage_summary(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    """AI usage for the current user only — every number here is a real SQL
    aggregate over their own agent_logs rows, not an estimate."""
    settings = get_settings()
    today = date.today()
    period = today.strftime("%Y-%m")
    month_start, _month_end = period_bounds(period)
    month_start_dt = datetime.combine(month_start, time.min)

    calls_total = await db.scalar(select(func.count(AgentLog.id)).where(AgentLog.user_id == user.id)) or 0
    tokens_total = await db.scalar(
        select(func.coalesce(func.sum(AgentLog.tokens), 0)).where(AgentLog.user_id == user.id)
    ) or 0
    # Sum only logs with a known price (compute_cost_usd already returns None, never a
    # guess, for an unpriced model) — None here means zero of this user's logs have a
    # known cost yet, same convention as the admin cost dashboards in src/api/admin.py.
    cost_usd_total = await db.scalar(
        select(func.sum(AgentLog.cost_usd)).where(AgentLog.user_id == user.id, AgentLog.cost_usd.is_not(None))
    )

    month_logs = (
        await db.scalars(
            select(AgentLog).where(AgentLog.user_id == user.id, AgentLog.created_at >= month_start_dt)
        )
    ).all()

    calls_this_month = len(month_logs)
    tokens_this_month = sum(log.tokens or 0 for log in month_logs)
    prompt_tokens_this_month = sum(log.prompt_tokens or 0 for log in month_logs)
    cached_tokens_this_month = sum(log.cached_tokens or 0 for log in month_logs)
    known_costs_this_month = [log.cost_usd for log in month_logs if log.cost_usd is not None]
    cost_usd_this_month = round(sum(known_costs_this_month), 6) if known_costs_this_month else None
    success_this_month = sum(1 for log in month_logs if log.status == AgentStatus.success)
    latencies = [log.latency_ms for log in month_logs if log.latency_ms is not None]

    by_day: dict[str, dict[str, int]] = {}
    day = month_start
    while day <= today:
        by_day[day.isoformat()] = {"calls": 0, "tokens": 0}
        day += timedelta(days=1)
    for log in month_logs:
        key = log.created_at.date().isoformat()
        if key in by_day:
            by_day[key]["calls"] += 1
            by_day[key]["tokens"] += log.tokens or 0

    return UsageSummaryOut(
        period=period,
        model_name=settings.model_name,
        calls_this_month=calls_this_month,
        tokens_this_month=tokens_this_month,
        prompt_tokens_this_month=prompt_tokens_this_month,
        cached_tokens_this_month=cached_tokens_this_month,
        calls_total=calls_total,
        tokens_total=tokens_total,
        cost_usd_this_month=cost_usd_this_month,
        cost_usd_total=round(cost_usd_total, 6) if cost_usd_total is not None else None,
        success_rate_this_month=round((success_this_month / calls_this_month) * 100, 1) if calls_this_month else 0.0,
        avg_latency_ms_this_month=round(sum(latencies) / len(latencies), 0) if latencies else None,
        by_day=[UsageByDay(day=k, calls=v["calls"], tokens=v["tokens"]) for k, v in by_day.items()],
    )
