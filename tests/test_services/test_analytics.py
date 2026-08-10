from datetime import date

import pytest
import pytest_asyncio

from src.db.models import Category, Role, Transaction, TxType, User
from src.services.analytics import income_expense_totals, recent_monthly_averages, spending_by_category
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
