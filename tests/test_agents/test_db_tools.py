from datetime import date

import pytest
import pytest_asyncio

from src.agents.tools import db_tools
from src.agents.tools.db_tools import build_finance_db_tools
from src.db.models import Budget, Category, Goal, Role, Transaction, TxType, User
from tests.conftest import make_test_session_factory

# forecast_spending reads date.today() internally — freeze it so "current period"/
# "day of month" math is deterministic regardless of when the suite actually runs.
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
    monkeypatch.setattr(db_tools, "date", _FrozenDate)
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
async def test_get_transactions_limit_is_capped_regardless_of_request(seeded_session_factory, monkeypatch):
    from src.agents.tools import db_tools

    monkeypatch.setattr(db_tools, "MAX_TRANSACTIONS_LIMIT", 2)
    async with seeded_session_factory() as session:
        for i in range(5):
            session.add(
                Transaction(
                    user_id=1, tx_date=date(2025, 8, 1), description=f"tx{i}", type=TxType.chi, amount=-1000
                )
            )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_transactions").ainvoke({"limit": 9999})
    tx_lines = [line for line in result.splitlines() if line.startswith("GD")]
    assert len(tx_lines) == 2


@pytest.mark.asyncio
async def test_get_transactions_period_scoped_defaults_to_all_not_just_20(seeded_session_factory, monkeypatch):
    """Reproduces a user-reported bug: asking about a whole month's transactions
    silently came back capped at 20, even though the month itself (25 here) bounds the
    result just fine — a period/date-range-scoped query with no explicit `limit` should
    return everything up to MAX_TRANSACTIONS_LIMIT, not the smaller unscoped default."""
    from src.agents.tools import db_tools

    monkeypatch.setattr(db_tools, "MAX_TRANSACTIONS_LIMIT", 100)
    async with seeded_session_factory() as session:
        for i in range(25):
            session.add(
                Transaction(
                    user_id=1, tx_date=date(2025, 8, 2), description=f"tx{i}", type=TxType.chi, amount=-1000,
                )
            )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_transactions").ainvoke({"period": "2025-08"})
    tx_lines = [line for line in result.splitlines() if line.startswith("GD")]
    assert len(tx_lines) == 26  # 25 new + the 1 seeded "Bún bò Huế"
    assert "CHƯA đầy đủ" not in result


@pytest.mark.asyncio
async def test_get_transactions_unscoped_still_defaults_to_20(seeded_session_factory):
    """No period/date-range at all ('giao dịch gần đây của tôi') stays capped at the
    smaller default — that query is genuinely open-ended across all history, unlike a
    period-scoped one which is naturally bounded by the period itself."""
    async with seeded_session_factory() as session:
        for i in range(25):
            session.add(
                Transaction(
                    user_id=1, tx_date=date(2025, 1 + i % 7, 2), description=f"tx{i}", type=TxType.chi, amount=-1000,
                )
            )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_transactions").ainvoke({})
    tx_lines = [line for line in result.splitlines() if line.startswith("GD")]
    assert len(tx_lines) == 20
    assert "CHƯA đầy đủ" in result


@pytest.mark.asyncio
async def test_get_transactions_notes_truncation_when_still_exceeding_the_cap(seeded_session_factory, monkeypatch):
    from src.agents.tools import db_tools

    monkeypatch.setattr(db_tools, "MAX_TRANSACTIONS_LIMIT", 5)
    async with seeded_session_factory() as session:
        for i in range(10):
            session.add(
                Transaction(
                    user_id=1, tx_date=date(2025, 8, 2), description=f"tx{i}", type=TxType.chi, amount=-1000,
                )
            )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_transactions").ainvoke({"period": "2025-08"})
    tx_lines = [line for line in result.splitlines() if line.startswith("GD")]
    assert len(tx_lines) == 5
    assert "CHƯA đầy đủ" in result
    assert "get_spending_summary" in result


