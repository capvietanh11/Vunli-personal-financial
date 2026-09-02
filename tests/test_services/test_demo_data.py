from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy import func, select

from src.db.models import Budget, Goal, Transaction, TxType, User
from src.services.demo_data import (
    DEMO_BUDGETS,
    DEMO_USER_EMAIL,
    MOCK_MONTHS,
    MOCK_TX_PER_MONTH,
    MOCK_USERS,
    demo_data_status,
    reset_demo_data,
    seed_demo_data,
)
from tests.conftest import make_test_session_factory


@pytest_asyncio.fixture
async def session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_seed_creates_all_mock_users_with_expected_transaction_count(session_factory):
    async with session_factory() as session:
        result = await seed_demo_data(session)

    assert result["mock_users_seeded"] == len(MOCK_USERS)
    assert result["mock_transactions"] == len(MOCK_USERS) * MOCK_MONTHS * MOCK_TX_PER_MONTH

    async with session_factory() as session:
        for spec in MOCK_USERS:
            user = await session.scalar(select(User).where(User.email == spec["email"]))
            assert user is not None
            assert user.full_name == spec["name"]

            count = await session.scalar(select(func.count(Transaction.id)).where(Transaction.user_id == user.id))
            assert count == MOCK_MONTHS * MOCK_TX_PER_MONTH

            income_count = await session.scalar(
                select(func.count(Transaction.id)).where(Transaction.user_id == user.id, Transaction.type == TxType.thu)
            )
            assert income_count == MOCK_MONTHS  # exactly one salary per month

            total_income = await session.scalar(
                select(func.sum(Transaction.amount)).where(Transaction.user_id == user.id, Transaction.type == TxType.thu)
            )
            assert total_income == spec["monthly_income"] * MOCK_MONTHS


@pytest.mark.asyncio
async def test_seed_is_idempotent_for_mock_users(session_factory):
    async with session_factory() as session:
        first = await seed_demo_data(session)
    assert first["mock_users_seeded"] == len(MOCK_USERS)

    async with session_factory() as session:
        second = await seed_demo_data(session)
    assert second["mock_users_seeded"] == 0  # already have transactions, not re-seeded

    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == MOCK_USERS[0]["email"]))
        count = await session.scalar(select(func.count(Transaction.id)).where(Transaction.user_id == user.id))
        assert count == MOCK_MONTHS * MOCK_TX_PER_MONTH  # not doubled


@pytest.mark.asyncio
async def test_reset_clears_mock_user_transactions_but_keeps_users(session_factory):
    async with session_factory() as session:
        await seed_demo_data(session)

    async with session_factory() as session:
        await reset_demo_data(session)

    async with session_factory() as session:
        for spec in MOCK_USERS:
            user = await session.scalar(select(User).where(User.email == spec["email"]))
            assert user is not None  # user survives reset

            count = await session.scalar(select(func.count(Transaction.id)).where(Transaction.user_id == user.id))
            assert count == 0


@pytest.mark.asyncio
async def test_reseed_after_reset_repopulates_mock_users(session_factory):
    async with session_factory() as session:
        await seed_demo_data(session)
    async with session_factory() as session:
        await reset_demo_data(session)
    async with session_factory() as session:
        result = await seed_demo_data(session)

    assert result["mock_users_seeded"] == len(MOCK_USERS)


@pytest.mark.asyncio
async def test_mock_transactions_never_dated_in_the_future(session_factory):
    from datetime import date

    async with session_factory() as session:
        await seed_demo_data(session)

    today = date.today()
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == MOCK_USERS[0]["email"]))
        rows = (await session.scalars(select(Transaction).where(Transaction.user_id == user.id))).all()
        assert rows
        for tx in rows:
            assert tx.tx_date <= today


@pytest.mark.asyncio
async def test_seed_gives_mock_users_budgets_and_goals(session_factory):
    """bich/hung/lan/quan previously only got Transactions + Subscription — no Budget
    or Goal rows at all, so their Budget/Goal pages (and the agent asked about them)
    were permanently empty regardless of when the seed ran."""
    async with session_factory() as session:
        await seed_demo_data(session)

    current_period = date.today().strftime("%Y-%m")
    async with session_factory() as session:
        for spec in MOCK_USERS:
            user = await session.scalar(select(User).where(User.email == spec["email"]))
            budget_count = await session.scalar(
                select(func.count(Budget.id)).where(Budget.user_id == user.id, Budget.period == current_period)
            )
            assert budget_count > 0
            goal_count = await session.scalar(select(func.count(Goal.id)).where(Goal.user_id == user.id))
            assert goal_count > 0


@pytest.mark.asyncio
async def test_budgets_backfill_for_every_past_month_with_transactions(session_factory):
    """Budgets used to only be ensured for the current period, so a mock user's earlier
    MOCK_MONTHS-1 months of transaction history had zero matching Budget rows — clicking
    into a past month on the Ngân sách page showed nothing despite real spending there."""
    async with session_factory() as session:
        await seed_demo_data(session)

    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == MOCK_USERS[0]["email"]))
        tx_periods = {
            row.strftime("%Y-%m")
            for row in (await session.scalars(select(Transaction.tx_date).where(Transaction.user_id == user.id))).all()
        }
        assert len(tx_periods) == MOCK_MONTHS  # sanity: the seeded history spans MOCK_MONTHS distinct months
        for period in tx_periods:
            budget_count = await session.scalar(
                select(func.count(Budget.id)).where(Budget.user_id == user.id, Budget.period == period)
            )
            assert budget_count > 0, f"no budget rows for {period}"


