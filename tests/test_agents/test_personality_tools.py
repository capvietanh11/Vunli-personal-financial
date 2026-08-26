from datetime import date, time

import pytest
import pytest_asyncio

from src.agents.tools.personality_tools import build_personality_tools
from src.db.models import Category, Role, Transaction, TxType, User
from tests.conftest import make_test_session_factory


def _tool(tools, name):
    return next(t for t in tools if t.name == name)


@pytest_asyncio.fixture
async def seeded_session_factory(monkeypatch):
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍔", color="#f59e0b", type=TxType.chi, is_default=True))
        session.add(Category(id=2, name="Mua sắm", icon="🛍️", color="#6366f1", type=TxType.chi, is_default=True))
        session.add(Category(id=3, name="Lương", icon="💰", color="#10b981", type=TxType.thu, is_default=True))
        session.add_all([
            Transaction(user_id=1, category_id=3, tx_date=date(2025, 8, 1), description="Lương", type=TxType.thu, amount=1_000_000),
            Transaction(user_id=1, category_id=1, tx_date=date(2025, 7, 1), description="Ăn trưa", type=TxType.chi, amount=-100_000),
            Transaction(user_id=1, category_id=1, tx_date=date(2025, 8, 1), description="Ăn trưa", type=TxType.chi, amount=-100_000),  # Fri
            Transaction(user_id=1, category_id=1, tx_date=date(2025, 8, 2), description="Ăn sáng", type=TxType.chi, amount=-50_000),  # Sat
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 8, 15), tx_time=time(23, 30), description="Trà sữa khuya",
                type=TxType.chi, amount=-30_000,
            ),  # Fri, late night, has time
            Transaction(
                user_id=1, category_id=2, tx_date=date(2025, 8, 16), tx_time=time(10, 0), description="Shopee",
                type=TxType.chi, amount=-20_000,
            ),  # Sat, has time, not late night
        ])
        await session.commit()

    monkeypatch.setattr("src.agents.tools.personality_tools.AsyncSessionLocal", test_session_local)
    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_analyze_spending_personality_computes_real_numbers(seeded_session_factory):
    tools = build_personality_tools(user_id=1)
    content, artifact = await _tool(tools, "analyze_spending_personality").coroutine(months=2)

    # total chi = 100k(Jul) + 100k+50k+30k+20k(Aug) = 300k; Ăn uống = 100k+100k+50k+30k = 280k
    assert artifact["top_category_name"] == "Ăn uống"
    assert artifact["top_category_pct"] == pytest.approx(93.3, abs=0.1)
    # weekend (Sat) amounts: 50k (Aug 2) + 20k (Aug 16) = 70k / 300k
    assert artifact["weekend_pct"] == pytest.approx(23.3, abs=0.1)
    # monthly totals Jul=100k, Aug=200k -> stdev/mean = 50k/150k
    assert artifact["volatility_pct"] == pytest.approx(33.3, abs=0.1)
    # income 1,000,000, expense 300,000
    assert artifact["savings_rate"] == pytest.approx(70.0, abs=0.1)
    # only 2 time-tagged transactions — below the minimum sample, left out entirely
    assert artifact["late_night_pct"] is None
    assert artifact["late_night_sample_size"] == 2
    assert "Ăn uống" in content


@pytest.mark.asyncio
async def test_analyze_spending_personality_insufficient_data(seeded_session_factory):
    tools = build_personality_tools(user_id=1)
    # months=1 -> only August's 4 chi transactions, below the 5-transaction minimum
    content, artifact = await _tool(tools, "analyze_spending_personality").coroutine(months=1)

    assert artifact == {}
    assert "Chưa đủ giao dịch" in content


@pytest.mark.asyncio
async def test_analyze_spending_personality_no_transactions_at_all(monkeypatch):
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        await session.commit()
    monkeypatch.setattr("src.agents.tools.personality_tools.AsyncSessionLocal", test_session_local)

    tools = build_personality_tools(user_id=1)
    content, artifact = await _tool(tools, "analyze_spending_personality").coroutine(months=3)

    assert artifact == {}
    assert "chưa có giao dịch" in content.lower()
    await engine.dispose()


@pytest.mark.asyncio
async def test_analyze_spending_personality_reports_late_night_when_enough_timed_data(monkeypatch):
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍔", color="#f59e0b", type=TxType.chi, is_default=True))
        # 5 time-tagged transactions, 2 of them late-night (23:00 and 02:00) = 20k+20k=40k of 100k total
        session.add_all([
            Transaction(user_id=1, category_id=1, tx_date=date(2025, 8, d), tx_time=time(h, 0), description="x", type=TxType.chi, amount=-20_000)
            for d, h in [(1, 23), (2, 2), (3, 13), (4, 14), (5, 15)]
        ])
        await session.commit()
    monkeypatch.setattr("src.agents.tools.personality_tools.AsyncSessionLocal", test_session_local)

    tools = build_personality_tools(user_id=1)
    _, artifact = await _tool(tools, "analyze_spending_personality").coroutine(months=1)

    assert artifact["late_night_sample_size"] == 5
    assert artifact["late_night_pct"] == pytest.approx(40.0, abs=0.1)
    await engine.dispose()
