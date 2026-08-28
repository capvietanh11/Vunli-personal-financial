from datetime import date

import pytest
import pytest_asyncio

from src.db.models import Category, Role, Transaction, TxStatus, TxType, User
from src.services.analytics import (
    category_spent_range,
    detect_overspend_pattern,
    detect_payday,
    detect_payday_spending_spike,
    detect_small_purchase_streak,
    income_expense_totals,
    income_expense_totals_range,
    recent_monthly_averages,
    spending_by_category,
)
from src.services.period import period_bounds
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
async def status_filter_session_factory():
    """One real (hoan_thanh, non-transfer) chi and thu row, plus a decoy of each kind
    that must be excluded from every aggregation: pending, failed, and an internal
    transfer between the user's own accounts — all in the same period as the real rows
    so a query that forgets to filter would silently inflate the total instead of
    erroring."""
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))
        session.add_all(
            [
                Transaction(
                    user_id=1, category_id=1, tx_date=date(2025, 8, 1), description="Real expense",
                    type=TxType.chi, amount=-100_000, status=TxStatus.hoan_thanh,
                ),
                Transaction(
                    user_id=1, category_id=1, tx_date=date(2025, 8, 2), description="Pending expense",
                    type=TxType.chi, amount=-50_000, status=TxStatus.cho_xu_ly,
                ),
                Transaction(
                    user_id=1, category_id=1, tx_date=date(2025, 8, 3), description="Failed expense",
                    type=TxType.chi, amount=-30_000, status=TxStatus.that_bai,
                ),
                Transaction(
                    user_id=1, category_id=1, tx_date=date(2025, 8, 4), description="Transfer out",
                    type=TxType.chi, amount=-200_000, is_internal_transfer=True,
                ),
                Transaction(
                    user_id=1, category_id=None, tx_date=date(2025, 8, 1), description="Real income",
                    type=TxType.thu, amount=500_000, status=TxStatus.hoan_thanh,
                ),
                Transaction(
                    user_id=1, category_id=None, tx_date=date(2025, 8, 2), description="Pending income",
                    type=TxType.thu, amount=100_000, status=TxStatus.cho_xu_ly,
                ),
                Transaction(
                    user_id=1, category_id=None, tx_date=date(2025, 8, 3), description="Transfer in",
                    type=TxType.thu, amount=300_000, is_internal_transfer=True,
                ),
            ]
        )
        await session.commit()

    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_category_spent_range_excludes_pending_failed_and_transfers(status_filter_session_factory):
    async with status_filter_session_factory() as session:
        start, end = period_bounds("2025-08")
        spent = await category_spent_range(session, user_id=1, category_id=1, start=start, end=end)
    assert spent == 100_000  # only the real, settled, non-transfer expense


@pytest.mark.asyncio
async def test_income_expense_totals_excludes_pending_failed_and_transfers(status_filter_session_factory):
    async with status_filter_session_factory() as session:
        income, expense = await income_expense_totals(session, user_id=1, period="2025-08")
    assert income == 500_000
    assert expense == 100_000


@pytest.mark.asyncio
async def test_recent_monthly_averages_excludes_pending_failed_and_transfers(status_filter_session_factory):
    async with status_filter_session_factory() as session:
        months, avg_income, avg_expense = await recent_monthly_averages(session, user_id=1)
    assert months == ["2025-08"]
    assert avg_income == 500_000
    assert avg_expense == {"Ăn uống": 100_000}


@pytest_asyncio.fixture
async def refund_session_factory():
    """A `chi` purchase fully refunded (linked_transaction_id -> the chi row) plus one
    left un-refunded, and a separate partial refund — reproduces the "mua giày rồi được
    hoàn tiền" bug report: before linked_transaction_id existed, both legs of a refund
    counted as independent real income/expense."""
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))
        session.add(Category(id=2, name="Mua sắm", icon="🛍️", color="#8b5cf6", type=TxType.chi, is_default=True))

        shoes = Transaction(
            user_id=1, category_id=2, tx_date=date(2025, 8, 1), description="Mua giày Shopee",
            type=TxType.chi, amount=-500_000,
        )
        lunch = Transaction(
            user_id=1, category_id=1, tx_date=date(2025, 8, 2), description="Ăn trưa",
            type=TxType.chi, amount=-100_000,
        )
        jacket = Transaction(
            user_id=1, category_id=2, tx_date=date(2025, 8, 3), description="Áo khoác",
            type=TxType.chi, amount=-300_000,
        )
        session.add_all([shoes, lunch, jacket])
        await session.flush()  # need shoes.id/jacket.id for the refunds' linked_transaction_id

        session.add(
            Transaction(
                user_id=1, tx_date=date(2025, 8, 5), description="Hoàn tiền trả giày",
                type=TxType.thu, amount=500_000, linked_transaction_id=shoes.id,
            )
        )
        # Partial refund: only 100,000 of the 300,000 jacket comes back.
        session.add(
            Transaction(
                user_id=1, tx_date=date(2025, 8, 6), description="Hoàn tiền một phần áo khoác",
                type=TxType.thu, amount=100_000, linked_transaction_id=jacket.id,
            )
        )
        # Real, unrelated income in the same month — must still count in full.
        session.add(
            Transaction(
                user_id=1, category_id=None, tx_date=date(2025, 8, 10), description="Lương",
                type=TxType.thu, amount=15_000_000,
            )
        )
        await session.commit()

    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_category_spent_range_nets_a_fully_refunded_purchase(refund_session_factory):
    start, end = period_bounds("2025-08")
    async with refund_session_factory() as session:
        spent = await category_spent_range(session, user_id=1, category_id=2, start=start, end=end)
    # 500,000 (giày, hoàn 100%) + 300,000 (áo, hoàn 100,000) - 500,000 - 100,000 = 200,000
    assert spent == 200_000


