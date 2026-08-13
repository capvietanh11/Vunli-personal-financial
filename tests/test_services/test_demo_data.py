import pytest
import pytest_asyncio
from sqlalchemy import func, select

from src.db.models import Transaction, TxType, User
from src.services.demo_data import MOCK_MONTHS, MOCK_TX_PER_MONTH, MOCK_USERS, reset_demo_data, seed_demo_data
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
