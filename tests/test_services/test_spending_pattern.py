from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy import select

from src.db.models import Category, Notification, NotificationType, Role, Transaction, TxType, User
from src.services.spending_pattern import (
    check_and_notify_payday_spike,
    check_and_notify_purchase_streak,
    check_and_notify_spending_pattern,
)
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


@pytest_asyncio.fixture
async def payday_session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))
        for month, income_day in ((6, 5), (7, 4)):
            session.add(
                Transaction(
                    user_id=1, tx_date=date(2025, month, income_day), description="Luong",
                    type=TxType.thu, amount=10_000_000,
                )
            )
            for day, amount in ((income_day + 1, -800_000), (income_day + 2, -700_000), (20, -50_000)):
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
async def test_payday_spike_notification_created_and_idempotent_per_month(payday_session_factory):
    # Payday lands around day 4-5, lead window is 2 days -> day 3 is inside it.
    async with payday_session_factory() as session:
        await check_and_notify_payday_spike(session, user_id=1, today=date(2025, 8, 3))

    async with payday_session_factory() as session:
        rows = (await session.execute(select(Notification).where(Notification.user_id == 1))).scalars().all()
    assert len(rows) == 1
    assert rows[0].type == NotificationType.payday_spending_spike
    assert rows[0].ref_type == "payday_spending_spike"

    async with payday_session_factory() as session:
        await check_and_notify_payday_spike(session, user_id=1, today=date(2025, 8, 4))
    async with payday_session_factory() as session:
        rows = (await session.execute(select(Notification).where(Notification.user_id == 1))).scalars().all()
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_no_payday_notification_outside_lead_window(payday_session_factory):
    async with payday_session_factory() as session:
        await check_and_notify_payday_spike(session, user_id=1, today=date(2025, 8, 20))
    async with payday_session_factory() as session:
        rows = (await session.execute(select(Notification).where(Notification.user_id == 1))).scalars().all()
    assert rows == []


@pytest_asyncio.fixture
async def streak_session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Mua sắm", icon="🛍️", color="#8b5cf6", type=TxType.chi, is_default=True))
        for day, amount in ((10, -30_000), (10, -40_000), (11, -20_000), (12, -50_000)):
            session.add(
                Transaction(
                    user_id=1, category_id=1, tx_date=date(2025, 8, day),
                    description="x", type=TxType.chi, amount=amount,
                )
            )
        await session.commit()

    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_purchase_streak_notification_created_and_deduped_within_window(streak_session_factory):
    async with streak_session_factory() as session:
        await check_and_notify_purchase_streak(session, user_id=1, today=date(2025, 8, 12))

    async with streak_session_factory() as session:
        rows = (await session.execute(select(Notification).where(Notification.user_id == 1))).scalars().all()
    assert len(rows) == 1
    assert rows[0].type == NotificationType.small_purchase_streak
    assert rows[0].ref_type == "small_purchase_streak"

    # Calling again the next day (still within the dedupe window) must not duplicate.
    async with streak_session_factory() as session:
        await check_and_notify_purchase_streak(session, user_id=1, today=date(2025, 8, 13))
    async with streak_session_factory() as session:
        rows = (await session.execute(select(Notification).where(Notification.user_id == 1))).scalars().all()
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_no_purchase_streak_notification_without_a_streak(streak_session_factory):
    async with streak_session_factory() as session:
        await check_and_notify_purchase_streak(session, user_id=999, today=date(2025, 8, 12))
    async with streak_session_factory() as session:
        rows = (await session.execute(select(Notification).where(Notification.user_id == 999))).scalars().all()
    assert rows == []
