"""Admin-facing system/user monitoring: real user-growth and feature-usage
stats computed from actual DB rows, plus a clearly-marked mock revenue view —
the app has no real subscription/billing system yet (see frontend/app/user/usage,
"chưa thu phí"), so there is no real revenue data to report. The mock numbers
are deterministic (seeded from total_users + period key), never random-per-request,
so admins don't see figures flicker on every refresh.

"Active" has no dedicated login-tracking column on User, so it's derived from
real activity: a user counts as active on a day if they created a transaction
or sent a chat message that day.

All "today"/day-bucket math here uses UTC, not local time: every `created_at`
column is stamped by the DB via `func.now()` (naive UTC), so bucketing by a
locally-computed `date.today()` would misfile the last several hours of each
local day into the wrong bucket — exactly the same class of bug already
present in /admin/stats's cost_today_usd. New code, so it's done right here.
"""

import hashlib
from collections import defaultdict
from datetime import datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import (
    BankAccount,
    Budget,
    Category,
    ChatMessage,
    ChatRole,
    Goal,
    OverallBudget,
    Transaction,
    TxSource,
    User,
)
from src.models.schemas import (
    FeatureUsageItem,
    FeatureUsageOut,
    RevenueMockOut,
    RevenuePeriodPoint,
    RevenuePlanBreakdown,
    UserMetricsOut,
    UserMetricsPoint,
)


async def _active_user_ids_since(db: AsyncSession, since: datetime | None) -> set[int]:
    tx_stmt = select(Transaction.user_id.distinct())
    chat_stmt = select(ChatMessage.user_id.distinct()).where(ChatMessage.role == ChatRole.user)
    if since is not None:
        tx_stmt = tx_stmt.where(Transaction.created_at >= since)
        chat_stmt = chat_stmt.where(ChatMessage.created_at >= since)
    tx_ids = set((await db.scalars(tx_stmt)).all())
    chat_ids = set((await db.scalars(chat_stmt)).all())
    return tx_ids | chat_ids


async def get_user_metrics(db: AsyncSession, days: int = 30) -> UserMetricsOut:
    today = datetime.utcnow().date()
    start_day = today - timedelta(days=days - 1)
    start_dt = datetime.combine(start_day, time.min)

    new_rows = (
        await db.execute(
            select(func.date(User.created_at), func.count(User.id))
            .where(User.created_at >= start_dt)
            .group_by(func.date(User.created_at))
        )
    ).all()
    new_by_day = {str(d): c for d, c in new_rows}

    tx_rows = (
        await db.execute(
            select(Transaction.user_id, func.date(Transaction.created_at)).where(Transaction.created_at >= start_dt)
        )
    ).all()
    chat_rows = (
        await db.execute(
            select(ChatMessage.user_id, func.date(ChatMessage.created_at)).where(
                ChatMessage.created_at >= start_dt, ChatMessage.role == ChatRole.user
            )
        )
    ).all()
    active_by_day: dict[str, set[int]] = defaultdict(set)
    for uid, d in tx_rows:
        active_by_day[str(d)].add(uid)
    for uid, d in chat_rows:
        active_by_day[str(d)].add(uid)

    daily = []
    for i in range(days):
        day_key = (start_day + timedelta(days=i)).isoformat()
        daily.append(
            UserMetricsPoint(
                day=day_key,
                new_users=new_by_day.get(day_key, 0),
                active_users=len(active_by_day.get(day_key, set())),
            )
        )

    total_users = await db.scalar(select(func.count(User.id))) or 0
    active_7 = await _active_user_ids_since(db, datetime.combine(today - timedelta(days=6), time.min))
    active_30 = await _active_user_ids_since(db, datetime.combine(today - timedelta(days=29), time.min))
    ever_active = await _active_user_ids_since(db, None)

    return UserMetricsOut(
        daily=daily,
        total_users=total_users,
        active_7d=len(active_7),
        active_30d=len(active_30),
        inactive_users=max(0, total_users - len(ever_active)),
    )


