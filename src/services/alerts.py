"""Threshold-based ops alerting — the piece admin observability was missing entirely:
without this, a dead DB or a spiking error rate is only visible if someone happens to
open /admin/dashboard. Runs on the same in-process scheduler pattern as
src/services/scheduler.py (see main.py's lifespan), checking each condition and
emailing the configured admin address on a state *transition* (not on every tick, so a
still-broken dependency doesn't re-send every interval_seconds)."""

import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.db.base import AsyncSessionLocal
from src.db.models import AgentLog, AgentStatus
from src.services.email import send_email_sync
from src.services.health import check_database, check_llm_status

logger = logging.getLogger(__name__)

# Per-process de-dupe: only fire when a condition transitions from clear -> breaching,
# and only clear it once the condition actually recovers. A single backend process runs
# the scheduler, so in-memory state is sufficient — no need for a DB table.
_active_alerts: set[str] = set()

ERROR_RATE_WINDOW = 20  # most recent agent_logs rows to compute a rolling error rate from


async def _recent_error_rate(db: AsyncSession) -> float | None:
    """None when there isn't enough recent activity to judge — never divide by zero,
    never report a rate off a single fluky call."""
    recent_statuses = (
        await db.scalars(select(AgentLog.status).order_by(AgentLog.created_at.desc()).limit(ERROR_RATE_WINDOW))
    ).all()
    if len(recent_statuses) < 5:
        return None
    errors = sum(1 for s in recent_statuses if s == AgentStatus.error)
    return errors / len(recent_statuses) * 100


async def _send_alert_email(subject: str, body: str) -> None:
    settings = get_settings()
    if not settings.admin_alert_email:
        logger.warning("Alert triggered but admin_alert_email is not configured: %s", subject)
        return
    try:
        await asyncio.to_thread(send_email_sync, settings.admin_alert_email, subject, body)
    except Exception:
        logger.error("Failed to send alert email: %s", subject, exc_info=True)


async def _fire(key: str, subject: str, body: str) -> None:
    if key in _active_alerts:
        return  # already firing — don't re-send every tick
    _active_alerts.add(key)
    logger.warning("ALERT firing: %s", subject)
    await _send_alert_email(subject, body)


def _clear(key: str) -> None:
    _active_alerts.discard(key)


async def check_and_send_alerts(db: AsyncSession) -> None:
    """Evaluate every threshold condition once. Safe to call on any schedule — each
    check is read-only and independent of the others."""
    settings = get_settings()

    if await check_database(db):
        _clear("database_offline")
    else:
        await _fire(
            "database_offline",
            "[FinMate] Database offline",
            "Health check thất bại: không kết nối được cơ sở dữ liệu. Kiểm tra ngay.",
        )

    if check_llm_status() == "online":
        _clear("missing_api_key")
    else:
        await _fire(
            "missing_api_key",
            "[FinMate] AI model chưa cấu hình API key",
            "llm_api_key_configured() trả về False — AI agent sẽ không hoạt động cho tới khi cấu hình lại.",
        )

    error_rate = await _recent_error_rate(db)
    if error_rate is None or error_rate < settings.error_rate_alert_threshold:
        _clear("error_rate_spike")
    else:
        await _fire(
            "error_rate_spike",
            "[FinMate] Tỉ lệ lỗi AI agent tăng cao",
            f"Tỉ lệ lỗi trong {ERROR_RATE_WINDOW} lần gọi agent gần nhất: {error_rate:.1f}% "
            f"(ngưỡng cảnh báo: {settings.error_rate_alert_threshold}%).",
        )


async def alert_scheduler_loop(interval_seconds: int) -> None:
    """Runs forever until cancelled. Checks immediately on startup, then every
    interval_seconds — same shape as spending_pattern_scheduler_loop."""
    while True:
        try:
            async with AsyncSessionLocal() as session:
                await check_and_send_alerts(session)
        except Exception:
            logger.warning("Alert scheduler tick failed", exc_info=True)
        await asyncio.sleep(interval_seconds)
