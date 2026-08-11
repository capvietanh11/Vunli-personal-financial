from datetime import date

import pytest
import pytest_asyncio

from src.agents.tools.scenario_tools import build_scenario_tools
from src.db.models import Budget, Category, Goal, Role, Transaction, TxType, User
from tests.conftest import make_test_session_factory

CURRENT_PERIOD = date.today().strftime("%Y-%m")


@pytest_asyncio.fixture
async def seeded_session_factory(monkeypatch):
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))
        session.add(Category(id=2, name="Giải trí", icon="🎬", color="#8b5cf6", type=TxType.chi, is_default=True))
        # Two months of history so the average isn't a single noisy data point.
        session.add_all(
            [
                Transaction(user_id=1, tx_date=date(2025, 6, 5), description="Lương", type=TxType.thu, amount=10_000_000),
                Transaction(user_id=1, category_id=1, tx_date=date(2025, 6, 10), description="Ăn", type=TxType.chi, amount=-600_000),
                Transaction(user_id=1, category_id=2, tx_date=date(2025, 6, 15), description="Xem phim", type=TxType.chi, amount=-200_000),
                Transaction(user_id=1, tx_date=date(2025, 7, 5), description="Lương", type=TxType.thu, amount=10_000_000),
                Transaction(user_id=1, category_id=1, tx_date=date(2025, 7, 10), description="Ăn", type=TxType.chi, amount=-800_000),
                Transaction(user_id=1, category_id=2, tx_date=date(2025, 7, 15), description="Xem phim", type=TxType.chi, amount=-200_000),
            ]
        )
        session.add(Goal(id=1, user_id=1, name="Mua laptop", target_amount=20_000_000, saved_amount=14_000_000))
        session.add(Budget(user_id=1, category_id=2, period=CURRENT_PERIOD, limit_amount=150_000))
        await session.commit()

    monkeypatch.setattr("src.agents.tools.scenario_tools.AsyncSessionLocal", test_session_local)
    yield test_session_local
    await engine.dispose()


def _tool(tools):
    return next(t for t in tools if t.name == "simulate_scenario")


@pytest.mark.asyncio
async def test_simulate_scenario_computes_cash_flow_and_goal_time(seeded_session_factory):
    tools = build_scenario_tools(user_id=1)
    # avg total expense over 2 months = (700k Ăn uống + 200k Giải trí) = 900k/month
    result = await _tool(tools).ainvoke({"changes": {"Ăn uống": -500000}, "horizon_months": 4})

    assert "900,000đ" in result  # baseline average total expense surfaced
    assert "tăng 500,000đ" in result  # extra monthly savings from the cut
    assert "2,000,000đ" in result  # 500,000 * 4 months horizon
    # remaining = 20,000,000 - 14,000,000 = 6,000,000; /500,000 = 12 months
    assert "12 tháng" in result


@pytest.mark.asyncio
async def test_simulate_scenario_unknown_category(seeded_session_factory):
    tools = build_scenario_tools(user_id=1)
    result = await _tool(tools).ainvoke({"changes": {"Không tồn tại": -100000}})
    assert "Không tìm thấy danh mục" in result


@pytest.mark.asyncio
async def test_simulate_scenario_warns_when_cut_exceeds_actual_spend(seeded_session_factory):
    tools = build_scenario_tools(user_id=1)
    # avg Ăn uống = 700,000/month — asking to cut 2,000,000 isn't achievable.
    result = await _tool(tools).ainvoke({"changes": {"Ăn uống": -2_000_000}})
    assert "không thể cắt" in result.lower()


@pytest.mark.asyncio
async def test_simulate_scenario_flags_at_risk_budget_not_in_scenario(seeded_session_factory):
    tools = build_scenario_tools(user_id=1)
    # Giải trí has a 150,000 budget but averages 200,000/month spend — should be flagged
    # as at-risk since it's not part of the scenario (only Ăn uống is being changed).
    result = await _tool(tools).ainvoke({"changes": {"Ăn uống": -100000}})
    assert "Giải trí" in result
    assert "gần/vượt hạn mức" in result


@pytest.mark.asyncio
async def test_simulate_scenario_no_transaction_history(seeded_session_factory):
    tools = build_scenario_tools(user_id=2)
    result = await _tool(tools).ainvoke({"changes": {"Ăn uống": -100000}})
    assert "Chưa có đủ dữ liệu" in result


@pytest.mark.asyncio
async def test_simulate_scenario_requires_changes(seeded_session_factory):
    tools = build_scenario_tools(user_id=1)
    result = await _tool(tools).ainvoke({"changes": {}})
    assert "ít nhất một danh mục" in result


@pytest.mark.asyncio
async def test_simulate_scenario_increase_does_not_speed_up_goal(seeded_session_factory):
    tools = build_scenario_tools(user_id=1)
    result = await _tool(tools).ainvoke({"changes": {"Ăn uống": 300000}})
    assert "giảm 300,000đ" in result
    assert "không rút ngắn được thời gian" in result


@pytest.mark.asyncio
async def test_simulate_scenario_artifact_has_goal_projection_timeline(seeded_session_factory):
    from langchain_core.messages import ToolCall

    tools = build_scenario_tools(user_id=1)
    tool_call = ToolCall(
        name="simulate_scenario",
        args={"changes": {"Ăn uống": -500000}, "horizon_months": 4},
        id="call_1",
        type="tool_call",
    )
    tool_message = await _tool(tools).ainvoke(tool_call)

    artifact = tool_message.artifact
    assert artifact["extra_monthly_savings"] == 500000
    assert artifact["horizon_months"] == 4
    assert len(artifact["projections"]) == 1

    projection = artifact["projections"][0]
    assert projection["goal_name"] == "Mua laptop"
    assert projection["remaining"] == 6_000_000
    assert projection["months_needed"] == 12
    assert len(projection["timeline"]) == 4
    assert projection["timeline"][0] == {"month": "T+1", "projected_saved": 14_500_000}
    # plateaus at target_amount once reached, even past months_needed
    assert projection["timeline"][-1]["projected_saved"] <= projection["target_amount"]


@pytest.mark.asyncio
async def test_simulate_scenario_no_artifact_on_error_path(seeded_session_factory):
    from langchain_core.messages import ToolCall

    tools = build_scenario_tools(user_id=1)
    tool_call = ToolCall(name="simulate_scenario", args={"changes": {}}, id="call_1", type="tool_call")
    tool_message = await _tool(tools).ainvoke(tool_call)
    assert tool_message.artifact == {}
