import json
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy import select

from src.agents.tools.wallet_tools import build_wallet_tools
from src.db.models import ApprovalStatus, AuditLog, Category, Goal, Role, Transaction, TxSource, TxType, User
from src.services.wallet import get_wallet_balance
from tests.conftest import make_test_session_factory


@pytest_asyncio.fixture
async def seeded_session_factory(monkeypatch):
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Goal(id=1, user_id=1, name="Mua laptop", target_amount=20_000_000, saved_amount=0))
        session.add(
            Transaction(
                user_id=1,
                tx_date=date.today(),
                description="Nạp tiền vào ví (mock)",
                type=TxType.thu,
                amount=1_000_000,
                source=TxSource.manual,
            )
        )
        await session.commit()

    monkeypatch.setattr("src.agents.tools.wallet_tools.AsyncSessionLocal", test_session_local)
    yield test_session_local
    await engine.dispose()


def _tool(tools, name):
    return next(t for t in tools if t.name == name)


@pytest.mark.asyncio
async def test_propose_wallet_transfer_to_goal_creates_pending_proposal(seeded_session_factory):
    tools = build_wallet_tools(user_id=1)
    result = await _tool(tools, "propose_wallet_transfer_to_goal").ainvoke(
        {"goal_name": "Mua laptop", "amount": 500000, "reason": "test"}
    )
    assert "đề xuất #" in result
    assert "500,000đ" in result
    assert "1,000,000đ" in result  # current wallet balance surfaced

    async with seeded_session_factory() as session:
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        assert proposal.approval == ApprovalStatus.pending
        payload = json.loads(proposal.action_payload)
        assert payload == {"type": "wallet_transfer_to_goal", "goal_id": 1, "amount": 500000, "reason": "test"}

        # nothing actually moved yet
        goal = await session.get(Goal, 1)
        assert goal.saved_amount == 0
        assert await get_wallet_balance(session, 1) == 1_000_000


@pytest.mark.asyncio
async def test_propose_wallet_transfer_to_goal_unknown_goal(seeded_session_factory):
    tools = build_wallet_tools(user_id=1)
    result = await _tool(tools, "propose_wallet_transfer_to_goal").ainvoke(
        {"goal_name": "Không tồn tại", "amount": 100000}
    )
    assert "Không tìm thấy mục tiêu" in result


@pytest.mark.asyncio
async def test_propose_wallet_transfer_to_goal_rejects_non_positive_amount(seeded_session_factory):
    tools = build_wallet_tools(user_id=1)
    result = await _tool(tools, "propose_wallet_transfer_to_goal").ainvoke({"goal_name": "Mua laptop", "amount": 0})
    assert "lớn hơn 0" in result


@pytest.mark.asyncio
async def test_propose_wallet_transfer_to_goal_warns_when_balance_insufficient(seeded_session_factory):
    tools = build_wallet_tools(user_id=1)
    result = await _tool(tools, "propose_wallet_transfer_to_goal").ainvoke(
        {"goal_name": "Mua laptop", "amount": 5_000_000}  # more than the 1,000,000 balance
    )
    assert "đề xuất #" in result  # still creates the proposal
    assert "CHƯA ĐỦ" in result


@pytest.mark.asyncio
async def test_propose_wallet_transfer_to_person_creates_pending_proposal(seeded_session_factory):
    tools = build_wallet_tools(user_id=1)
    result = await _tool(tools, "propose_wallet_transfer_to_person").ainvoke(
        {"recipient_name": "Nam", "amount": 200000, "reason": "trả tiền ăn trưa"}
    )
    assert "đề xuất #" in result
    assert "Nam" in result

    async with seeded_session_factory() as session:
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        payload = json.loads(proposal.action_payload)
        assert payload == {
            "type": "wallet_transfer_to_person",
            "recipient_name": "Nam",
            "amount": 200000,
            "category_id": None,
            "reason": "trả tiền ăn trưa",
        }


@pytest.mark.asyncio
async def test_propose_wallet_transfer_to_person_resolves_category_name(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(Category(id=1, name="Trả nợ/mượn bạn bè", icon="💸", color="#000", type=TxType.chi, is_default=True))
        await session.commit()

    tools = build_wallet_tools(user_id=1)
    result = await _tool(tools, "propose_wallet_transfer_to_person").ainvoke(
        {"recipient_name": "Hùng", "amount": 3_000_000, "category_name": "trả nợ/mượn bạn bè"}
    )
    assert "đề xuất #" in result
    assert "không tìm thấy danh mục" not in result

    async with seeded_session_factory() as session:
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        payload = json.loads(proposal.action_payload)
        assert payload["category_id"] == 1


@pytest.mark.asyncio
async def test_propose_wallet_transfer_to_person_unknown_category_still_creates_proposal(seeded_session_factory):
    tools = build_wallet_tools(user_id=1)
    result = await _tool(tools, "propose_wallet_transfer_to_person").ainvoke(
        {"recipient_name": "Hùng", "amount": 3_000_000, "category_name": "Không tồn tại"}
    )
    assert "đề xuất #" in result
    assert "không tìm thấy danh mục" in result

    async with seeded_session_factory() as session:
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        payload = json.loads(proposal.action_payload)
        assert payload["category_id"] is None


@pytest.mark.asyncio
async def test_propose_wallet_transfer_to_person_requires_recipient_name(seeded_session_factory):
    tools = build_wallet_tools(user_id=1)
    result = await _tool(tools, "propose_wallet_transfer_to_person").ainvoke({"recipient_name": "  ", "amount": 100000})
    assert "tên người nhận" in result


@pytest.mark.asyncio
async def test_propose_wallet_transfer_to_person_rejects_non_positive_amount(seeded_session_factory):
    tools = build_wallet_tools(user_id=1)
    result = await _tool(tools, "propose_wallet_transfer_to_person").ainvoke({"recipient_name": "Nam", "amount": -1})
    assert "lớn hơn 0" in result