@pytest.mark.asyncio
async def test_get_spending_summary_totals(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(
            Transaction(user_id=1, tx_date=date(2025, 8, 5), description="Lương", type=TxType.thu, amount=10_000_000)
        )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_spending_summary").ainvoke({"period": "2025-08"})
    assert "10,000,000" in result
    assert "65,000" in result  # the seeded Bún bò Huế expense
    assert "9,935,000" in result  # balance = income - expense, computed in code


@pytest.mark.asyncio
async def test_get_spending_summary_group_by_category(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_spending_summary").ainvoke({"period": "2025-08", "group_by": "category"})
    assert "Ăn uống" in result
    assert "65,000" in result


@pytest.mark.asyncio
async def test_get_spending_summary_defaults_to_current_month(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_spending_summary").ainvoke({})
    assert "Tháng" in result


@pytest.mark.asyncio
async def test_get_budget_status_computes_spent(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_budget_status").ainvoke({})
    assert "Ăn uống" in result
    assert "65,000" in result
    assert "1,000,000" in result


@pytest.mark.asyncio
async def test_get_budget_status_includes_overall_budget(seeded_session_factory):
    from src.db.models import OverallBudget

    async with seeded_session_factory() as session:
        session.add(OverallBudget(user_id=1, period="2025-08", limit_amount=5_000_000))
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_budget_status").ainvoke({})
    assert "TỔNG" in result
    assert "5,000,000" in result
    assert "Ăn uống" in result  # still includes the per-category line too


@pytest.mark.asyncio
async def test_get_goals_computes_progress(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_goals").ainvoke({})
    assert "Mua laptop" in result
    assert "60%" in result


@pytest.mark.asyncio
async def test_forecast_spending_projects_pace_and_flags_risk(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 8, 10), description="Ăn thêm",
                type=TxType.chi, amount=-485000,
            )
        )
        await session.commit()

    # spent_so_far = 65,000 + 485,000 = 550,000 by day 15/31 -> projected ~1,136,667
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "forecast_spending").ainvoke({})
    assert "Ăn uống" in result
    assert "550,000đ" in result
    assert "1,136,667đ" in result
    assert "1,000,000đ" in result
    assert "114%" in result
    assert "CAO — dự kiến vượt hạn mức" in result


@pytest.mark.asyncio
async def test_forecast_spending_explicit_category_without_budget(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(Category(id=2, name="Giải trí", icon="🎬", color="#8b5cf6", type=TxType.chi, is_default=True))
        session.add(
            Transaction(
                user_id=1, category_id=2, tx_date=date(2025, 8, 10), description="Xem phim",
                type=TxType.chi, amount=-100000,
            )
        )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "forecast_spending").ainvoke({"category": "Giải trí"})
    assert "Giải trí" in result
    assert "chưa có hạn mức để so sánh" in result
    assert "rủi ro" not in result.lower()


@pytest.mark.asyncio
async def test_forecast_spending_unknown_category(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "forecast_spending").ainvoke({"category": "Không tồn tại"})
    assert "Không tìm thấy danh mục" in result


@pytest.mark.asyncio
async def test_forecast_spending_insufficient_data_early_month(seeded_session_factory, monkeypatch):
    class _EarlyMonth(date):
        @classmethod
        def today(cls):
            return date(2025, 8, 2)

    monkeypatch.setattr(db_tools, "date", _EarlyMonth)

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "forecast_spending").ainvoke({})
    assert "chưa đủ dữ liệu" in result.lower()


@pytest.mark.asyncio
async def test_forecast_spending_no_budgeted_categories(seeded_session_factory):
    tools = build_finance_db_tools(user_id=2)  # no budgets seeded for this user
    result = await _tool(tools, "forecast_spending").ainvoke({})
    assert "Chưa thiết lập ngân sách" in result


@pytest.mark.asyncio
async def test_forecast_spending_notes_trend_driver(seeded_session_factory):
    async with seeded_session_factory() as session:
        # A prior completed month gives recent_monthly_averages a real baseline that
        # excludes the still-in-progress August — August's own light spending should
        # then read as notably below that baseline.
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 7, 10), description="Ăn nhiều",
                type=TxType.chi, amount=-300000,
            )
        )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "forecast_spending").ainvoke({})
    assert "thấp hơn mức chi TB gần đây" in result
    assert "55%" in result


