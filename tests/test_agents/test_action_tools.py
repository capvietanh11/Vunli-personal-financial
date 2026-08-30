import json
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy import select

from src.agents.tools.action_tools import build_action_tools
from src.db.models import (
    ApprovalStatus,
    AuditLog,
    Budget,
    Category,
    Goal,
    OverallBudget,
    Role,
    Transaction,
    TxType,
    User,
)
from src.services.categorization import CategorySuggestion
from tests.conftest import make_test_session_factory


async def _no_suggestion(description, tx_type, categories, **kwargs):
    return CategorySuggestion(None, 0.0, None)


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
    # Default to "no AI suggestion available" so existing tests stay deterministic and
    # never hit the real LLM — tests that specifically exercise the AI fallback override
    # this again with their own stub.
    monkeypatch.setattr("src.agents.tools.action_tools.suggest_category_for_transaction", _no_suggestion)
    yield test_session_local
    await engine.dispose()


def _tool(tools, name):
    return next(t for t in tools if t.name == name)


@pytest.mark.asyncio
async def test_create_or_update_budget_applies_immediately(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    content, artifact = await _tool(tools, "create_or_update_budget").coroutine(
        category_name="Ăn uống", period="2025-08", new_limit_amount=300000, reason="test reason"
    )
    assert "Không giới hạn" in content
    assert "300,000đ" in content
    assert artifact == {
        "category": "Ăn uống", "icon": "🍜", "color": "#f59e0b", "period": "2025-08",
        "spent": 0, "limit": 300000, "remaining": 300000, "days_left": artifact["days_left"],
    }

    async with seeded_session_factory() as session:
        # Applied immediately — no HITL wait, unlike propose_create_transaction/propose_create_goal.
        budget = (await session.execute(select(Budget))).scalar_one()
        assert budget.limit_amount == 300000
        assert budget.category_id == 1

        log = (await session.execute(select(AuditLog))).scalar_one()
        assert log.approval == ApprovalStatus.approved
        assert log.result == "success"
        payload = json.loads(log.action_payload)
        assert payload == {
            "type": "update_budget", "category_id": 1, "period": "2025-08",
            "new_limit_amount": 300000, "reason": "test reason",
        }


@pytest.mark.asyncio
async def test_create_or_update_budget_updates_existing(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    create = _tool(tools, "create_or_update_budget")
    await create.coroutine(category_name="Ăn uống", period="2025-08", new_limit_amount=300000, reason="a")
    content, _ = await create.coroutine(category_name="Ăn uống", period="2025-08", new_limit_amount=500000, reason="b")
    assert "300,000đ" in content  # old value shown
    assert "500,000đ" in content  # new value shown

    async with seeded_session_factory() as session:
        # Same row updated in place, not a second one.
        budgets = (await session.execute(select(Budget))).scalars().all()
        assert len(budgets) == 1
        assert budgets[0].limit_amount == 500000


@pytest.mark.asyncio
async def test_create_or_update_budget_unknown_category(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    content, artifact = await _tool(tools, "create_or_update_budget").coroutine(
        category_name="Không tồn tại", period="2025-08", new_limit_amount=100000, reason="x"
    )
    assert "Không tìm thấy danh mục" in content
    assert artifact == {}

    async with seeded_session_factory() as session:
        assert (await session.execute(select(AuditLog))).scalars().first() is None


@pytest.mark.asyncio
async def test_create_or_update_overall_budget_applies_immediately(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    content, artifact = await _tool(tools, "create_or_update_budget").coroutine(
        period="2025-08", new_limit_amount=10_000_000, reason="muốn tiết kiệm hơn"
    )
    assert "Không giới hạn" in content
    assert "10,000,000đ" in content
    assert artifact["category"] == "Ngân sách tổng"
    assert artifact["limit"] == 10_000_000

    async with seeded_session_factory() as session:
        overall = (await session.execute(select(OverallBudget))).scalar_one()
        assert overall.limit_amount == 10_000_000

        log = (await session.execute(select(AuditLog))).scalar_one()
        assert log.action == "Cập nhật ngân sách tổng"
        assert log.approval == ApprovalStatus.approved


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


@pytest.mark.asyncio
async def test_propose_create_goal_warns_when_infeasible_by_balance(seeded_session_factory):
    # Fixture seeds no transactions at all — wallet balance is 0đ, so any positive
    # target immediately exceeds it. Deadline far in the future keeps the pace signal
    # out of it (no income/expense history at all -> "can't assess", not "fails").
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_goal")

    result = await propose.ainvoke({"name": "Mua nhà", "target_amount": 5_000_000, "deadline": "2030-01-01"})
    assert "đề xuất #" in result  # still proposes — warning never blocks
    assert "⚠️ CẢNH BÁO CHƯA CHẮC KHẢ THI" in result
    assert "vượt quá số dư ví" in result

    async with seeded_session_factory() as session:
        # The proposal itself is still created despite the warning.
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        assert proposal.approval == ApprovalStatus.pending


@pytest.mark.asyncio
async def test_propose_create_goal_no_warning_when_feasible(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(Transaction(user_id=1, tx_date=date(2026, 1, 1), description="Lương", type=TxType.thu, amount=100_000_000))
        await session.commit()

    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_goal")

    result = await propose.ainvoke({"name": "Quỹ khẩn cấp", "target_amount": 5_000_000, "deadline": "2030-01-01"})
    assert "⚠️" not in result


@pytest.mark.asyncio
async def test_contribute_to_goal_applies_immediately_and_updates_saved_amount(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(Goal(id=1, user_id=1, name="Mua xe máy", target_amount=10_000_000, saved_amount=2_000_000, deadline=date(2030, 1, 1)))
        await session.commit()

    tools = build_action_tools(user_id=1)
    content, artifact = await _tool(tools, "contribute_to_goal").coroutine(goal_name="mua xe máy", amount=1_000_000)  # case-insensitive lookup

    assert "2,000,000đ" in content
    assert "3,000,000đ" in content
    assert "30%" in content  # 3,000,000 / 10,000,000
    assert "Số dư khả dụng" in content  # goal has a deadline -> remaining note included
    assert artifact["chart_type"] == "bar"
    assert {"label": "Mua xe máy", "value": 3_000_000, "target": 10_000_000} in artifact["data"]

    async with seeded_session_factory() as session:
        goal = (await session.execute(select(Goal))).scalar_one()
        assert goal.saved_amount == 3_000_000

        # No real money moved — contribute_to_goal must never create a Transaction.
        assert (await session.execute(select(Transaction))).scalars().first() is None


@pytest.mark.asyncio
async def test_contribute_to_goal_without_deadline_omits_available_balance_note(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(Goal(id=1, user_id=1, name="Quỹ khẩn cấp", target_amount=10_000_000, saved_amount=0, deadline=None))
        await session.commit()

    tools = build_action_tools(user_id=1)
    content, _ = await _tool(tools, "contribute_to_goal").coroutine(goal_name="Quỹ khẩn cấp", amount=500_000)
    assert "Số dư khả dụng" not in content


@pytest.mark.asyncio
async def test_contribute_to_goal_unknown_goal(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    content, artifact = await _tool(tools, "contribute_to_goal").coroutine(goal_name="Không tồn tại", amount=500_000)
    assert "Không tìm thấy mục tiêu" in content
    assert artifact == {}


@pytest.mark.asyncio
async def test_contribute_to_goal_rejects_non_positive_amount(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    content, artifact = await _tool(tools, "contribute_to_goal").coroutine(goal_name="Bất kỳ", amount=0)
    assert "phải lớn hơn 0" in content
    assert artifact == {}


@pytest.mark.asyncio
async def test_propose_create_transaction_creates_pending_proposal(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")

    result = await propose.ainvoke(
        {
            "tx_date": "2025-08-05",
            "description": "Ăn trưa",
            "tx_type": "chi",
            "amount": 50000,
            "category_name": "Ăn uống",
            "note": "quán gần công ty",
        }
    )
    assert "đề xuất #" in result
    assert "50,000đ" in result

    async with seeded_session_factory() as session:
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        assert proposal.approval == ApprovalStatus.pending
        assert proposal.result == "pending"
        payload = json.loads(proposal.action_payload)
        assert payload == {
            "type": "create_transaction",
            "tx_date": "2025-08-05",
            "description": "Ăn trưa",
            "tx_type": "chi",
            "amount": -50000,  # sign applied server-side, never trusted from the model
            "category_id": 1,
            "note": "quán gần công ty",
            "classification_confidence": None,
            "classification_status": None,
            "merchant": None,  # category_name matched directly — the AI fallback classifier never ran
            "is_cash": False,  # not mentioned by the user — never guessed, see the tool's docstring
        }

        # Nothing actually written yet — no Transaction row should exist.
        assert (await session.execute(select(Transaction))).scalars().first() is None


@pytest.mark.asyncio
async def test_propose_create_transaction_carries_is_cash_flag(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")

    await propose.ainvoke(
        {
            "tx_date": "2025-08-05",
            "description": "Cà phê",
            "tx_type": "chi",
            "amount": 30000,
            "category_name": "Ăn uống",
            "is_cash": True,
        }
    )

    async with seeded_session_factory() as session:
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        payload = json.loads(proposal.action_payload)
        assert payload["is_cash"] is True


@pytest.mark.asyncio
async def test_propose_create_transaction_income_is_positive(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")

    await propose.ainvoke(
        {"tx_date": "2025-08-01", "description": "Lương tháng 8", "tx_type": "thu", "amount": 15_000_000}
    )

    async with seeded_session_factory() as session:
        payload = json.loads((await session.execute(select(AuditLog))).scalar_one().action_payload)
        assert payload["amount"] == 15_000_000
        assert payload["category_id"] is None


@pytest.mark.asyncio
async def test_propose_create_transaction_unknown_category_still_proposes(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")

    result = await propose.ainvoke(
        {
            "tx_date": "2025-08-05",
            "description": "Grab về nhà",
            "tx_type": "chi",
            "amount": 40000,
            "category_name": "Không tồn tại",
        }
    )
    assert "đề xuất #" in result
    assert "không tìm thấy danh mục" in result.lower()

    async with seeded_session_factory() as session:
        payload = json.loads((await session.execute(select(AuditLog))).scalar_one().action_payload)
        assert payload["category_id"] is None


@pytest.mark.asyncio
async def test_propose_create_transaction_auto_classifies_when_no_category_name(monkeypatch, seeded_session_factory):
    async def confident_suggestion(description, tx_type, categories, **kwargs):
        return CategorySuggestion(1, 0.85, "Bún chả 24")  # id=1 "Ăn uống", seeded by the fixture

    monkeypatch.setattr("src.agents.tools.action_tools.suggest_category_for_transaction", confident_suggestion)

    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")
    result = await propose.ainvoke(
        {"tx_date": "2025-08-05", "description": "Bún chả", "tx_type": "chi", "amount": 45000}
    )
    assert "AI gợi ý" in result

    async with seeded_session_factory() as session:
        payload = json.loads((await session.execute(select(AuditLog))).scalar_one().action_payload)
        assert payload["category_id"] == 1
        assert payload["classification_confidence"] == 0.85
        assert payload["classification_status"] == "classified"
        assert payload["merchant"] == "Bún chả 24"


@pytest.mark.asyncio
async def test_propose_create_transaction_low_confidence_stays_unclassified(monkeypatch, seeded_session_factory):
    async def unsure_suggestion(description, tx_type, categories, **kwargs):
        return CategorySuggestion(1, 0.2, None)  # below the default 0.6 threshold

    monkeypatch.setattr("src.agents.tools.action_tools.suggest_category_for_transaction", unsure_suggestion)

    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")
    await propose.ainvoke({"tx_date": "2025-08-05", "description": "abc", "tx_type": "chi", "amount": 45000})

    async with seeded_session_factory() as session:
        payload = json.loads((await session.execute(select(AuditLog))).scalar_one().action_payload)
        assert payload["category_id"] is None
        assert payload["classification_confidence"] == 0.2
        assert payload["classification_status"] == "needs_review"


@pytest.mark.asyncio
async def test_propose_create_transaction_rejects_non_positive_amount(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")

    result = await propose.ainvoke(
        {"tx_date": "2025-08-05", "description": "x", "tx_type": "chi", "amount": 0}
    )
    assert "phải lớn hơn 0" in result

    async with seeded_session_factory() as session:
        assert (await session.execute(select(AuditLog))).scalars().first() is None


@pytest.mark.asyncio
async def test_propose_create_transaction_rejects_invalid_tx_type(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")

    result = await propose.ainvoke(
        {"tx_date": "2025-08-05", "description": "x", "tx_type": "invalid", "amount": 1000}
    )
    assert "không hợp lệ" in result

    async with seeded_session_factory() as session:
        assert (await session.execute(select(AuditLog))).scalars().first() is None


@pytest.mark.asyncio
async def test_propose_create_transaction_rejects_invalid_date(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")

    result = await propose.ainvoke(
        {"tx_date": "not-a-date", "description": "x", "tx_type": "chi", "amount": 1000}
    )
    assert "không hợp lệ" in result

    async with seeded_session_factory() as session:
        assert (await session.execute(select(AuditLog))).scalars().first() is None


@pytest.mark.asyncio
async def test_propose_create_transaction_resolves_own_personal_category(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(Category(id=2, user_id=1, name="Trả nợ/mượn bạn bè", icon="🤝", color="#000", type=TxType.chi, is_default=False))
        await session.commit()

    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")
    await propose.ainvoke(
        {"tx_date": "2025-08-05", "description": "Trả Hùng", "tx_type": "chi", "amount": 3_000_000, "category_name": "Trả nợ/mượn bạn bè"}
    )

    async with seeded_session_factory() as session:
        payload = json.loads((await session.execute(select(AuditLog))).scalar_one().action_payload)
        assert payload["category_id"] == 2


@pytest.mark.asyncio
async def test_propose_create_transaction_does_not_resolve_another_users_personal_category(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(User(id=2, full_name="Other", email="other@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=2, user_id=2, name="Danh mục riêng của người khác", icon="🔒", color="#000", type=TxType.chi, is_default=False))
        await session.commit()

    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_transaction")
    result = await propose.ainvoke(
        {"tx_date": "2025-08-05", "description": "x", "tx_type": "chi", "amount": 10000, "category_name": "Danh mục riêng của người khác"}
    )
    assert "không tìm thấy danh mục" in result.lower()


@pytest.mark.asyncio
async def test_propose_create_category_creates_pending_proposal(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_category")

    result = await propose.ainvoke({"name": "Trả nợ/mượn bạn bè", "tx_type": "chi", "icon": "🤝"})
    assert "đề xuất #" in result
    assert "Trả nợ/mượn bạn bè" in result

    async with seeded_session_factory() as session:
        proposal = (await session.execute(select(AuditLog))).scalar_one()
        assert proposal.action == "Tạo danh mục mới"
        assert proposal.approval == ApprovalStatus.pending
        payload = json.loads(proposal.action_payload)
        assert payload == {"type": "create_category", "name": "Trả nợ/mượn bạn bè", "tx_type": "chi", "icon": "🤝"}

        # Nothing actually created yet.
        assert (await session.execute(select(Category).where(Category.name == "Trả nợ/mượn bạn bè"))).scalars().first() is None


@pytest.mark.asyncio
async def test_propose_create_category_rejects_duplicate_of_existing(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_category")

    result = await propose.ainvoke({"name": "ăn uống", "tx_type": "chi"})  # matches seeded "Ăn uống", case-insensitive
    assert "đã tồn tại" in result

    async with seeded_session_factory() as session:
        assert (await session.execute(select(AuditLog))).scalars().first() is None


@pytest.mark.asyncio
async def test_propose_create_category_rejects_invalid_tx_type(seeded_session_factory):
    tools = build_action_tools(user_id=1)
    propose = next(t for t in tools if t.name == "propose_create_category")

    result = await propose.ainvoke({"name": "Học phí", "tx_type": "invalid"})
    assert "không hợp lệ" in result