_TX_SOURCE_LABELS = {
    TxSource.manual: "Nhập tay",
    TxSource.csv_import: "Import CSV/Excel",
    TxSource.ocr: "OCR hóa đơn",
    TxSource.ai_agent: "AI tạo giao dịch",
    TxSource.sepay: "Đồng bộ ngân hàng (SePay)",
}


async def get_feature_usage(db: AsyncSession) -> FeatureUsageOut:
    tx_counts = (
        await db.execute(select(Transaction.source, func.count(Transaction.id)).group_by(Transaction.source))
    ).all()
    tx_by_source = dict(tx_counts)

    chat_count = await db.scalar(select(func.count(ChatMessage.id)).where(ChatMessage.role == ChatRole.user)) or 0
    goal_count = await db.scalar(select(func.count(Goal.id))) or 0
    budget_count = (await db.scalar(select(func.count(Budget.id))) or 0) + (
        await db.scalar(select(func.count(OverallBudget.id))) or 0
    )
    custom_category_count = await db.scalar(
        select(func.count(Category.id)).where(Category.user_id.is_not(None))
    ) or 0
    bank_link_count = await db.scalar(select(func.count(BankAccount.id))) or 0

    items = [
        FeatureUsageItem(feature=label, count=tx_by_source.get(src, 0)) for src, label in _TX_SOURCE_LABELS.items()
    ] + [
        FeatureUsageItem(feature="Chat với AI", count=chat_count),
        FeatureUsageItem(feature="Đặt ngân sách", count=budget_count),
        FeatureUsageItem(feature="Tạo mục tiêu tiết kiệm", count=goal_count),
        FeatureUsageItem(feature="Danh mục tuỳ chỉnh", count=custom_category_count),
        FeatureUsageItem(feature="Liên kết tài khoản ngân hàng", count=bank_link_count),
    ]
    items.sort(key=lambda item: item.count, reverse=True)
    return FeatureUsageOut(items=items)


# (name, monthly price VND, share of total mock subscribers) — invented figures
# for demo purposes only; the app has no real pricing yet.
_MOCK_PLANS = [
    ("Cơ bản", 39_000, 0.65),
    ("Plus", 89_000, 0.25),
    ("Pro", 199_000, 0.10),
]


def _seeded_fraction(key: str) -> float:
    """Deterministic pseudo-random in [0, 1) from a string key — stable across
    requests (no flicker on refresh), unlike random.random()."""
    digest = hashlib.sha256(key.encode()).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


async def get_mock_revenue(db: AsyncSession) -> RevenueMockOut:
    total_users = await db.scalar(select(func.count(User.id))) or 0
    # ~12% of users assumed paying — a plausible freemium conversion rate, not a
    # real measured number (there's no billing system to measure from yet).
    total_subs = max(0, round(total_users * 0.12))

    by_plan: list[RevenuePlanBreakdown] = []
    total_revenue = 0
    assigned = 0
    for i, (name, price, share) in enumerate(_MOCK_PLANS):
        subs = round(total_subs * share) if i < len(_MOCK_PLANS) - 1 else total_subs - assigned
        assigned += subs
        revenue = subs * price
        total_revenue += revenue
        by_plan.append(RevenuePlanBreakdown(plan=name, subscribers=subs, price=price, revenue=revenue))

    avg_price = round(total_revenue / total_subs) if total_subs else 0
    today = datetime.utcnow().date()
    by_period: list[RevenuePeriodPoint] = []
    for i in range(5, -1, -1):
        month_index = today.month - 1 - i
        year = today.year + month_index // 12
        month = month_index % 12 + 1
        period_key = f"{year}-{month:02d}"
        growth = 0.55 + 0.09 * (5 - i)  # ramps from ~55% to 100% of current subs over 6 months
        jitter = 0.9 + 0.2 * _seeded_fraction(f"vunli-revenue-{period_key}")
        subs_this_month = max(0, round(total_subs * growth * jitter))
        by_period.append(
            RevenuePeriodPoint(period=period_key, subscriptions=subs_this_month, revenue=subs_this_month * avg_price)
        )

    return RevenueMockOut(
        total_revenue=total_revenue,
        total_subscriptions=total_subs,
        by_plan=by_plan,
        by_period=by_period,
    )
