from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy import select

from src.db.models import Category, Notification, NotificationType, Role, Transaction, TxType, User
from src.services.spending_pattern import check_and_notify_spending_pattern
from tests.conftest import make_test_session_factory


@pytest_asyncio.fixture
async def seeded_session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))
        for month in (6, 7):
            for day, amount in ((3, -50_000), (10, -50_000), (18, -50_000), (25, -350_000)):
                session.add(
                    Transaction(
                        user_id=1, category_id=1, tx_date=date(2025, month, day),
                        description="x", type=TxType.chi, amount=amount,
                    )
                )
        await session.commit()

    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_notification_created_and_idempotent_per_month(seeded_session_factory):
    async with seeded_session_factory() as session:
        await check_and_notify_spending_pattern(session, user_id=1, today=date(2025, 8, 20))

    async with seeded_session_factory() as session:
        rows = (await session.execute(select(Notification).where(Notification.user_id == 1))).scalars().all()
    assert len(rows) == 1
    assert rows[0].type == NotificationType.spending_pattern_alert
    assert rows[0].ref_type == "spending_pattern"
    assert "22-cuối tháng" in rows[0].body

    # Calling again later the same month must not raise a second notification.
    async with seeded_session_factory() as session:
        await check_and_notify_spending_pattern(session, user_id=1, today=date(2025, 8, 21))
    async with seeded_session_factory() as session:
        rows = (await session.execute(select(Notification).where(Notification.user_id == 1))).scalars().all()
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_no_notification_outside_lead_window(seeded_session_factory):
    # Day 5 is nowhere near the flagged bucket 3 window (starts day 22, 2-day lead).
    async with seeded_session_factory() as session:
        await check_and_notify_spending_pattern(session, user_id=1, today=date(2025, 8, 5))
    async with seeded_session_factory() as session:
        rows = (await session.execute(select(Notification).where(Notification.user_id == 1))).scalars().all()
    assert rows == []


@pytest.mark.asyncio
async def test_no_notification_without_enough_history(seeded_session_factory):
    async with seeded_session_factory() as session:
        await check_and_notify_spending_pattern(session, user_id=999, today=date(2025, 8, 20))
    async with seeded_session_factory() as session:
        rows = (await session.execute(select(Notification).where(Notification.user_id == 999))).scalars().all()
    assert rows == []
