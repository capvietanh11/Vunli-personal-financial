from datetime import date

import pytest
import pytest_asyncio

from src.db.models import Category, Role, Transaction, TxType, User
from src.services.analytics import (
    detect_overspend_pattern,
    income_expense_totals,
    recent_monthly_averages,
    spending_by_category,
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
        session.add(Category(id=2, name="Mua sắm", icon="🛍️", color="#8b5cf6", type=TxType.chi, is_default=True))
        session.add_all(
            [
                Transaction(user_id=1, category_id=1, tx_date=date(2025, 8, 1), description="Ăn trưa", type=TxType.chi, amount=-65_000),
                Transaction(user_id=1, category_id=2, tx_date=date(2025, 8, 3), description="Áo", type=TxType.chi, amount=-200_000),
                Transaction(user_id=1, category_id=None, tx_date=date(2025, 8, 4), description="Khác", type=TxType.chi, amount=-10_000),
                Transaction(user_id=1, category_id=None, tx_date=date(2025, 8, 5), description="Lương", type=TxType.thu, amount=15_000_000),
                # Outside the target period — must not be counted.
                Transaction(user_id=1, category_id=1, tx_date=date(2025, 7, 1), description="Tháng trước", type=TxType.chi, amount=-999_999),
            ]
        )
        await session.commit()

    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_income_expense_totals_sums_only_the_target_period(seeded_session_factory):
    async with seeded_session_factory() as session:
        income, expense = await income_expense_totals(session, user_id=1, period="2025-08")
    assert income == 15_000_000
    assert expense == 275_000  # 65,000 + 200,000 + 10,000


@pytest.mark.asyncio
async def test_income_expense_totals_zero_for_empty_period(seeded_session_factory):
    async with seeded_session_factory() as session:
        income, expense = await income_expense_totals(session, user_id=1, period="2025-01")
    assert (income, expense) == (0, 0)


@pytest.mark.asyncio
async def test_spending_by_category_groups_and_sorts_desc(seeded_session_factory):
    async with seeded_session_factory() as session:
        breakdown = await spending_by_category(session, user_id=1, period="2025-08")

    assert breakdown[0] == ("Mua sắm", 200_000, "#8b5cf6")
    assert breakdown[1] == ("Ăn uống", 65_000, "#f59e0b")
    assert breakdown[2] == ("Khác", 10_000, "#94a3b8")


@pytest.mark.asyncio
async def test_spending_by_category_excludes_other_periods_and_users(seeded_session_factory):
    async with seeded_session_factory() as session:
        breakdown = await spending_by_category(session, user_id=1, period="2025-08")
    total = sum(amount for _name, amount, _color in breakdown)
    assert total == 275_000  # the 999,999 from July must not leak in


@pytest.mark.asyncio
async def test_recent_monthly_averages_excludes_given_period(seeded_session_factory):
    # Without exclude_period, both July (999,999) and August (275,000) count, averaged over 2.
    async with seeded_session_factory() as session:
        months, _avg_income, avg_expense = await recent_monthly_averages(session, user_id=1)
    assert months == ["2025-07", "2025-08"]
    assert avg_expense["Ăn uống"] == round((999_999 + 65_000) / 2)

    # Excluding the in-progress month (August) leaves July as the sole, uncontaminated
    # baseline — this is what a caller mid-way through August should pass in.
    async with seeded_session_factory() as session:
        months, _avg_income, avg_expense = await recent_monthly_averages(session, user_id=1, exclude_period="2025-08")
    assert months == ["2025-07"]
    assert avg_expense["Ăn uống"] == 999_999


@pytest.mark.asyncio
async def test_recent_monthly_averages_empty_history(seeded_session_factory):
    async with seeded_session_factory() as session:
        months, avg_income, avg_expense = await recent_monthly_averages(session, user_id=2)
    assert (months, avg_income, avg_expense) == ([], 0, {})


@pytest_asyncio.fixture
async def pattern_session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(User(id=2, full_name="OneMonth", email="one@finmate.vn", password_hash="x", role=Role.user))
        session.add(User(id=3, full_name="Even", email="even@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))

        for month in (6, 7):
            # Small, even spend in the first three week-buckets, a clear spike in the
            # last (days 22-31) — a real "usually overspends late in the month" shape.
            for day, amount in ((3, -50_000), (10, -50_000), (18, -50_000), (25, -350_000)):
                session.add(
                    Transaction(
                        user_id=1, category_id=1, tx_date=date(2025, month, day),
                        description="x", type=TxType.chi, amount=amount,
                    )
                )
        # A still-in-progress August — must be excluded via exclude_period, not averaged in.
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 8, 1),
                description="x", type=TxType.chi, amount=-9_999_999,
            )
        )

        # Only one completed month of history — below MIN_MONTHS_FOR_PATTERN.
        session.add(
            Transaction(
                user_id=2, category_id=1, tx_date=date(2025, 7, 25),
                description="x", type=TxType.chi, amount=-500_000,
            )
        )

        # Two completed months, but spend is even across the whole month — no bucket
        # should stand out past PATTERN_THRESHOLD_PCT.
        for month in (6, 7):
            for day in (3, 10, 18, 25):
                session.add(
                    Transaction(
                        user_id=3, category_id=1, tx_date=date(2025, month, day),
                        description="x", type=TxType.chi, amount=-100_000,
                    )
                )

        await session.commit()

    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_detect_overspend_pattern_flags_the_standout_bucket(pattern_session_factory):
    async with pattern_session_factory() as session:
        pattern = await detect_overspend_pattern(session, user_id=1, exclude_period="2025-08")

    assert pattern is not None
    assert pattern["months_used"] == ["2025-06", "2025-07"]
    assert pattern["bucket"] == 3
    assert pattern["day_range"] == "22-cuối tháng"
    assert pattern["avg_amount"] == 350_000
    assert pattern["baseline_avg"] == 125_000  # (50k+50k+50k+350k) / 4
    assert pattern["pct_above_baseline"] == 180  # (350k - 125k) / 125k * 100


@pytest.mark.asyncio
async def test_detect_overspend_pattern_insufficient_months(pattern_session_factory):
    async with pattern_session_factory() as session:
        pattern = await detect_overspend_pattern(session, user_id=2, exclude_period="2025-08")
    assert pattern is None


@pytest.mark.asyncio
async def test_detect_overspend_pattern_no_standout_bucket(pattern_session_factory):
    async with pattern_session_factory() as session:
        pattern = await detect_overspend_pattern(session, user_id=3, exclude_period="2025-08")
    assert pattern is None


@pytest.mark.asyncio
async def test_detect_overspend_pattern_no_history(pattern_session_factory):
    async with pattern_session_factory() as session:
        pattern = await detect_overspend_pattern(session, user_id=999, exclude_period="2025-08")
    assert pattern is None
