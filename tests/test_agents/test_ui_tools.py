from datetime import date

import pytest
import pytest_asyncio

from src.agents.tools import ui_tools
from src.agents.tools.ui_tools import (
    build_budget_card_tools,
    build_chart_tools,
    build_dashboard_tools,
    request_user_input,
    suggest_replies,
)
from src.db.models import Budget, Category, Goal, Role, Transaction, TxType, User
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


@pytest_asyncio.fixture
async def chart_session_factory(monkeypatch):
    """Three months of transaction history (June/July/August 2025) across two
    categories, plus goals — enough to exercise every chart_* tool."""
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍔", color="#f59e0b", type=TxType.chi, is_default=True))
        session.add(Category(id=2, name="Di chuyển", icon="🚗", color="#3b82f6", type=TxType.chi, is_default=True))
        for month, food, transport in ((6, 300_000, 100_000), (7, 400_000, 150_000), (8, 500_000, 200_000)):
            session.add(Transaction(user_id=1, category_id=1, tx_date=date(2025, month, 5), description="ăn", type=TxType.chi, amount=-food))
            session.add(Transaction(user_id=1, category_id=2, tx_date=date(2025, month, 6), description="đi lại", type=TxType.chi, amount=-transport))
            session.add(Transaction(user_id=1, tx_date=date(2025, month, 1), description="lương", type=TxType.thu, amount=10_000_000))
        session.add(Goal(id=1, user_id=1, name="Mua laptop", target_amount=20_000_000, saved_amount=15_000_000))
        session.add(Goal(id=2, user_id=1, name="Du lịch", target_amount=8_000_000, saved_amount=1_000_000))
        await session.commit()

    monkeypatch.setattr("src.agents.tools.ui_tools.AsyncSessionLocal", test_session_local)
    yield test_session_local
    await engine.dispose()


@pytest_asyncio.fixture
async def refund_chart_session_factory(monkeypatch):
    """A fully-refunded August purchase (linked_transaction_id -> the chi row) plus an
    un-refunded July one and a real salary — exercises category_spent_range/net_chi_rows
    across the chart/widget tools the same way the budget/report pages were checked."""
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍔", color="#f59e0b", type=TxType.chi, is_default=True))
        session.add(Budget(user_id=1, category_id=1, period="2025-08", limit_amount=300_000))

        july_meal = Transaction(
            user_id=1, category_id=1, tx_date=date(2025, 7, 5), description="Ăn tháng 7",
            type=TxType.chi, amount=-250_000,
        )
        august_meal = Transaction(
            user_id=1, category_id=1, tx_date=date(2025, 8, 5), description="Ăn nhà hàng",
            type=TxType.chi, amount=-400_000,
        )
        session.add_all([july_meal, august_meal])
        await session.flush()

        session.add(
            Transaction(
                user_id=1, tx_date=date(2025, 8, 10), description="Hoàn tiền",
                type=TxType.thu, amount=400_000, linked_transaction_id=august_meal.id,
            )
        )
        session.add(
            Transaction(
                user_id=1, tx_date=date(2025, 8, 1), description="Lương", type=TxType.thu, amount=10_000_000,
            )
        )
        await session.commit()

    monkeypatch.setattr("src.agents.tools.ui_tools.AsyncSessionLocal", test_session_local)
    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_request_budget_card_nets_a_fully_refunded_purchase(refund_chart_session_factory):
    tools = build_budget_card_tools(user_id=1)
    content, artifact = await _tool(tools, "request_budget_card").coroutine(category="Ăn uống", period="2025-08")

    # Gross was 400,000 (over the 300,000 limit); netted against the linked refund it's 0.
    assert artifact["spent"] == 0
    assert artifact["remaining"] == 300_000
    assert "0" in content