@pytest.mark.asyncio
async def test_suggest_budget_amount_insufficient_history(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "suggest_budget_amount").ainvoke({"category": "Ăn uống"})
    assert "chưa có đủ lịch sử" in result.lower()


@pytest.mark.asyncio
async def test_suggest_budget_amount_rounds_up_category_average(seeded_session_factory):
    async with seeded_session_factory() as session:
        # A completed prior month (July) gives recent_monthly_averages a real baseline
        # that excludes the still-in-progress August.
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 7, 10), description="Ăn nhiều",
                type=TxType.chi, amount=-320000,
            )
        )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "suggest_budget_amount").ainvoke({"category": "Ăn uống"})
    assert "320,000" in result  # the real average, stated plainly
    assert "350,000" in result  # rounded up to the nearest 50,000


@pytest.mark.asyncio
async def test_suggest_budget_amount_unknown_category(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 7, 10), description="x",
                type=TxType.chi, amount=-100000,
            )
        )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "suggest_budget_amount").ainvoke({"category": "Không tồn tại"})
    assert "Không tìm thấy danh mục" in result


@pytest.mark.asyncio
async def test_suggest_budget_amount_overall(seeded_session_factory):
    async with seeded_session_factory() as session:
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 7, 10), description="Ăn nhiều",
                type=TxType.chi, amount=-320000,
            )
        )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "suggest_budget_amount").ainvoke({})
    assert "tổng" in result.lower()
    assert "320,000" in result
    assert "350,000" in result


@pytest.mark.asyncio
async def test_get_spending_pattern_insufficient_history(seeded_session_factory):
    # Fixture only seeds the current (frozen) month — no completed prior months.
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_spending_pattern").ainvoke({})
    assert "chưa đủ dữ liệu" in result.lower()


@pytest.mark.asyncio
async def test_get_spending_pattern_flags_standout_bucket(seeded_session_factory):
    async with seeded_session_factory() as session:
        for month in (6, 7):
            for day, amount in ((3, -50_000), (10, -50_000), (18, -50_000), (25, -350_000)):
                session.add(
                    Transaction(
                        user_id=1, category_id=1, tx_date=date(2025, month, day),
                        description="x", type=TxType.chi, amount=amount,
                    )
                )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_spending_pattern").ainvoke({})
    assert "22-cuối tháng" in result
    assert "350,000" in result
    assert "180" in result  # % above baseline


@pytest.mark.asyncio
async def test_get_transactions_artifact_includes_clickable_codes(seeded_session_factory):
    from langchain_core.messages import ToolCall

    tools = build_finance_db_tools(user_id=1)
    tool_call = ToolCall(name="get_transactions", args={}, id="call_1", type="tool_call")
    tool_message = await _tool(tools, "get_transactions").ainvoke(tool_call)

    assert "GD1 |" in tool_message.content
    artifact = tool_message.artifact
    assert artifact["transactions"] == [
        {
            "code": "GD1",
            "tx_date": "2025-08-01",
            "description": "Bún bò Huế",
            "category_name": "Ăn uống",
            "type": "chi",
            "amount": -65000,
            "linked_transaction_id": None,
        }
    ]


@pytest.mark.asyncio
async def test_get_transactions_custom_date_range_excludes_transactions_outside_it(seeded_session_factory):
    from langchain_core.messages import ToolCall

    async with seeded_session_factory() as session:
        # Seeded fixture already has one transaction on 2025-08-01 ("Bún bò Huế") — add
        # one inside the requested range and one clearly outside it.
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 8, 10), description="Trong khoảng",
                type=TxType.chi, amount=-40000,
            )
        )
        session.add(
            Transaction(
                user_id=1, category_id=1, tx_date=date(2025, 8, 22), description="Ngoài khoảng",
                type=TxType.chi, amount=-30000,
            )
        )
        await session.commit()

    tools = build_finance_db_tools(user_id=1)
    tool_call = ToolCall(
        name="get_transactions", args={"start_date": "2025-08-01", "end_date": "2025-08-15"}, id="call_1", type="tool_call"
    )
    tool_message = await _tool(tools, "get_transactions").ainvoke(tool_call)

    descriptions = {tx["description"] for tx in tool_message.artifact["transactions"]}
    assert descriptions == {"Bún bò Huế", "Trong khoảng"}
    assert "Ngoài khoảng" not in tool_message.content