@pytest.mark.asyncio
async def test_budgets_are_refreshed_for_a_new_period_without_duplicating(session_factory):
    """Budget rows are looked up by an exact period match, so a set seeded once under
    an old month must not stay stuck there forever — re-seeding should add rows for
    the current period (leaving the stale ones alone) without doubling up on repeat calls."""
    async with session_factory() as session:
        await seed_demo_data(session)

    stale_period = "2000-01"
    async with session_factory() as session:
        demo_user = await session.scalar(select(User).where(User.email == DEMO_USER_EMAIL))
        current_period = date.today().strftime("%Y-%m")
        rows = (
            await session.scalars(select(Budget).where(Budget.user_id == demo_user.id, Budget.period == current_period))
        ).all()
        for row in rows:
            row.period = stale_period
        await session.commit()

    async with session_factory() as session:
        result = await seed_demo_data(session)
    assert result["budgets"] == len(DEMO_BUDGETS)  # current-period rows recreated

    async with session_factory() as session:
        demo_user = await session.scalar(select(User).where(User.email == DEMO_USER_EMAIL))
        current_period = date.today().strftime("%Y-%m")
        current_count = await session.scalar(
            select(func.count(Budget.id)).where(Budget.user_id == demo_user.id, Budget.period == current_period)
        )
        assert current_count == len(DEMO_BUDGETS)
        stale_count = await session.scalar(
            select(func.count(Budget.id)).where(Budget.user_id == demo_user.id, Budget.period == stale_period)
        )
        assert stale_count == len(DEMO_BUDGETS)  # untouched, not deleted

    # Calling again for the same (already-current) period must not create duplicates.
    async with session_factory() as session:
        second = await seed_demo_data(session)
    assert second["budgets"] == 0


@pytest.mark.asyncio
async def test_demo_user_transactions_are_topped_up_for_a_new_month(session_factory):
    """Transactions used to be seeded once, ever — so a demo user seeded in an earlier
    calendar month stayed frozen there forever, even on repeat calls, while budgets kept
    getting a fresh (empty) row every month (see the budgets test above). Re-seeding must
    top up the current month's transactions without touching or duplicating older ones."""
    async with session_factory() as session:
        await seed_demo_data(session)

    stale_date = date(2000, 1, 15)
    async with session_factory() as session:
        demo_user = await session.scalar(select(User).where(User.email == DEMO_USER_EMAIL))
        rows = (await session.scalars(select(Transaction).where(Transaction.user_id == demo_user.id))).all()
        for row in rows:
            row.tx_date = stale_date
        await session.commit()

    async with session_factory() as session:
        result = await seed_demo_data(session)
    assert result["transactions"] == 10  # current-month transactions topped up

    async with session_factory() as session:
        demo_user = await session.scalar(select(User).where(User.email == DEMO_USER_EMAIL))
        month_start = date.today().replace(day=1)
        # Fixture dates span up to 7 days back, so not all 10 new rows necessarily land
        # in the current month — the real signal is that the freeze on today's month is
        # broken, and none of the stale rows were touched.
        current_count = await session.scalar(
            select(func.count(Transaction.id)).where(Transaction.user_id == demo_user.id, Transaction.tx_date >= month_start)
        )
        assert current_count >= 1
        total_count = await session.scalar(select(func.count(Transaction.id)).where(Transaction.user_id == demo_user.id))
        assert total_count == 20  # 10 original (now stale-dated) + 10 freshly topped up
        stale_count = await session.scalar(
            select(func.count(Transaction.id)).where(Transaction.user_id == demo_user.id, Transaction.tx_date == stale_date)
        )
        assert stale_count == 10  # old month's rows untouched, not deleted

    # Calling again for the same (already-current) month must not create duplicates.
    async with session_factory() as session:
        second = await seed_demo_data(session)
    assert second["transactions"] == 0


@pytest.mark.asyncio
async def test_mock_user_transactions_are_topped_up_for_a_new_month(session_factory):
    async with session_factory() as session:
        await seed_demo_data(session)

    stale_date = date(2000, 1, 15)
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == MOCK_USERS[0]["email"]))
        rows = (await session.scalars(select(Transaction).where(Transaction.user_id == user.id))).all()
        for row in rows:
            row.tx_date = stale_date
        await session.commit()

    async with session_factory() as session:
        result = await seed_demo_data(session)
    assert result["mock_transactions"] == MOCK_TX_PER_MONTH  # one month topped up, per mock user

    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == MOCK_USERS[0]["email"]))
        month_start = date.today().replace(day=1)
        current_count = await session.scalar(
            select(func.count(Transaction.id)).where(Transaction.user_id == user.id, Transaction.tx_date >= month_start)
        )
        assert current_count == MOCK_TX_PER_MONTH
        stale_count = await session.scalar(
            select(func.count(Transaction.id)).where(Transaction.user_id == user.id, Transaction.tx_date == stale_date)
        )
        assert stale_count == MOCK_MONTHS * MOCK_TX_PER_MONTH  # older months untouched, not deleted


@pytest.mark.asyncio
async def test_demo_data_status_flags_stale_when_current_month_missing(session_factory):
    async with session_factory() as session:
        await seed_demo_data(session)

    async with session_factory() as session:
        status = await demo_data_status(session)
    assert status["stale"] is False

    async with session_factory() as session:
        demo_user = await session.scalar(select(User).where(User.email == DEMO_USER_EMAIL))
        rows = (await session.scalars(select(Transaction).where(Transaction.user_id == demo_user.id))).all()
        for row in rows:
            row.tx_date = date(2000, 1, 15)
        await session.commit()

    async with session_factory() as session:
        status = await demo_data_status(session)
    assert status["stale"] is True
