from datetime import date

import pytest
import pytest_asyncio

from src.agents.tools.db_tools import build_finance_db_tools
from src.db.models import Budget, Category, Goal, Role, Transaction, TxType, User
from tests.conftest import make_test_session_factory


@pytest_asyncio.fixture
async def seeded_session_factory(monkeypatch):
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 8, 1), description="Bún bò Huế",
                type=TxType.chi, amount=-65000,
            )
        )
        session.add(Budget(user_id=1, category_id=1, period="2025-08", limit_amount=1_000_000))
        session.add(Goal(user_id=1, name="Mua laptop", target_amount=20_000_000, saved_amount=12_000_000))
        await session.commit()

    monkeypatch.setattr("src.agents.tools.db_tools.AsyncSessionLocal", test_session_local)
    yield test_session_local
    await engine.dispose()


def _tool(tools, name):
    return next(t for t in tools if t.name == name)


@pytest.mark.asyncio
async def test_get_transactions_returns_real_row(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_transactions").ainvoke({})
    assert "Bún bò Huế" in result
    assert "-65,000" in result or "-65000" in result


@pytest.mark.asyncio
async def test_get_budget_status_computes_spent(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_budget_status").ainvoke({})
    assert "Ăn uống" in result
    assert "65,000" in result
    assert "1,000,000" in result


@pytest.mark.asyncio
async def test_get_goals_computes_progress(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_goals").ainvoke({})
    assert "Mua laptop" in result
    assert "60%" in result