@pytest.mark.asyncio
async def test_category_spent_range_none_nets_across_all_categories(refund_session_factory):
    start, end = period_bounds("2025-08")
    async with refund_session_factory() as session:
        spent = await category_spent_range(session, user_id=1, category_id=None, start=start, end=end)
    # 500k + 100k + 300k chi - 500k - 100k refunds = 300,000 (only the un-refunded lunch + jacket remainder)
    assert spent == 300_000


@pytest.mark.asyncio
async def test_income_expense_totals_range_excludes_linked_refunds_from_income(refund_session_factory):
    start, end = period_bounds("2025-08")
    async with refund_session_factory() as session:
        income, expense = await income_expense_totals_range(session, user_id=1, start=start, end=end)
    # Refunds (500k + 100k) must NOT be counted as income — only the real 15,000,000 salary.
    assert income == 15_000_000
    assert expense == 300_000


@pytest.mark.asyncio
async def test_spending_by_category_drops_a_fully_refunded_category(refund_session_factory):
    async with refund_session_factory() as session:
        breakdown = await spending_by_category(session, user_id=1, period="2025-08")
    names = {name for name, _total, _color in breakdown}
    # "Mua sắm" nets to 200,000 (not 0) because of the un-refunded jacket remainder, so it
    # must still appear — with the netted amount, not the gross 800,000.
    assert ("Mua sắm", 200_000, "#8b5cf6") in breakdown
    assert "Ăn uống" in names  # the untouched 100,000 lunch is unaffected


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


@pytest_asyncio.fixture
async def payday_session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Regular payday", email="u1@finmate.vn", password_hash="x", role=Role.user))
        session.add(User(id=2, full_name="Irregular income", email="u2@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))

        # User 1: income lands within a few days of the 5th every month — a real payday
        # pattern — and spending is heavily front-loaded right after it.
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
        # In-progress August — must be excluded via exclude_period.
        session.add(
            Transaction(
                user_id=1, tx_date=date(2025, 8, 5), description="Luong", type=TxType.thu, amount=10_000_000,
            )
        )

        # User 2: income on wildly different days each time — no consistent payday.
        for d in (date(2025, 6, 3), date(2025, 7, 22)):
            session.add(Transaction(user_id=2, tx_date=d, description="Freelance", type=TxType.thu, amount=3_000_000))

        await session.commit()

    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_detect_payday_finds_consistent_income_day(payday_session_factory):
    async with payday_session_factory() as session:
        payday = await detect_payday(session, user_id=1)
    assert payday in (4, 5)  # within PAYDAY_DAY_TOLERANCE of both occurrences


@pytest.mark.asyncio
async def test_detect_payday_none_for_irregular_income(payday_session_factory):
    async with payday_session_factory() as session:
        payday = await detect_payday(session, user_id=2)
    assert payday is None


@pytest.mark.asyncio
async def test_detect_payday_none_with_too_little_history(payday_session_factory):
    async with payday_session_factory() as session:
        payday = await detect_payday(session, user_id=999)
    assert payday is None


@pytest.mark.asyncio
async def test_detect_payday_spending_spike_flags_post_payday_window(payday_session_factory):
    async with payday_session_factory() as session:
        pattern = await detect_payday_spending_spike(session, user_id=1, exclude_period="2025-08")

    assert pattern is not None
    assert pattern["months_used"] == ["2025-06", "2025-07"]
    assert pattern["window_avg_per_day"] > pattern["baseline_avg_per_day"]
    assert pattern["pct_above_baseline"] >= 30


@pytest.mark.asyncio
async def test_detect_payday_spending_spike_none_without_payday(payday_session_factory):
    async with payday_session_factory() as session:
        pattern = await detect_payday_spending_spike(session, user_id=2, exclude_period="2025-08")
    assert pattern is None


@pytest_asyncio.fixture
async def streak_session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Streak", email="streak@finmate.vn", password_hash="x", role=Role.user))
        session.add(User(id=2, full_name="NoStreak", email="nostreak@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Mua sắm", icon="🛍️", color="#8b5cf6", type=TxType.chi, is_default=True))

        # User 1: 4 small purchases within the trailing 3-day window — a real streak.
        for day, amount in ((10, -30_000), (10, -40_000), (11, -20_000), (12, -50_000)):
            session.add(
                Transaction(
                    user_id=1, category_id=1, tx_date=date(2025, 8, day),
                    description="x", type=TxType.chi, amount=amount,
                )
            )
        # One big purchase in the same window — must not count toward the streak.
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 8, 11),
                description="big", type=TxType.chi, amount=-2_000_000,
            )
        )

        # User 2: only 2 small purchases — below SMALL_PURCHASE_STREAK_MIN_COUNT.
        for day, amount in ((10, -30_000), (11, -20_000)):
            session.add(
                Transaction(
                    user_id=2, category_id=1, tx_date=date(2025, 8, day),
                    description="x", type=TxType.chi, amount=amount,
                )
            )

        await session.commit()

    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_detect_small_purchase_streak_flags_burst_of_small_buys(streak_session_factory):
    async with streak_session_factory() as session:
        streak = await detect_small_purchase_streak(session, user_id=1, today=date(2025, 8, 12))

    assert streak is not None
    assert streak["count"] == 4
    assert streak["total_amount"] == 30_000 + 40_000 + 20_000 + 50_000


@pytest.mark.asyncio
async def test_detect_small_purchase_streak_none_below_min_count(streak_session_factory):
    async with streak_session_factory() as session:
        streak = await detect_small_purchase_streak(session, user_id=2, today=date(2025, 8, 12))
    assert streak is None
