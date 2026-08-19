import pytest
import pytest_asyncio
from sqlalchemy import select

from src.agents.tools.memory_tools import MAX_MEMORIES_PER_USER, build_memory_tools
from src.db.models import Role, User, UserMemory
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

    monkeypatch.setattr("src.agents.tools.memory_tools.AsyncSessionLocal", test_session_local)
    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_remember_preference_creates_row(seeded_session_factory):
    tools = build_memory_tools(user_id=1)
    remember = next(t for t in tools if t.name == "remember_preference")

    result = await remember.ainvoke({"fact": "Ăn chay"})
    assert "Đã ghi nhớ" in result
    assert "Ăn chay" in result

    async with seeded_session_factory() as session:
        row = (await session.execute(select(UserMemory))).scalar_one()
        assert row.user_id == 1
        assert row.content == "Ăn chay"


@pytest.mark.asyncio
async def test_remember_preference_rejects_empty_fact(seeded_session_factory):
    tools = build_memory_tools(user_id=1)
    remember = next(t for t in tools if t.name == "remember_preference")

    result = await remember.ainvoke({"fact": "   "})
    assert "Không có nội dung" in result

    async with seeded_session_factory() as session:
        assert (await session.execute(select(UserMemory))).scalars().first() is None


@pytest.mark.asyncio
async def test_remember_preference_deduplicates_exact_match(seeded_session_factory):
    tools = build_memory_tools(user_id=1)
    remember = next(t for t in tools if t.name == "remember_preference")

    await remember.ainvoke({"fact": "Ăn chay"})
    result = await remember.ainvoke({"fact": "Ăn chay"})
    assert "từ trước rồi" in result

    async with seeded_session_factory() as session:
        rows = (await session.execute(select(UserMemory))).scalars().all()
        assert len(rows) == 1


@pytest.mark.asyncio
async def test_remember_preference_truncates_long_fact(seeded_session_factory):
    tools = build_memory_tools(user_id=1)
    remember = next(t for t in tools if t.name == "remember_preference")

    long_fact = "x" * 500
    await remember.ainvoke({"fact": long_fact})

    async with seeded_session_factory() as session:
        row = (await session.execute(select(UserMemory))).scalar_one()
        assert len(row.content) == 300


@pytest.mark.asyncio
async def test_remember_preference_evicts_oldest_when_over_cap(seeded_session_factory):
    tools = build_memory_tools(user_id=1)
    remember = next(t for t in tools if t.name == "remember_preference")

    for i in range(MAX_MEMORIES_PER_USER):
        await remember.ainvoke({"fact": f"fact {i}"})

    async with seeded_session_factory() as session:
        rows = (await session.execute(select(UserMemory))).scalars().all()
        assert len(rows) == MAX_MEMORIES_PER_USER
        assert any(r.content == "fact 0" for r in rows)  # cap not yet exceeded

    # One more push exceeds the cap — evicts the oldest ("fact 0") to make room.
    await remember.ainvoke({"fact": "fact overflow"})
    async with seeded_session_factory() as session:
        rows = (await session.execute(select(UserMemory))).scalars().all()
        assert len(rows) == MAX_MEMORIES_PER_USER
        assert any(r.content == "fact overflow" for r in rows)
        assert not any(r.content == "fact 0" for r in rows)


@pytest.mark.asyncio
async def test_remember_preference_scoped_to_user(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(User(id=2, full_name="Other", email="other@finmate.vn", password_hash="x", role=Role.user))
        await session.commit()

    tools_user1 = build_memory_tools(user_id=1)
    tools_user2 = build_memory_tools(user_id=2)
    await next(t for t in tools_user1 if t.name == "remember_preference").ainvoke({"fact": "Ăn chay"})
    await next(t for t in tools_user2 if t.name == "remember_preference").ainvoke({"fact": "Ăn chay"})

    async with seeded_session_factory() as session:
        rows = (await session.execute(select(UserMemory))).scalars().all()
        assert len(rows) == 2  # not deduplicated across users
        assert {r.user_id for r in rows} == {1, 2}
