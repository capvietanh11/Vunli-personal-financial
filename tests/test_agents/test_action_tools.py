import json

import pytest
import pytest_asyncio
from sqlalchemy import select

from src.agents.tools.action_tools import build_action_tools
from src.db.models import ApprovalStatus, AuditLog, Budget, Category, Goal, Role, TxType, User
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
        await session.commit()

    monkeypatch.setattr("src.agents.tools.action_tools.AsyncSessionLocal", test_session_local)
    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_propose_budget_update_creates_pending_proposal(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_budget_update")

    result = await propose.ainvoke(
        {"category_name": "Ăn uống", "period": "2025-08", "new_limit_amount": 300000, "reason": "test reason"}
    )
    assert "đề xuất #" in result
    assert "Không giới hạn" in result
    assert "300,000đ" in result

    async with seeded_session_factory() as session:
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        assert proposal.approval == ApprovalStatus.pending
        assert proposal.result == "pending"
        payload = json.loads(proposal.action_payload)
        assert payload == {
            "type": "update_budget",
            "category_id": 1,
            "period": "2025-08",
            "new_limit_amount": 300000,
            "reason": "test reason",
        }

        # Nothing actually applied yet — no Budget row should exist.
        budget = (await session.execute(select(Budget))).scalars().first()
        assert budget is None


@pytest.mark.asyncio
async def test_propose_budget_update_unknown_category(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_budget_update")

    result = await propose.ainvoke(
        {"category_name": "Không tồn tại", "period": "2025-08", "new_limit_amount": 100000, "reason": "x"}
    )
    assert "Không tìm thấy danh mục" in result

    async with seeded_session_factory() as session:
        assert (await session.execute(select(AuditLog))).scalars().first() is None


@pytest.mark.asyncio
async def test_propose_create_goal_creates_pending_proposal(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_goal")

    result = await propose.ainvoke({"name": "Mua xe máy", "target_amount": 30_000_000, "deadline": "2025-12-31"})
    assert "đề xuất #" in result
    assert "Mua xe máy" in result
    assert "30,000,000đ" in result

    async with seeded_session_factory() as session:
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        assert proposal.action == "Tạo mục tiêu tiết kiệm"
        assert proposal.approval == ApprovalStatus.pending
        payload = json.loads(proposal.action_payload)
        assert payload == {
            "type": "create_goal",
            "name": "Mua xe máy",
            "target_amount": 30_000_000,
            "deadline": "2025-12-31",
            "icon": "🎯",
        }

        # Nothing actually created yet — no Goal row should exist.
        assert (await session.execute(select(Goal))).scalars().first() is None


@pytest.mark.asyncio
async def test_propose_create_goal_without_deadline(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_goal")

    await propose.ainvoke({"name": "Quỹ khẩn cấp", "target_amount": 10_000_000})

    async with seeded_session_factory() as session:
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        payload = json.loads(proposal.action_payload)
        assert payload["deadline"] is None


@pytest.mark.asyncio
async def test_propose_create_goal_rejects_non_positive_amount(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_goal")

    result = await propose.ainvoke({"name": "Mua xe máy", "target_amount": 0})
    assert "phải lớn hơn 0" in result

    async with seeded_session_factory() as session:
        assert (await session.execute(select(AuditLog))).scalars().first() is None


@pytest.mark.asyncio
async def test_propose_create_goal_rejects_invalid_date(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_goal")

    result = await propose.ainvoke({"name": "Mua xe máy", "target_amount": 1000, "deadline": "not-a-date"})
    assert "không hợp lệ" in result

    async with seeded_session_factory() as session:
        assert (await session.execute(select(AuditLog))).scalars().first() is None
