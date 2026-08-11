"""Calendar-triggered spending-pattern nudge — unlike src/services/notifications.py
(which fires from a write, e.g. a new transaction), this has nothing to write-trigger
off of: "you're approaching your usual overspend window" is a fact about the calendar
date, not about any single action, so it needs a live background check instead. See
src/services/scheduler.py for what drives this on an interval.
"""

from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Notification, NotificationSeverity, NotificationType
from src.services.analytics import detect_overspend_pattern

# How many days ahead of the flagged window to warn the user, so they can act before
# they're already in it rather than after.
LEAD_DAYS = 2


async def check_and_notify_spending_pattern(session: AsyncSession, user_id: int, today: date | None = None) -> None:
    """Idempotent per (user, month): only ever raises one notification per user per
    calendar month, no matter how many times this is called during that month."""
    today = today or date.today()
    current_period = today.strftime("%Y-%m")

    pattern = await detect_overspend_pattern(session, user_id, exclude_period=current_period)
    if pattern is None:
        return

    bucket_start_day = pattern["bucket"] * 7 + 1
    days_until_window = bucket_start_day - today.day
    if not (0 <= days_until_window <= LEAD_DAYS):
        return

    month_start = datetime(today.year, today.month, 1)
    already_notified = await session.scalar(
        select(Notification).where(
            Notification.user_id == user_id,
            Notification.type == NotificationType.spending_pattern_alert,
            Notification.created_at >= month_start,
        )
    )
    if already_notified is not None:
        return

    session.add(
        Notification(
            user_id=user_id,
            type=NotificationType.spending_pattern_alert,
            title="Sắp đến giai đoạn bạn thường chi tiêu nhiều",
            body=(
                f"Trong {len(pattern['months_used'])} tháng gần đây, bạn thường chi tiêu nhiều hơn khoảng "
                f"{pattern['pct_above_baseline']}% vào khoảng ngày {pattern['day_range']} hàng tháng "
                f"(trung bình {pattern['avg_amount']:,}đ giai đoạn này). Hãy chú ý ngân sách nhé."
            ),
            severity=NotificationSeverity.info,
            ref_type="spending_pattern",
            ref_id=None,
        )
    )
    await session.commit()