@pytest.mark.asyncio
async def test_request_dashboard_summary_does_not_flag_a_netted_budget_as_over_limit(refund_chart_session_factory):
    tools = build_dashboard_tools(user_id=1)
    _content, artifact = await _tool(tools, "request_dashboard_summary").coroutine(period="2025-08")

    # Without netting, 400,000 spent > 300,000 limit would flag this budget as over.
    assert artifact["budget"] == {"total": 1, "over_limit": 0}


@pytest.mark.asyncio
async def test_chart_category_over_time_nets_a_fully_refunded_month(refund_chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_category_over_time").coroutine(category="Ăn uống", months=2)

    values = {p["label"]: p["value"] for p in artifact["data"]}
    assert values == {"T7": 250_000, "T8": 0}
    assert "0" in content or "0đ" in content


@pytest.mark.asyncio
async def test_chart_period_comparison_category_nets_a_fully_refunded_month(refund_chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_period_comparison").coroutine(
        period="2025-08", compare_period="2025-07", category="Ăn uống"
    )

    values = {p["label"]: p["value"] for p in artifact["data"]}
    assert values == {"Tháng 7/2025": 250_000, "Tháng 8/2025": 0}


@pytest.mark.asyncio
async def test_chart_income_vs_expense_excludes_refund_from_income_and_nets_expense(refund_chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_income_vs_expense").coroutine(months=2)

    by_label = {p["label"]: p for p in artifact["data"]}
    # The 400,000 refund must NOT show up as income — only the real 10,000,000 salary.
    assert by_label["T8"]["income"] == 10_000_000
    assert by_label["T8"]["expense"] == 0
    assert by_label["T7"]["expense"] == 250_000


@pytest.mark.asyncio
async def test_chart_spending_by_day_nets_a_fully_refunded_day(refund_chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_spending_by_day").coroutine(
        date_from="2025-08-01", date_to="2025-08-10"
    )

    day5 = next(p for p in artifact["data"] if p["label"] == "5/8")
    assert day5["value"] == 0


@pytest.mark.asyncio
async def test_chart_spending_by_category_single_month(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_spending_by_category").coroutine(period="2025-08")

    assert artifact["chart_type"] == "pie"
    values = {p["label"]: p["value"] for p in artifact["data"]}
    assert values == {"Ăn uống": 500_000, "Di chuyển": 200_000}
    assert "2025-08" in artifact["title"]


@pytest.mark.asyncio
async def test_chart_spending_by_category_multi_month_range(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_spending_by_category").coroutine(period="2025-08", months=3)

    values = {p["label"]: p["value"] for p in artifact["data"]}
    # sum of June + July + August for each category
    assert values == {"Ăn uống": 300_000 + 400_000 + 500_000, "Di chuyển": 100_000 + 150_000 + 200_000}
    assert "2025-06" in artifact["title"] and "2025-08" in artifact["title"]


@pytest.mark.asyncio
async def test_chart_income_vs_expense_respects_months_param(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_income_vs_expense").coroutine(months=2)

    assert len(artifact["data"]) == 2
    assert artifact["data"][-1]["label"] == "T8"
    assert artifact["data"][-1]["expense"] == 700_000  # 500k food + 200k transport in August


@pytest.mark.asyncio
async def test_chart_income_vs_expense_default_is_six_months(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_income_vs_expense").coroutine()

    # only 3 months of data exist, so it's capped at what's actually there
    assert len(artifact["data"]) == 3


@pytest.mark.asyncio
async def test_chart_goal_progress_includes_target_sorted_by_pct(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_goal_progress").coroutine()

    assert artifact["chart_type"] == "bar"
    # "Du lịch" is at 1/8 = 12.5%, "Mua laptop" is at 15/20 = 75% — least-progressed first
    assert [p["label"] for p in artifact["data"]] == ["Du lịch", "Mua laptop"]
    du_lich = artifact["data"][0]
    assert du_lich["value"] == 1_000_000
    assert du_lich["target"] == 8_000_000


@pytest.mark.asyncio
async def test_chart_goal_progress_no_goals(chart_session_factory):
    tools = build_chart_tools(user_id=2)  # different user, no goals seeded
    content, artifact = await _tool(tools, "chart_goal_progress").coroutine()

    assert artifact == {}
    assert "chưa có mục tiêu" in content


@pytest.mark.asyncio
async def test_chart_category_over_time(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_category_over_time").coroutine(category="Ăn uống", months=3)

    assert artifact["chart_type"] == "line"
    assert [p["value"] for p in artifact["data"]] == [300_000, 400_000, 500_000]
    assert "Ăn uống" in artifact["title"]


@pytest.mark.asyncio
async def test_chart_category_over_time_unknown_category(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_category_over_time").coroutine(category="Không tồn tại")

    assert artifact == {}
    assert "Không tìm thấy danh mục" in content


@pytest.mark.asyncio
async def test_chart_spending_by_day(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_spending_by_day").coroutine(
        date_from="2025-08-04", date_to="2025-08-07"
    )

    assert artifact["chart_type"] == "line"
    # one point per day in range, even days with no spending (value 0)
    assert [p["value"] for p in artifact["data"]] == [0, 500_000, 200_000, 0]
    assert "04/08" in artifact["title"] and "07/08" in artifact["title"]


@pytest.mark.asyncio
async def test_chart_spending_by_day_swaps_reversed_range(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_spending_by_day").coroutine(
        date_from="2025-08-07", date_to="2025-08-04"
    )

    assert len(artifact["data"]) == 4


@pytest.mark.asyncio
async def test_chart_spending_by_day_rejects_bad_format(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_spending_by_day").coroutine(
        date_from="04-08-2025", date_to="2025-08-07"
    )

    assert artifact == {}
    assert "YYYY-MM-DD" in content


@pytest.mark.asyncio
async def test_chart_spending_by_day_rejects_too_long_range(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_spending_by_day").coroutine(
        date_from="2025-01-01", date_to="2025-12-31"
    )

    assert artifact == {}
    assert "62 ngày" in content


@pytest.mark.asyncio
async def test_chart_spending_by_day_no_data(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_spending_by_day").coroutine(
        date_from="2025-01-01", date_to="2025-01-05"
    )

    assert artifact == {}
    assert "2025-01-01" in content


@pytest.mark.asyncio
async def test_chart_period_comparison_totals(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_period_comparison").coroutine(
        period="2025-08", compare_period="2025-07"
    )

    assert artifact["chart_type"] == "bar"
    assert [p["label"] for p in artifact["data"]] == ["Tháng 7/2025", "Tháng 8/2025"]
    assert artifact["data"][0]["expense"] == 400_000 + 150_000
    assert artifact["data"][1]["expense"] == 500_000 + 200_000
    assert artifact["data"][0]["income"] == 10_000_000
    assert artifact["data"][1]["income"] == 10_000_000


@pytest.mark.asyncio
async def test_chart_period_comparison_defaults_to_previous_month(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_period_comparison").coroutine(period="2025-08")

    # compare_period omitted -> should fall back to the calendar month right before period
    assert [p["label"] for p in artifact["data"]] == ["Tháng 7/2025", "Tháng 8/2025"]


@pytest.mark.asyncio
async def test_chart_period_comparison_single_category(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_period_comparison").coroutine(
        period="2025-08", compare_period="2025-07", category="Ăn uống"
    )

    assert artifact["chart_type"] == "bar"
    assert [p["value"] for p in artifact["data"]] == [400_000, 500_000]
    assert "Ăn uống" in artifact["title"]


@pytest.mark.asyncio
async def test_chart_period_comparison_unknown_category(chart_session_factory):
    tools = build_chart_tools(user_id=1)
    content, artifact = await _tool(tools, "chart_period_comparison").coroutine(
        period="2025-08", category="Không tồn tại"
    )

    assert artifact == {}
    assert "Không tìm thấy danh mục" in content
