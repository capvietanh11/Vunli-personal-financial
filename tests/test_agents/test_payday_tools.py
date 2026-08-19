import pytest
import pytest_asyncio

from src.agents.tools.payday_tools import build_payday_tools
from src.db.models import Role, User
from tests.conftest import make_test_session_factory


@pytest_asyncio.fixture
async def seeded_session_factory(monkeypatch):
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        await session.commit()

    monkeypatch.setattr("src.agents.tools.payday_tools.AsyncSessionLocal", test_session_local)
    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_set_payday_and_salary(seeded_session_factory):
    tools = build_payday_tools(user_id=1)
    set_payday = next(t for t in tools if t.name == "set_payday_and_salary")

    result = await set_payday.ainvoke({"payday_day_of_month": 25, "salary_amount": 15_000_000})
    assert "ngày 25" in result
    assert "15,000,000" in result or "15.000.000" in result

    async with seeded_session_factory() as session:
        user = await session.get(User, 1)
        assert user.payday_day_of_month == 25
        assert user.expected_salary_amount == 15_000_000


@pytest.mark.asyncio
async def test_set_payday_without_salary_leaves_salary_untouched(seeded_session_factory):
    tools = build_payday_tools(user_id=1)
    set_payday = next(t for t in tools if t.name == "set_payday_and_salary")

    await set_payday.ainvoke({"payday_day_of_month": 5, "salary_amount": 15_000_000})
    await set_payday.ainvoke({"payday_day_of_month": 10})  # salary_amount defaults to 0 -> not overwritten

    async with seeded_session_factory() as session:
        user = await session.get(User, 1)
        assert user.payday_day_of_month == 10
        assert user.expected_salary_amount == 15_000_000


@pytest.mark.asyncio
async def test_set_payday_rejects_out_of_range_day(seeded_session_factory):
    tools = build_payday_tools(user_id=1)
    set_payday = next(t for t in tools if t.name == "set_payday_and_salary")

    result = await set_payday.ainvoke({"payday_day_of_month": 32})
    assert "1 đến 31" in result

    async with seeded_session_factory() as session:
        user = await session.get(User, 1)
        assert user.payday_day_of_month is None
