from datetime import date

import pytest
import pytest_asyncio

from src.agents.tools import ui_tools
from src.agents.tools.ui_tools import build_budget_card_tools, request_user_input, suggest_replies
from src.db.models import Budget, Category, Role, Transaction, TxType, User
from tests.conftest import make_test_session_factory


def test_request_user_input_accepts_known_types():
    for input_type in ("date", "choice", "amount", "confirm"):
        result = request_user_input.invoke({"input_type": input_type, "prompt": "x"})
        assert "Đã hiển thị" in result


def test_request_user_input_rejects_unknown_type():
    result = request_user_input.invoke({"input_type": "bogus", "prompt": "x"})
    assert "không hợp lệ" in result


def test_suggest_replies_returns_confirmation():
    result = suggest_replies.invoke({"suggestions": ["Nhắc khi gần hết ngân sách", "Thêm ngân sách mục khác"]})
    assert "Đã hiển thị" in result


FROZEN_TODAY = date(2025, 8, 15)


class _FrozenDate(date):
    @classmethod
    def today(cls):
        return FROZEN_TODAY


@pytest_asyncio.fixture
async def seeded_session_factory(monkeypatch):
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍔", color="#f59e0b", type=TxType.chi, is_default=True))
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 8, 1), description="Bún bò Huế",
                type=TxType.chi, amount=-65000,
            )
        )
        session.add(Budget(user_id=1, category_id=1, period="2025-08", limit_amount=1_000_000))
        await session.commit()

    monkeypatch.setattr("src.agents.tools.ui_tools.AsyncSessionLocal", test_session_local)
    monkeypatch.setattr(ui_tools, "date", _FrozenDate)
    yield test_session_local
    await engine.dispose()


def _tool(tools, name):
    return next(t for t in tools if t.name == name)


@pytest.mark.asyncio
async def test_request_budget_card_computes_real_numbers(seeded_session_factory):
    tools = build_budget_card_tools(user_id=1)
    content, artifact = await _tool(tools, "request_budget_card").coroutine(category="Ăn uống")

    assert artifact["category"] == "Ăn uống"
    assert artifact["icon"] == "🍔"
    assert artifact["spent"] == 65000
    assert artifact["limit"] == 1_000_000
    assert artifact["remaining"] == 935_000
    assert artifact["days_left"] == 16  # 2025-08-31 minus frozen "today" 2025-08-15
    assert "65,000" in content or "65000" in content


@pytest.mark.asyncio
async def test_request_budget_card_unknown_category(seeded_session_factory):
    tools = build_budget_card_tools(user_id=1)
    content, artifact = await _tool(tools, "request_budget_card").coroutine(category="Không tồn tại")

    assert artifact == {}
    assert "Không tìm thấy danh mục" in content


@pytest.mark.asyncio
async def test_request_budget_card_no_budget_set(seeded_session_factory):
    tools = build_budget_card_tools(user_id=1)
    content, artifact = await _tool(tools, "request_budget_card").coroutine(category="Ăn uống", period="2025-09")

    assert artifact == {}
    assert "Chưa có ngân sách" in content