@pytest.mark.asyncio
async def test_get_transactions_invalid_date_range(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_transactions").ainvoke({"start_date": "not-a-date", "end_date": "2025-08-15"})
    assert "không hợp lệ" in result


@pytest.mark.asyncio
async def test_get_transaction_detail_by_code(seeded_session_factory):
    from langchain_core.messages import ToolCall

    tools = build_finance_db_tools(user_id=1)
    tool_call = ToolCall(name="get_transaction_detail", args={"code": "GD1"}, id="call_1", type="tool_call")
    tool_message = await _tool(tools, "get_transaction_detail").ainvoke(tool_call)

    assert "GD1" in tool_message.content
    assert "Bún bò Huế" in tool_message.content
    artifact = tool_message.artifact
    assert artifact["code"] == "GD1"
    assert artifact["description"] == "Bún bò Huế"
    assert artifact["amount"] == -65000
    assert artifact["category_name"] == "Ăn uống"
    assert artifact["status"] == "hoan_thanh"
    assert artifact["source"] == "manual"


@pytest.mark.asyncio
async def test_get_transaction_detail_accepts_hash_and_bare_number(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    tool = _tool(tools, "get_transaction_detail")
    for code in ("GD1", "#1", "1"):
        result = await tool.ainvoke({"code": code})
        assert "Bún bò Huế" in result


@pytest.mark.asyncio
async def test_get_transaction_detail_not_found(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_transaction_detail").ainvoke({"code": "GD999"})
    assert "Không tìm thấy giao dịch" in result


@pytest.mark.asyncio
async def test_get_transaction_detail_invalid_code(seeded_session_factory):
    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "get_transaction_detail").ainvoke({"code": "abc"})
    assert "không hợp lệ" in result


@pytest.mark.asyncio
async def test_get_transaction_detail_scoped_to_owning_user(seeded_session_factory):
    # Transaction id=1 belongs to user_id=1 — a different user must not be able to see it.
    tools = build_finance_db_tools(user_id=2)
    result = await _tool(tools, "get_transaction_detail").ainvoke({"code": "GD1"})
    assert "Không tìm thấy giao dịch" in result


@pytest.mark.asyncio
async def test_evaluate_spending_risk_reports_real_balance_and_rolling_spend(seeded_session_factory, monkeypatch):
    def _fake_predict(**kwargs):
        # Real balance/roll_sum_amount_7d get computed by the tool itself from the DB —
        # asserting on them here pins down that the tool actually queried real numbers
        # instead of passing through placeholders.
        assert kwargs["balance"] == -65000  # fixture's one seeded transaction, no cash account yet
        assert kwargs["roll_sum_amount_7d"] == 0  # the seeded transaction is outside the last 7 days
        return {"risk_probability": 0.82, "risk_code": "HIGH", "risk_label": "🔴 Rủi ro cao", "is_risky": True}

    monkeypatch.setattr("src.agents.tools.db_tools.predict_spending_risk", _fake_predict)

    tools = build_finance_db_tools(user_id=1)
    result = await _tool(tools, "evaluate_spending_risk").ainvoke({})
    assert "Rủi ro cao" in result
    assert "82%" in result
    assert "-65,000" in result or "-65000" in result


@pytest.mark.asyncio
async def test_evaluate_spending_risk_handles_no_transactions(seeded_session_factory, monkeypatch):
    def _fake_predict(**kwargs):
        assert kwargs["description"] == ""
        assert kwargs["amount"] == 0
        return {"risk_probability": 0.0, "risk_code": "LOW", "risk_label": "🟢 An toàn", "is_risky": False}

    monkeypatch.setattr("src.agents.tools.db_tools.predict_spending_risk", _fake_predict)

    tools = build_finance_db_tools(user_id=2)  # user_id=2 has no seeded transactions at all
    result = await _tool(tools, "evaluate_spending_risk").ainvoke({})
    assert "An toàn" in result
