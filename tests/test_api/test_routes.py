from datetime import datetime

import pytest
from langchain_core.messages import AIMessage, ToolMessage


class _FrozenDatetime(datetime):
    """Freezes `datetime.now(tz)` inside src.api.routes so day-range inference
    ("từ ngày 1 đến ngày 15") resolves against a fixed "today" instead of the real
    clock — otherwise tests using a specific year in their fixture data (e.g.
    2025-08-15) would only pass while the suite happens to run in that same month."""

    @classmethod
    def now(cls, tz=None):
        return datetime(2025, 8, 22, 12, 0, tzinfo=tz)


class _FakeAgent:
    """Stands in for the real LangGraph agent so chat tests don't hit Gemini.
    Records exactly what message list it was invoked with, so tests can assert
    prior conversation turns are actually being fed back as context."""

    def __init__(self, reply: str = "OK"):
        self.reply = reply
        self.received_messages = None

    async def ainvoke(self, payload, config=None):
        self.received_messages = payload["messages"]
        return {"messages": [*payload["messages"], AIMessage(content=self.reply)]}


class _FakeUserInputRequestAgent:
    """Simulates a turn where the agent called request_user_input — the frontend
    should get the args straight from the tool_call, not the reply text."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                AIMessage(
                    content="Bạn muốn hoàn thành mục tiêu vào ngày nào?",
                    tool_calls=[
                        {
                            "name": "request_user_input",
                            "args": {
                                "input_type": "date",
                                "prompt": "Bạn muốn hoàn thành mục tiêu vào ngày nào?",
                            },
                            "id": "call_1",
                            "type": "tool_call",
                        }
                    ],
                ),
            ]
        }


class _FakeChartAgent:
    """Simulates a turn where the agent called chart_spending_by_category — the frontend
    should get the real numbers from the ToolMessage's artifact (computed server-side
    from the DB), never anything the model said in its reply text."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="Đã hiển thị biểu đồ chi tiêu theo danh mục tháng 2025-07.",
                    name="chart_spending_by_category",
                    tool_call_id="call_1",
                    artifact={
                        "chart_type": "pie",
                        "title": "Chi tiêu theo danh mục — Tháng 2025-07",
                        "data": [{"label": "Ăn uống", "value": 260000, "color": "#f59e0b"}],
                    },
                ),
                AIMessage(content="Đây là biểu đồ chi tiêu của bạn tháng 7."),
            ]
        }


class _FakeContributeGoalAgent:
    """Simulates a turn where the agent called contribute_to_goal — it returns the same
    artifact shape as chart_goal_progress, and must be surfaced through chart_data the
    same way (it's in _CHART_TOOL_NAMES precisely so the existing chart widget renders it
    without any new frontend plumbing)."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="Đã góp thêm 500,000đ vào mục tiêu 'Mua xe máy'.",
                    name="contribute_to_goal",
                    tool_call_id="call_1",
                    artifact={
                        "chart_type": "bar",
                        "title": "Tiến độ mục tiêu tiết kiệm",
                        "data": [{"label": "Mua xe máy", "value": 500000, "target": 2000000}],
                    },
                ),
                AIMessage(content="Đã ghi nhận khoản góp thêm của bạn."),
            ]
        }


class _FakeTransactionListAgent:
    """Simulates a turn where the agent called get_transactions — the frontend should
    get the real rows (with clickable codes) from the ToolMessage's artifact."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="GD7 | 2025-07-01 | Ăn trưa | Ăn uống | -65,000đ",
                    name="get_transactions",
                    tool_call_id="call_tx_1",
                    artifact={
                        "transactions": [
                            {
                                "code": "GD7",
                                "tx_date": "2025-07-01",
                                "description": "Ăn trưa",
                                "category_name": "Ăn uống",
                                "type": "chi",
                                "amount": -65000,
                            }
                        ]
                    },
                ),
                AIMessage(content="Đây là các giao dịch gần đây của bạn."),
            ]
        }


class _FakeTransactionListRestatementAgent:
    """Regression fixture for a real observed bug: despite the prompt rule not to,
    the model restated the widget's own rows as a numbered day-by-day breakdown
    ("1. **Ngày 15/08**:\n   - Đổ xăng...") instead of a short comment — duplicating
    the transaction_list widget shown below it."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="GD1 | 2025-08-15 | Đổ xăng | Di chuyển | -75,000đ",
                    name="get_transactions",
                    tool_call_id="call_tx_1",
                    artifact={
                        "transactions": [
                            {
                                "code": "GD1", "tx_date": "2025-08-15", "description": "Đổ xăng",
                                "category_name": "Di chuyển", "type": "chi", "amount": -75000,
                            }
                        ]
                    },
                ),
                AIMessage(
                    content=(
                        "Dưới đây là danh sách các chi tiêu của bạn từ ngày 1 đến ngày 15 tháng 8 năm 2026:\n\n"
                        "1. **Ngày 15/08**:\n   - Đổ xăng - Di chuyển: -75,000đ\n\n"
                        "2. **Ngày 14/08**:\n   - Buffet cuối tuần - Ăn uống: -350,000đ"
                    )
                ),
            ]
        }


class _FakeTransactionDetailAgent:
    """Simulates a turn where the agent called get_transaction_detail after the user
    clicked a transaction code — the frontend should get the full real row."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="Chi tiết GD7: 2025-07-01 | Ăn trưa | Ăn uống | -65,000đ",
                    name="get_transaction_detail",
                    tool_call_id="call_tx_2",
                    artifact={
                        "code": "GD7",
                        "tx_date": "2025-07-01",
                        "description": "Ăn trưa",
                        "category_name": "Ăn uống",
                        "type": "chi",
                        "amount": -65000,
                        "payment_method": None,
                        "note": None,
                        "status": "hoan_thanh",
                        "source": "manual",
                        "created_at": "2025-07-01T12:00:00",
                    },
                ),
                AIMessage(content="Đây là chi tiết giao dịch GD7."),
            ]
        }


class _FakeDashboardAgent:
    """Simulates a turn where the agent called request_dashboard_summary — the frontend
    should get the real numbers from the ToolMessage's artifact, never anything the
    model said in its reply text."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="Đã hiển thị tổng quan tài chính tháng 2025-07: thu 15,000,000đ, chi 8,500,000đ, số dư 6,500,000đ.",
                    name="request_dashboard_summary",
                    tool_call_id="call_dash_1",
                    artifact={
                        "period": "2025-07",
                        "income": 15_000_000,
                        "expense": 8_500_000,
                        "balance": 6_500_000,
                        "savings_rate": 43.3,
                        "top_category": {"name": "Ăn uống", "amount": 3_000_000},
                        "budget": {"total": 4, "over_limit": 1},
                        "goals": {"count": 2, "total_saved": 5_000_000, "total_target": 20_000_000},
                    },
                ),
                AIMessage(content="Đây là tổng quan tài chính tháng 7 của bạn."),
            ]
        }


class _FakeBudgetCardAgent:
    """Simulates a turn where the agent called request_budget_card AND suggest_replies —
    the frontend should get real numbers from the artifact, and suggestions straight off
    the tool call args, never anything the model said in its reply text."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="Đã hiển thị thẻ ngân sách 'Ăn uống' tháng 2025-07: đã chi 0đ / hạn mức 2,000,000đ, còn lại 2,000,000đ.",
                    name="request_budget_card",
                    tool_call_id="call_budget_1",
                    artifact={
                        "category": "Ăn uống",
                        "icon": "🍔",
                        "color": "#f59e0b",
                        "period": "2025-07",
                        "spent": 0,
                        "limit": 2_000_000,
                        "remaining": 2_000_000,
                        "days_left": 21,
                    },
                ),
                AIMessage(
                    content="Ngân sách Ăn uống của bạn còn nguyên 2.000.000đ.",
                    tool_calls=[
                        {
                            "name": "suggest_replies",
                            "args": {"suggestions": ["Nhắc khi gần hết ngân sách", "Thêm ngân sách mục khác"]},
                            "id": "call_suggest_1",
                            "type": "tool_call",
                        }
                    ],
                ),
            ]
        }


class _FakeKnowledgeAgent:
    """Returns the search_knowledge tool artifact — local RAG citations should surface
    through the same `citations` field as web research, tagged source_tier='internal'."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="[Nguồn: Quỹ dự phòng khẩn cấp]\nNên để dành 3-6 tháng chi phí.",
                    name="search_knowledge",
                    tool_call_id="call_kb_1",
                    artifact={
                        "citations": [
                            {
                                "title": "Quỹ dự phòng khẩn cấp",
                                "url": "",
                                "cited_text": None,
                                "source_tier": "internal",
                            }
                        ]
                    },
                ),
                AIMessage(content="Theo tài liệu 'Quỹ dự phòng khẩn cấp', bạn nên để dành 3-6 tháng chi phí."),
            ]
        }


class _FakeWebResearchAgent:
    """Returns the web tool artifact so the API must expose structured citations."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="Grounded web evidence is available.",
                    name="research_web",
                    tool_call_id="call_web_1",
                    artifact={
                        "citations": [
                            {
                                "title": "State Bank",
                                "url": "https://www.sbv.gov.vn/example",
                                "cited_text": "Interest-rate information",
                                "source_tier": "official",
                            }
                        ],
                        "cache_status": "miss",
                        "search_queries": ["interest rate Vietnam"],
                    },
                ),
                AIMessage(content="Day la thong tin da duoc kiem chung tren web."),
            ]
        }


class _FakeProposalAgent:
    """Simulates a turn where a propose_* tool created a pending HITL proposal —
    same '#<id>' text pattern the real tools embed for _extract_proposal_ids."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(content="Đã tạo đề xuất #7 chờ phê duyệt.", name="propose_create_goal", tool_call_id="1"),
                AIMessage(content="Tôi đã tạo đề xuất #7, vui lòng phê duyệt trong khung chat."),
            ]
        }


@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    # test DB is reachable, so the live check should report it as such — not a hardcoded string
    assert data["database_status"] == "online"
    assert data["ai_model_status"] in {"online", "missing_api_key"}


@pytest.mark.asyncio
async def test_chat_empty_message(client):
    response = await client.post("/api/v1/chat", json={"message": ""})
    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_chat_never_blocked_by_monthly_quota(client_with_db, monkeypatch):
    # No real payment gateway exists (see src/services/quota.py's module docstring) --
    # check_chat_quota is a permanent no-op, so a Plus-tier user well past the old
    # monthly cap must still get a normal reply, not a 402.
    from sqlalchemy import select

    from src.api import routes as routes_module
    from src.db.models import AgentLog, AgentStatus, Subscription, SubscriptionTier
    from src.services.quota import QUOTA_DEFAULTS

    client, session_factory = client_with_db
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))

    async with session_factory() as session:
        sub = (await session.scalars(select(Subscription))).one()
        sub.tier = SubscriptionTier.plus
        for _ in range(QUOTA_DEFAULTS["plus_chat_per_month"] + 50):
            session.add(AgentLog(user_id=sub.user_id, request_type="chat", model="test-model", status=AgentStatus.success))
        await session.commit()

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_chat_enabled_by_default(client, monkeypatch):
    """A missing system_settings row must fail open — chat works normally when no
    admin has ever touched the kill switch."""
    from src.api import routes as routes_module

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": fake)

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_chat_blocked_when_kill_switch_disabled(client_with_db, monkeypatch):
    from src.api import routes as routes_module
    from src.db.models import SystemSetting

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(SystemSetting(key="chat_enabled", value="false"))
        await session.commit()

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": fake)

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 503
    assert fake.received_messages is None  # agent must never be invoked


@pytest.mark.asyncio
async def test_agent_status(client):
    response = await client.get("/api/v1/status")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_chat_history_empty_by_default(client):
    r = await client.get("/api/v1/chat/history")
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.asyncio
async def test_chat_persists_user_and_ai_messages(client, monkeypatch):
    from src.api import routes as routes_module

    fake = _FakeAgent(reply="Bạn đã chi 100.000đ hôm nay.")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": fake)

    r = await client.post("/api/v1/chat", json={"message": "Tôi chi bao nhiêu hôm nay?"})
    assert r.status_code == 200
    assert r.json()["response"] == "Bạn đã chi 100.000đ hôm nay."

    r = await client.get("/api/v1/chat/history")
    assert r.status_code == 200
    history = r.json()
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[0]["content"] == "Tôi chi bao nhiêu hôm nay?"
    assert history[1]["role"] == "ai"
    assert history[1]["content"] == "Bạn đã chi 100.000đ hôm nay."
    # a plain text-only turn must round-trip with every widget field null
    for key in (
        "chart_data", "dashboard_data", "budget_card", "goal_simulation",
        "transaction_list", "transaction_detail",
    ):
        assert history[1][key] is None


@pytest.mark.asyncio
async def test_chat_history_persists_and_replays_widget(client, monkeypatch):
    """Regression test: reloading the page (re-fetching /chat/history) must show the
    same widget the live response carried, not just the surrounding text — previously
    ChatMessage only stored `content`, so every chart/dashboard/list a user saw
    vanished on refresh even though the text still referenced it."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeChartAgent())

    r = await client.post("/api/v1/chat", json={"message": "Vẽ biểu đồ chi tiêu theo danh mục"})
    assert r.status_code == 200
    live_chart = r.json()["chart_data"]
    assert live_chart is not None

    r = await client.get("/api/v1/chat/history")
    assert r.status_code == 200
    history = r.json()
    ai_row = next(row for row in history if row["role"] == "ai")
    assert ai_row["chart_data"] == live_chart
    assert ai_row["dashboard_data"] is None
    assert ai_row["transaction_list"] is None


@pytest.mark.asyncio
async def test_chat_history_persists_and_replays_citations(client, monkeypatch):
    """Regression test: reloading the page must re-show the "Nguồn tham khảo" sources
    for a message, not just its text — previously ChatMessage never stored citations at
    all, so a properly-sourced web-research answer lost its sources the moment the page
    was refreshed."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeWebResearchAgent())

    r = await client.post("/api/v1/chat", json={"message": "Lãi suất hiện nay thế nào?"})
    assert r.status_code == 200
    live_citations = r.json()["citations"]
    assert live_citations

    r = await client.get("/api/v1/chat/history")
    assert r.status_code == 200
    ai_row = next(row for row in r.json() if row["role"] == "ai")
    assert ai_row["citations"] == live_citations


def test_deserialize_citations_ignores_corrupt_json():
    """A row with unreadable citations_json (bad JSON, missing required fields) must
    degrade to an empty list rather than failing the entire history request."""
    from src.api.routes import _deserialize_citations

    assert _deserialize_citations(None) == []
    assert _deserialize_citations("") == []
    assert _deserialize_citations("not json at all") == []
    assert _deserialize_citations('[{"missing": "required fields"}]') == []


def test_deserialize_widget_ignores_corrupt_json():
    """A row with unreadable widget_json (bad JSON, unknown 'kind', schema mismatch)
    must degrade to 'no widget' rather than failing the entire history request."""
    from src.api.routes import _deserialize_widget

    assert _deserialize_widget(None) == {}
    assert _deserialize_widget("") == {}
    assert _deserialize_widget("not json at all") == {}
    assert _deserialize_widget('{"kind": "not_a_real_widget_type", "data": {}}') == {}
    assert _deserialize_widget('{"kind": "chart_data", "data": {"missing": "required fields"}}') == {}


@pytest.mark.asyncio
async def test_chat_feeds_prior_history_back_into_agent(client, monkeypatch):
    from src.api import routes as routes_module

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": fake)

    await client.post("/api/v1/chat", json={"message": "Câu hỏi 1"})
    await client.post("/api/v1/chat", json={"message": "Câu hỏi 2"})

    # the second call's agent input must include the first turn's user+ai messages as context
    assert [m.content for m in fake.received_messages] == ["Câu hỏi 1", "OK", "Câu hỏi 2"]


@pytest.mark.asyncio
async def test_chat_feeds_stored_memory_into_agent(client_with_db, monkeypatch):
    from src.api import routes as routes_module
    from src.db.models import UserMemory

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(UserMemory(user_id=1, content="Ăn chay"))
        session.add(UserMemory(user_id=1, content="Làm freelance, thu nhập không đều"))
        await session.commit()

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": fake)

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 200

    memory_messages = [m for m in fake.received_messages if getattr(m, "type", None) == "system"]
    assert len(memory_messages) == 1
    assert "Ăn chay" in memory_messages[0].content
    assert "Làm freelance, thu nhập không đều" in memory_messages[0].content


@pytest.mark.asyncio
async def test_chat_omits_memory_message_when_user_has_none(client, monkeypatch):
    from src.api import routes as routes_module

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": fake)

    await client.post("/api/v1/chat", json={"message": "Xin chào"})

    assert not any(getattr(m, "type", None) == "system" for m in fake.received_messages)


@pytest.mark.asyncio
async def test_chat_history_capped_at_max_messages(client, monkeypatch):
    from src.api import routes as routes_module

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": fake)
    monkeypatch.setattr(routes_module, "MAX_HISTORY_MESSAGES", 2)

    await client.post("/api/v1/chat", json={"message": "Câu 1"})
    await client.post("/api/v1/chat", json={"message": "Câu 2"})
    await client.post("/api/v1/chat", json={"message": "Câu 3"})

    # only the most recent 2 stored messages (from turn 2) should be fed back as context
    assert [m.content for m in fake.received_messages] == ["Câu 2", "OK", "Câu 3"]


@pytest.mark.asyncio
async def test_clear_chat_history(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent())
    await client.post("/api/v1/chat", json={"message": "Xin chào"})

    r = await client.delete("/api/v1/chat/history")
    assert r.status_code == 204

    r = await client.get("/api/v1/chat/history")
    assert r.json() == []


@pytest.mark.asyncio
async def test_chat_history_requires_auth(auth_client):
    client, _ = auth_client
    r = await client.get("/api/v1/chat/history")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_chat_without_session_id_resumes_most_recent_session(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent())

    r1 = await client.post("/api/v1/chat", json={"message": "Câu hỏi 1"})
    r2 = await client.post("/api/v1/chat", json={"message": "Câu hỏi 2"})

    assert r1.json()["session_id"] == r2.json()["session_id"]


@pytest.mark.asyncio
async def test_new_chat_session_starts_a_fresh_thread_without_prior_history(client, monkeypatch):
    """"Trò chuyện mới": creating a session explicitly and chatting on it must not
    pull in an unrelated, already-active thread's history."""
    from src.api import routes as routes_module

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": fake)

    await client.post("/api/v1/chat", json={"message": "Chuyện cũ"})

    new_session = await client.post("/api/v1/chat/sessions")
    assert new_session.status_code == 201
    new_session_id = new_session.json()["id"]
    assert new_session.json()["title"] is None

    r = await client.post("/api/v1/chat", json={"message": "Chuyện mới", "session_id": new_session_id})
    assert r.status_code == 200
    assert r.json()["session_id"] == new_session_id
    assert [m.content for m in fake.received_messages] == ["Chuyện mới"]


@pytest.mark.asyncio
async def test_chat_with_unknown_session_id_is_404(client):
    r = await client.post("/api/v1/chat", json={"message": "hi", "session_id": 999999})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_list_chat_sessions_excludes_empty_and_orders_by_recent_activity(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent())

    r1 = await client.post("/api/v1/chat", json={"message": "Đầu tiên"})
    session1 = r1.json()["session_id"]

    empty_session_id = (await client.post("/api/v1/chat/sessions")).json()["id"]  # never messaged — must not be listed

    new_session_id = (await client.post("/api/v1/chat/sessions")).json()["id"]
    r2 = await client.post("/api/v1/chat", json={"message": "Gần đây nhất", "session_id": new_session_id})
    session2 = r2.json()["session_id"]
    assert session2 == new_session_id != session1

    r = await client.get("/api/v1/chat/sessions")
    assert r.status_code == 200
    sessions = r.json()
    assert [s["id"] for s in sessions] == [session2, session1]
    assert sessions[0]["title"] == "Gần đây nhất"
    assert empty_session_id not in [s["id"] for s in sessions]


@pytest.mark.asyncio
async def test_get_chat_session_messages_scoped_to_that_session(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))

    r1 = await client.post("/api/v1/chat", json={"message": "Phiên 1"})
    session1 = r1.json()["session_id"]
    new_session_id = (await client.post("/api/v1/chat/sessions")).json()["id"]
    await client.post("/api/v1/chat", json={"message": "Phiên 2", "session_id": new_session_id})

    r = await client.get(f"/api/v1/chat/sessions/{session1}/messages")
    assert r.status_code == 200
    assert [m["content"] for m in r.json()] == ["Phiên 1", "OK"]


@pytest.mark.asyncio
async def test_get_chat_session_messages_for_foreign_or_missing_session_is_404(client):
    r = await client.get("/api/v1/chat/sessions/999999/messages")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_delete_chat_session_removes_it_from_the_list(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent())

    r1 = await client.post("/api/v1/chat", json={"message": "Xóa cái này"})
    session1 = r1.json()["session_id"]

    r = await client.delete(f"/api/v1/chat/sessions/{session1}")
    assert r.status_code == 204

    r = await client.get("/api/v1/chat/sessions")
    assert r.json() == []


@pytest.mark.asyncio
async def test_delete_chat_session_requires_ownership(client):
    r = await client.delete("/api/v1/chat/sessions/999999")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_log_chat_turn_creates_a_session_when_the_user_has_never_chatted(client):
    """Reproduces the real bug this endpoint fixes: OCR/CSV preview in the chat UI never
    calls POST /chat, so if it's the FIRST thing a user does, no session ever existed to
    hold it — the whole exchange (and any later reload) looked like it never happened."""
    r = await client.post(
        "/api/v1/chat/log-turn",
        json={"user_content": "receipt.jpg", "ai_content": "Mình đã đọc được thông tin từ hóa đơn."},
    )
    assert r.status_code == 200
    session_id = r.json()["session_id"]

    listed = await client.get("/api/v1/chat/sessions")
    assert [s["id"] for s in listed.json()] == [session_id]
    assert listed.json()[0]["title"] == "receipt.jpg"

    messages = await client.get(f"/api/v1/chat/sessions/{session_id}/messages")
    assert [(m["role"], m["content"]) for m in messages.json()] == [
        ("user", "receipt.jpg"),
        ("ai", "Mình đã đọc được thông tin từ hóa đơn."),
    ]


@pytest.mark.asyncio
async def test_log_chat_turn_continues_the_most_recent_session_without_an_explicit_id(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent())
    r1 = await client.post("/api/v1/chat", json={"message": "Câu hỏi trước"})
    existing_session_id = r1.json()["session_id"]

    r2 = await client.post("/api/v1/chat/log-turn", json={"user_content": "receipt.jpg", "ai_content": "OK"})
    assert r2.json()["session_id"] == existing_session_id

    messages = await client.get(f"/api/v1/chat/sessions/{existing_session_id}/messages")
    assert [m["content"] for m in messages.json()] == ["Câu hỏi trước", "OK", "receipt.jpg", "OK"]


@pytest.mark.asyncio
async def test_log_chat_turn_does_not_overwrite_an_existing_session_title(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent())
    r1 = await client.post("/api/v1/chat", json={"message": "Tiêu đề gốc"})
    session_id = r1.json()["session_id"]

    await client.post("/api/v1/chat/log-turn", json={"session_id": session_id, "user_content": "receipt.jpg", "ai_content": "OK"})

    listed = await client.get("/api/v1/chat/sessions")
    assert listed.json()[0]["title"] == "Tiêu đề gốc"


@pytest.mark.asyncio
async def test_log_chat_turn_with_unknown_session_id_is_404(client):
    r = await client.post(
        "/api/v1/chat/log-turn", json={"session_id": 999999, "user_content": "x", "ai_content": "y"}
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_log_chat_turn_persists_and_replays_the_ocr_result_widget(client):
    """The interactive review card itself (not just the surrounding text) must survive
    a reload — otherwise the user has to re-scan the receipt to see what was read."""
    ocr_result = {
        "is_receipt": True, "description": "WinMart+", "tx_date": "2025-09-08", "amount": 147900,
        "type": "chi", "suggested_category_id": 1, "suggested_category_name": "Mua sắm", "confidence": 0.95,
    }
    r = await client.post(
        "/api/v1/chat/log-turn",
        json={"user_content": "receipt.jpg", "ai_content": "Mình đã đọc được thông tin.", "ocr_result": ocr_result},
    )
    session_id = r.json()["session_id"]

    messages = await client.get(f"/api/v1/chat/sessions/{session_id}/messages")
    ai_message = messages.json()[1]
    assert ai_message["ocr_result"] == ocr_result
    assert ai_message["csv_preview"] is None


def _image_bytes(content: bytes = b"\xff\xd8\xff\xe0fakejpegbytes", content_type: str = "image/jpeg"):
    return {"file": ("receipt.jpg", content, content_type)}


@pytest.mark.asyncio
async def test_upload_chat_image_can_be_fetched_back(client, monkeypatch, tmp_path):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "_CHAT_UPLOAD_DIR", tmp_path)
    content = b"\xff\xd8\xff\xe0fakejpegbytes"

    r = await client.post("/api/v1/chat/upload-image", files=_image_bytes(content))
    assert r.status_code == 200
    image_url = r.json()["image_url"]
    assert image_url.startswith("/api/v1/chat/uploads/")

    fetched = await client.get(image_url)
    assert fetched.status_code == 200
    assert fetched.content == content


@pytest.mark.asyncio
async def test_upload_chat_image_rejects_non_image(client, tmp_path, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "_CHAT_UPLOAD_DIR", tmp_path)
    r = await client.post("/api/v1/chat/upload-image", files=_image_bytes(b"not an image", "text/plain"))
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_get_chat_upload_rejects_a_different_owner_id(client):
    r = await client.get("/api/v1/chat/uploads/999999/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.jpg")
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_get_chat_upload_rejects_a_malformed_filename(client):
    """Guards against path traversal — a filename that isn't exactly our own
    uuid4().hex + known extension shape must 404 before ever touching the filesystem."""
    r = await client.get("/api/v1/chat/uploads/2/../../../../etc/passwd")
    assert r.status_code in (403, 404)  # 403 if it doesn't even match the caller's own id


@pytest.mark.asyncio
async def test_log_chat_turn_persists_the_image_url_on_the_user_message(client):
    r = await client.post(
        "/api/v1/chat/log-turn",
        json={
            "user_content": "receipt.jpg", "ai_content": "OK",
            "image_url": "/api/v1/chat/uploads/2/deadbeefdeadbeefdeadbeefdeadbeef.jpg",
        },
    )
    session_id = r.json()["session_id"]

    messages = await client.get(f"/api/v1/chat/sessions/{session_id}/messages")
    user_message, ai_message = messages.json()
    assert user_message["image_url"] == "/api/v1/chat/uploads/2/deadbeefdeadbeefdeadbeefdeadbeef.jpg"
    assert ai_message["image_url"] is None


@pytest.mark.asyncio
async def test_chat_surfaces_user_input_request(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeUserInputRequestAgent())

    r = await client.post("/api/v1/chat", json={"message": "Tôi muốn tạo mục tiêu tiết kiệm mua xe"})
    assert r.status_code == 200
    assert r.json()["user_input_request"] == {
        "input_type": "date",
        "prompt": "Bạn muốn hoàn thành mục tiêu vào ngày nào?",
        "options": None,
    }


@pytest.mark.asyncio
async def test_chat_no_user_input_request_by_default(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 200
    assert r.json()["user_input_request"] is None


@pytest.mark.asyncio
async def test_chat_surfaces_choice_input_request_with_options(client, monkeypatch):
    from src.api import routes as routes_module

    class _FakeChoiceAgent:
        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    AIMessage(
                        content="Bạn muốn xem danh mục nào?",
                        tool_calls=[
                            {
                                "name": "request_user_input",
                                "args": {
                                    "input_type": "choice",
                                    "prompt": "Bạn muốn xem danh mục nào?",
                                    "options": ["Ăn uống", "Giải trí"],
                                },
                                "id": "call_1",
                                "type": "tool_call",
                            }
                        ],
                    ),
                ]
            }

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeChoiceAgent())

    r = await client.post("/api/v1/chat", json={"message": "cho tôi chọn danh mục"})
    assert r.status_code == 200
    assert r.json()["user_input_request"] == {
        "input_type": "choice",
        "prompt": "Bạn muốn xem danh mục nào?",
        "options": ["Ăn uống", "Giải trí"],
    }


@pytest.mark.asyncio
async def test_chat_surfaces_chart_data(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeChartAgent())

    r = await client.post("/api/v1/chat", json={"message": "Vẽ biểu đồ chi tiêu theo danh mục"})
    assert r.status_code == 200
    chart = r.json()["chart_data"]
    assert chart["chart_type"] == "pie"
    assert chart["data"] == [{"label": "Ăn uống", "value": 260000, "income": None, "expense": None, "target": None, "color": "#f59e0b"}]


@pytest.mark.asyncio
async def test_chat_surfaces_chart_data_for_contribute_to_goal(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeContributeGoalAgent())

    r = await client.post("/api/v1/chat", json={"message": "Tôi vừa để dành 500k cho mục tiêu mua xe máy"})
    assert r.status_code == 200
    chart = r.json()["chart_data"]
    assert chart["chart_type"] == "bar"
    assert chart["data"] == [{"label": "Mua xe máy", "value": 500000, "income": None, "expense": None, "target": 2000000, "color": None}]


@pytest.mark.asyncio
async def test_chat_surfaces_transaction_list(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeTransactionListAgent())

    r = await client.post("/api/v1/chat", json={"message": "Liệt kê giao dịch tháng này"})
    assert r.status_code == 200
    body = r.json()
    assert body["transaction_list"]["transactions"] == [
        {
            "code": "GD7",
            "tx_date": "2025-07-01",
            "description": "Ăn trưa",
            "category_name": "Ăn uống",
            "type": "chi",
            "amount": -65000,
            "linked_transaction_id": None,
        }
    ]
    # No linked refund for GD7 in this test DB, so the netted total equals the gross amount.
    assert body["transaction_list"]["total_chi_net"] == 65000
    assert body["transaction_list"]["total_thu_net"] == 0
    assert body["transaction_detail"] is None


@pytest.mark.asyncio
async def test_chat_transaction_list_nets_a_refunded_purchase(client_with_db, monkeypatch):
    """Reproduces a user-reported bug: the transaction-list widget's own "Tổng chi"
    header double-counted a fully-refunded purchase as real spend (client-side raw sum)
    even though the AI's text answer (get_spending_summary) already netted it — this
    locks in that the widget's total (routes.py's _attach_netted_totals) matches."""
    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        shoes = Transaction(
            user_id=1, category_id=1, tx_date=datetime(2025, 8, 27).date(), description="Mua giày Shoppe",
            type=TxType.chi, amount=-500_000,
        )
        session.add(shoes)
        await session.flush()
        session.add(
            Transaction(
                user_id=1, tx_date=datetime(2025, 8, 29).date(), description="Hoàn tiền trả giày",
                type=TxType.thu, amount=500_000, linked_transaction_id=shoes.id,
            )
        )
        # A real, un-refunded expense so the netted total isn't trivially zero.
        lunch = Transaction(
            user_id=1, category_id=1, tx_date=datetime(2025, 8, 2).date(), description="Ăn trưa",
            type=TxType.chi, amount=-65_000,
        )
        session.add(lunch)
        await session.commit()
        shoes_id, lunch_id = shoes.id, lunch.id

    class _FakeRefundedListAgent:
        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    ToolMessage(
                        content=f"GD{shoes_id} | 2025-08-27 | Mua giày Shoppe | Ăn uống | -500,000đ",
                        name="get_transactions",
                        tool_call_id="call_tx_2",
                        artifact={
                            "transactions": [
                                {
                                    "code": f"GD{shoes_id}", "tx_date": "2025-08-27", "description": "Mua giày Shoppe",
                                    "category_name": "Ăn uống", "type": "chi", "amount": -500_000,
                                },
                                {
                                    "code": f"GD{lunch_id}", "tx_date": "2025-08-02", "description": "Ăn trưa",
                                    "category_name": "Ăn uống", "type": "chi", "amount": -65_000,
                                },
                            ]
                        },
                    ),
                    AIMessage(content="Đây là các giao dịch chi tiêu tháng 8 của bạn."),
                ]
            }

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeRefundedListAgent())

    r = await client.post("/api/v1/chat", json={"message": "Liệt kê chi tiêu tháng 8"})
    assert r.status_code == 200
    total_chi_net = r.json()["transaction_list"]["total_chi_net"]
    # 500,000 (fully refunded, nets to 0) + 65,000 (untouched) = 65,000 — NOT the raw 565,000.
    assert total_chi_net == 65_000


@pytest.mark.asyncio
async def test_chat_strips_transaction_list_restatement_prose(client, monkeypatch):
    """Regression test: when the model restates a transaction_list widget's own rows as
    a numbered day-by-day breakdown instead of a short comment, the persisted/returned
    response text should be trimmed down to just the model's intro sentence — the
    widget already shows the real rows, so the duplicate prose must not survive."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeTransactionListRestatementAgent())
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    # Explicit "liệt kê giao dịch" wording keeps this on the list-widget path (a bare
    # "chi tiêu từ ngày..." question without it now defaults to a chart instead).
    r = await client.post(
        "/api/v1/chat", json={"message": "liệt kê giao dịch từ ngày 1 đến ngày 15 tôi đã có những chi tiêu nào"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["response"].strip() == "Dưới đây là danh sách các chi tiêu của bạn từ ngày 1 đến ngày 15 tháng 8 năm 2026:"
    assert "Ngày 15/08" not in body["response"]
    assert "Ngày 14/08" not in body["response"]
    # the widget itself must still carry the real row(s), untouched by the text trim
    assert body["transaction_list"]["transactions"][0]["code"] == "GD1"


class _FakeTransactionListPlainNumberedRestatementAgent:
    """Same restatement bug as _FakeTransactionListRestatementAgent, but the plainer
    shape actually observed too: no bold markdown at all, just one numbered line per
    row ("1. Đổ xăng - 75,000đ (15/08)")."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="GD1 | 2025-08-15 | Đổ xăng | Di chuyển | -75,000đ",
                    name="get_transactions",
                    tool_call_id="call_tx_1",
                    artifact={"transactions": [{
                        "code": "GD1", "tx_date": "2025-08-15", "description": "Đổ xăng",
                        "category_name": "Di chuyển", "type": "chi", "amount": -75000,
                    }]},
                ),
                AIMessage(
                    content=(
                        "Trong khoảng thời gian từ ngày 1 đến ngày 15, bạn đã có những chi tiêu sau:\n\n"
                        "1. Đổ xăng - 75,000đ (15/08)\n\n"
                        "2. Buffet cuối tuần - 350,000đ (14/08)\n\n"
                        "Nếu bạn cần thêm thông tin gì khác, hãy cho tôi biết!"
                    )
                ),
            ]
        }


@pytest.mark.asyncio
async def test_chat_strips_plain_numbered_restatement_prose(client, monkeypatch):
    """Regression test for the plainer (non-bold) shape of the same restatement bug —
    the strip logic must not depend on markdown bold markers being present."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeTransactionListPlainNumberedRestatementAgent())
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post("/api/v1/chat", json={"message": "từ ngày 1 đến ngày 15 tôi đã có những chi tiêu nào?"})
    assert r.status_code == 200
    body = r.json()
    assert body["response"].strip() == "Trong khoảng thời gian từ ngày 1 đến ngày 15, bạn đã có những chi tiêu sau:"
    assert "Đổ xăng" not in body["response"]
    assert "Buffet cuối tuần" not in body["response"]


class _FakeTransactionListWholeMonthAgent:
    """Regression fixture for a real observed bug: the user asked for a specific day
    range ("từ ngày 1 đến ngày 15") but the model called get_transactions without
    start_date/end_date, so the artifact came back with the WHOLE month instead of just
    the 15 days asked for."""

    async def ainvoke(self, payload, config=None):
        rows = [
            {
                "code": f"GD{day}", "tx_date": f"2025-08-{day:02d}", "description": f"Giao dịch ngày {day}",
                "category_name": "Khác", "type": "chi", "amount": -10000,
            }
            for day in range(1, 23)  # spans the whole month, not just 1-15
        ]
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="danh sách giao dịch tháng 8", name="get_transactions",
                    tool_call_id="call_tx_1", artifact={"transactions": rows},
                ),
                AIMessage(content="Đây là các giao dịch của bạn."),
            ]
        }


@pytest.mark.asyncio
async def test_chat_corrects_transaction_list_to_the_day_range_asked(client, monkeypatch):
    """Regression test: even when get_transactions itself returns the whole month (the
    model skipped start_date/end_date), the widget returned to the frontend must be
    narrowed down to the day range the user's own message actually asked for."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeTransactionListWholeMonthAgent())
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post(
        "/api/v1/chat", json={"message": "liệt kê giao dịch từ ngày 1 đến ngày 15 tôi đã có những chi tiêu nào?"}
    )
    assert r.status_code == 200
    dates = {tx["tx_date"] for tx in r.json()["transaction_list"]["transactions"]}
    assert dates == {f"2025-08-{day:02d}" for day in range(1, 16)}


@pytest.mark.asyncio
async def test_chat_synthesizes_transaction_table_for_bare_day_range_query(client_with_db, monkeypatch):
    """Regression test for the recurring bug, now per the reversed product decision: a
    bare day-range spending question ("chi tiêu từ ngày 1 đến 15", no explicit 'biểu
    đồ'/'trực quan' wording) must default to a paginated transaction TABLE, not a
    forced chart — even when the model answers entirely in prose without calling ANY
    tool. Because the override queries the real rows directly rather than depending on
    a tool artifact, it must produce the correct table regardless of what the model did."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        for day in range(1, 23):  # spans the whole month, not just 1-15
            session.add(
                Transaction(
                    user_id=1, tx_date=date_cls(2025, 8, day), description=f"Giao dịch ngày {day}",
                    type=TxType.chi, amount=-10_000,
                )
            )
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="Bạn đã chi tiêu như sau."))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post("/api/v1/chat", json={"message": "từ ngày 1 đến ngày 15 tôi đã có những chi tiêu nào?"})
    assert r.status_code == 200
    body = r.json()
    assert body["chart_data"] is None
    rows = body["transaction_list"]["transactions"]
    dates = {tx["tx_date"] for tx in rows}
    assert dates == {f"2025-08-{day:02d}" for day in range(1, 16)}  # only 1-15, not 16-22
    # "từ ngày 1 đến 15" reads starting at day 1 — chronological, not newest-first
    assert [tx["tx_date"] for tx in rows] == [f"2025-08-{day:02d}" for day in range(1, 16)]


@pytest.mark.asyncio
async def test_chat_synthesizes_transaction_table_for_day_to_end_of_month_query(client_with_db, monkeypatch):
    """Regression test: 'từ ngày X đến hết tháng' names the end relatively ('hết
    tháng') instead of an explicit day number — previously infer_day_range_from_text
    didn't recognize this phrasing at all, so the range/sort-order backstop silently
    never fired and the table fell back to the whole month in the tool's own
    newest-first order instead of day 15 through the end of the month, oldest first."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        for day in range(1, 32):  # spans the whole month, not just 15-31
            session.add(
                Transaction(
                    user_id=1, tx_date=date_cls(2025, 8, day), description=f"Giao dịch ngày {day}",
                    type=TxType.chi, amount=-10_000,
                )
            )
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="Bạn đã chi tiêu như sau."))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post("/api/v1/chat", json={"message": "từ ngày 15 đến hết tháng có những chi tiêu nào thế?"})
    assert r.status_code == 200
    rows = r.json()["transaction_list"]["transactions"]
    # only 15-31, not the whole month, and chronological (oldest first) not newest-first
    assert [tx["tx_date"] for tx in rows] == [f"2025-08-{day:02d}" for day in range(15, 32)]


def test_infer_amount_threshold_from_text():
    from src.api.routes import _infer_amount_threshold_from_text

    assert _infer_amount_threshold_from_text("chi tiêu nào lớn hơn 500k") == (">", 500_000)
    assert _infer_amount_threshold_from_text("giao dịch trên 1 triệu") == (">", 1_000_000)
    assert _infer_amount_threshold_from_text("chi tiêu 1.5 triệu trở lên") is None  # "trở lên" not a supported phrase
    assert _infer_amount_threshold_from_text("dưới 200 nghìn") == ("<", 200_000)
    assert _infer_amount_threshold_from_text("ít hơn 50k thôi") == ("<", 50_000)
    assert _infer_amount_threshold_from_text("vượt quá 500.000đ") == (">", 500_000)
    assert _infer_amount_threshold_from_text("từ ngày 1 đến 15 tôi tiêu gì") is None


@pytest.mark.asyncio
async def test_chat_day_range_table_filters_by_amount_threshold(client_with_db, monkeypatch):
    """Regression test: 'lớn hơn 500k' must actually filter the table — previously every
    chi transaction in the range showed up regardless of the amount threshold asked."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 5), description="Ăn trưa", type=TxType.chi, amount=-40_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 10), description="Tiền điện", type=TxType.chi, amount=-650_000))
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="Bạn đã chi tiêu như sau."))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post(
        "/api/v1/chat", json={"message": "từ ngày 1 đến ngày 15 có những chi tiêu nào lớn hơn 500k"}
    )
    assert r.status_code == 200
    rows = r.json()["transaction_list"]["transactions"]
    assert [tx["description"] for tx in rows] == ["Tiền điện"]


@pytest.mark.asyncio
async def test_chat_day_range_table_honors_explicit_month_in_message(client_with_db, monkeypatch):
    """Regression test for a real observed bug: 'today' is frozen to August, but the
    user asked about a day range 'trong tháng 7' (in July) — the table must use July,
    not silently fall back to the current month and come back empty."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 7, 10), description="Tiền điện tháng 6", type=TxType.chi, amount=-600_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 10), description="Tiền điện tháng 7", type=TxType.chi, amount=-650_000))
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="Bạn đã chi tiêu như sau."))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)  # frozen "today" = 2025-08-22

    r = await client.post(
        "/api/v1/chat",
        json={"message": "từ ngày 1 đến ngày 15 có những chi tiêu nào lớn hơn 500k trong tháng 7"},
    )
    assert r.status_code == 200
    rows = r.json()["transaction_list"]["transactions"]
    assert [tx["description"] for tx in rows] == ["Tiền điện tháng 6"]  # the July row, not the August one


@pytest.mark.asyncio
async def test_chat_corrects_transaction_list_by_amount_threshold(client, monkeypatch):
    """Same amount-threshold filtering, but via _correct_transaction_list_range — the
    model already called get_transactions and returned rows on both sides of 500k."""
    from src.api import routes as routes_module

    class _FakeMixedAmountAgent:
        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    ToolMessage(
                        content="...", name="get_transactions", tool_call_id="call_1",
                        artifact={"transactions": [
                            {"code": "GD1", "tx_date": "2025-08-05", "description": "Ăn trưa", "category_name": "Ăn uống", "type": "chi", "amount": -40_000},
                            {"code": "GD2", "tx_date": "2025-08-10", "description": "Tiền điện", "category_name": "Hóa đơn", "type": "chi", "amount": -650_000},
                        ]},
                    ),
                    AIMessage(content="Đây là các giao dịch của bạn."),
                ]
            }

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeMixedAmountAgent())
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post(
        "/api/v1/chat", json={"message": "từ ngày 1 đến ngày 15 có những chi tiêu nào lớn hơn 500k"}
    )
    assert r.status_code == 200
    rows = r.json()["transaction_list"]["transactions"]
    assert [tx["code"] for tx in rows] == ["GD2"]


@pytest.mark.asyncio
async def test_chat_corrects_transaction_list_by_amount_threshold_without_day_range(client, monkeypatch):
    """Regression test: a period-scoped question with no day-range phrasing (e.g. 'tháng
    8 ... lớn hơn 50k') must still filter by amount — previously the amount threshold
    was only ever applied when infer_day_range_from_text also matched, so a plain
    month-scoped question fell through untouched and the whole month's rows showed up
    regardless of the threshold."""
    from src.api import routes as routes_module

    class _FakeMixedAmountAgent:
        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    ToolMessage(
                        content="...", name="get_transactions", tool_call_id="call_1",
                        artifact={"transactions": [
                            {"code": "GD1", "tx_date": "2025-08-05", "description": "Ăn trưa", "category_name": "Ăn uống", "type": "chi", "amount": -40_000},
                            {"code": "GD2", "tx_date": "2025-08-10", "description": "Tiền điện", "category_name": "Hóa đơn", "type": "chi", "amount": -650_000},
                        ]},
                    ),
                    AIMessage(content="Đây là các giao dịch của bạn."),
                ]
            }

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeMixedAmountAgent())
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post(
        "/api/v1/chat", json={"message": "tháng 8 tôi có giao dịch nào lớn hơn 50k không"}
    )
    assert r.status_code == 200
    rows = r.json()["transaction_list"]["transactions"]
    assert [tx["code"] for tx in rows] == ["GD2"]


@pytest.mark.asyncio
async def test_chat_day_range_table_excludes_income_when_asked_about_spending(client_with_db, monkeypatch):
    """Regression test: the user asked specifically about 'chi tiêu' (spending) — income
    rows (e.g. a bonus/thưởng) in the same date range must not show up in the table,
    and must not count toward it either."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 5), description="Ăn trưa", type=TxType.chi, amount=-40_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 10), description="Thưởng", type=TxType.thu, amount=1_500_000))
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="Bạn đã chi tiêu như sau."))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post("/api/v1/chat", json={"message": "từ ngày 1 đến ngày 15 tôi đã chi tiêu những gì?"})
    assert r.status_code == 200
    rows = r.json()["transaction_list"]["transactions"]
    assert [tx["description"] for tx in rows] == ["Ăn trưa"]


@pytest.mark.asyncio
async def test_chat_corrects_transaction_list_filters_income_and_sorts_ascending(client, monkeypatch):
    """Regression test for `_correct_transaction_list_range`: even when the model's own
    get_transactions call returns both income and expense rows in newest-first order,
    a 'chi tiêu' question must narrow to expenses only and re-sort oldest-first."""
    from src.api import routes as routes_module

    class _FakeMixedTypeUnsortedAgent:
        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    ToolMessage(
                        content="...", name="get_transactions", tool_call_id="call_1",
                        artifact={"transactions": [
                            {"code": "GD3", "tx_date": "2025-08-10", "description": "Thưởng", "category_name": "Thưởng", "type": "thu", "amount": 1_500_000},
                            {"code": "GD2", "tx_date": "2025-08-10", "description": "Ăn tối", "category_name": "Ăn uống", "type": "chi", "amount": -80_000},
                            {"code": "GD1", "tx_date": "2025-08-05", "description": "Ăn trưa", "category_name": "Ăn uống", "type": "chi", "amount": -40_000},
                        ]},
                    ),
                    AIMessage(content="Đây là các giao dịch của bạn."),
                ]
            }

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeMixedTypeUnsortedAgent())
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post("/api/v1/chat", json={"message": "từ ngày 1 đến ngày 15 tôi đã chi tiêu những gì?"})
    assert r.status_code == 200
    rows = r.json()["transaction_list"]["transactions"]
    assert [tx["code"] for tx in rows] == ["GD1", "GD2"]  # income (GD3) excluded, oldest first


@pytest.mark.asyncio
async def test_chat_keeps_explicit_chart_request_for_day_range(client, monkeypatch):
    """When the user DOES ask explicitly for a chart/visual, the day-range table
    override must not clobber it — chart_data stays as the model produced."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeChartAgent())

    r = await client.post(
        "/api/v1/chat", json={"message": "vẽ biểu đồ trực quan chi tiêu từ ngày 1 đến ngày 15"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["chart_data"] is not None
    assert body["transaction_list"] is None


@pytest.mark.asyncio
async def test_chat_keeps_transaction_list_when_no_day_range_in_message(client, monkeypatch):
    """The chart-override must be a no-op when the message doesn't match the day-range
    phrasing at all — an ordinary transaction-list request should render as-is."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeTransactionListAgent())

    r = await client.post("/api/v1/chat", json={"message": "cho tôi xem giao dịch ăn uống gần đây"})
    assert r.status_code == 200
    body = r.json()
    assert body["chart_data"] is None
    assert body["transaction_list"]["transactions"][0]["code"] == "GD7"


@pytest.mark.asyncio
async def test_chat_synthesizes_comparison_chart_when_model_answers_in_prose(client, monkeypatch):
    """Regression test for a real observed bug: asked to 'so sánh chi tiêu tháng trước
    và tháng này', the model computed the right numbers via get_spending_summary but
    answered entirely in prose (bullet breakdown per month) without ever calling
    request_chart — no widget at all reached the frontend. The period_comparison chart
    must be synthesized server-side regardless of the model's tool choice."""
    from src.api import routes as routes_module

    reply = (
        "So sánh chi tiêu giữa tháng 7 và tháng 8 năm 2026:\n\n"
        "- Tháng 7:\n- Tổng thu: 10,600,000đ\n- Tổng chi: 3,979,000đ\n- Số dư: 6,621,000đ\n\n"
        "- Tháng 8:\n- Tổng thu: 11,500,000đ\n- Tổng chi: 4,907,000đ\n- Số dư: 6,593,000đ"
    )
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply=reply))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)  # "today" frozen to 2025-08-22

    r = await client.post("/api/v1/chat", json={"message": "so sánh chi tiêu tháng trước và tháng này cho tôi"})
    assert r.status_code == 200
    body = r.json()
    chart = body["chart_data"]
    assert chart is not None
    assert chart["chart_type"] == "bar"
    assert [p["label"] for p in chart["data"]] == ["Tháng 7/2025", "Tháng 8/2025"]
    # the model's own prose breakdown must not survive alongside the synthesized chart
    assert "Tổng thu" not in body["response"]
    assert "Tổng chi" not in body["response"]


@pytest.mark.asyncio
async def test_chat_skips_comparison_chart_for_advice_seeking_question(client, monkeypatch):
    """Regression test for a real observed bug: 'Vì sao chi tiêu tháng này tăng 35% so
    với tháng trước ...? Tôi nên làm gì để tối ưu hơn?' also contains 'so với'/'tháng
    này'/'tháng trước' and matches is_this_vs_last_month_comparison, but the user is
    asking for actionable advice, not a totals chart. Forcing the chart here made
    has_widget=True, which made _strip_widget_restatement trim the model's own bulleted
    advice — the reply came back as just 'Để tối ưu chi tiêu, bạn có thể:' with nothing
    after it. The chart override must not fire, and the model's advice text must
    survive untouched."""
    from src.api import routes as routes_module

    reply = (
        "Để tối ưu chi tiêu, bạn có thể:\n\n"
        "- Đặt ngân sách riêng cho Mua sắm để kiểm soát khoản tăng đột biến.\n"
        "- Xem lại các giao dịch Mua sắm tháng này để loại bỏ chi tiêu không cần thiết.\n"
        "- Theo dõi tiến độ ngân sách hàng tuần thay vì cuối tháng mới kiểm tra."
    )
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply=reply))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post(
        "/api/v1/chat",
        json={
            "message": (
                "Vì sao chi tiêu tháng này tăng 35% so với tháng trước, chủ yếu do "
                "Mua sắm tăng 540.000đ? Tôi nên làm gì để tối ưu hơn?"
            )
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["chart_data"] is None
    assert "Đặt ngân sách riêng cho Mua sắm" in body["response"]
    assert "Theo dõi tiến độ ngân sách hàng tuần" in body["response"]


@pytest.mark.asyncio
async def test_chat_keeps_advice_text_even_when_model_calls_a_chart_tool_itself(client, monkeypatch):
    """Regression test for the second layer of the same bug: even after the backstop
    above is skipped for advice-seeking questions, the model can still independently
    call a chart tool for a 'so sánh ... tăng ... tháng trước' phrased question (same
    failure mode observed for top-expense questions before request docstrings were
    tightened). That real chart_data made has_widget=True, and
    _strip_widget_restatement then chopped off the model's own bulleted advice — the
    reply ended at 'bạn có thể tham khảo một số cách dưới đây:' with nothing after it.
    A widget existing alongside genuine advice text is not 'redundant restated widget
    data' and must not be stripped."""
    from src.api import routes as routes_module

    class _FakeAdviceWithChartAgent:
        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    ToolMessage(
                        content="Đã hiển thị biểu đồ thu nhập và chi tiêu 2 tháng gần nhất.",
                        name="chart_income_vs_expense",
                        tool_call_id="call_1",
                        artifact={
                            "chart_type": "bar",
                            "title": "Thu nhập vs Chi tiêu — 2 tháng gần nhất",
                            "data": [
                                {"label": "T7", "income": 10_600_000, "expense": 3_979_000},
                                {"label": "T8", "income": 11_500_000, "expense": 4_907_000},
                            ],
                        },
                    ),
                    AIMessage(
                        content=(
                            "Chi tiêu tháng 8 tăng so với tháng trước. Để tối ưu chi tiêu, "
                            "bạn có thể tham khảo một số cách dưới đây:\n\n"
                            "- Đặt ngân sách riêng cho danh mục tăng mạnh nhất.\n"
                            "- Xem lại các giao dịch bất thường trong tháng.\n"
                            "- Theo dõi tiến độ ngân sách hàng tuần."
                        )
                    ),
                ]
            }

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAdviceWithChartAgent())
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post(
        "/api/v1/chat",
        json={"message": "Vì sao chi tiêu tháng này tăng so với tháng trước? Tôi nên làm gì để tối ưu hơn?"},
    )
    assert r.status_code == 200
    body = r.json()
    assert "Đặt ngân sách riêng cho danh mục tăng mạnh nhất" in body["response"]
    assert "Theo dõi tiến độ ngân sách hàng tuần" in body["response"]


@pytest.mark.asyncio
async def test_chat_keeps_dashboard_when_no_this_vs_last_month_wording(client, monkeypatch):
    """The comparison-chart override must be a no-op without the specific 'so sánh ...
    tháng này ... tháng trước' phrasing — an ordinary dashboard request stays as-is."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeDashboardAgent())
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post("/api/v1/chat", json={"message": "tình hình tài chính tháng này thế nào?"})
    assert r.status_code == 200
    body = r.json()
    assert body["chart_data"] is None
    assert body["dashboard_data"]["period"] == "2025-07"


@pytest.mark.asyncio
async def test_chat_top_expense_compare_includes_previous_month_with_comparison_wording(
    client_with_db, monkeypatch
):
    """Regression test for a real observed bug, in three layers:

    1. 'so với tháng trước thì tháng này chi tiêu nào lớn nhất' also contains 'so
       với'/'tháng này'/'tháng trước', and the model kept reaching for
       chart_income_vs_expense for it (a REAL tool call with correctly-computed
       totals, not the synthesized this-vs-last-month backstop) despite tool
       docstrings saying not to — so the fix can't rely on "no widget already
       exists" guards; it must override unconditionally for this question shape.
    2. Even when the model does call get_transactions(sort_by="amount_desc"), it
       tends to forget `period`, silently searching the ENTIRE history instead of
       the month actually asked about. The July row below is deliberately the
       larger amount so a fix that just trusts whatever row(s) the model already
       fetched would still get this wrong.
    3. Per product decision, this comparison phrasing should return BOTH months'
       top expense (not just tháng này alone) so the user can see the comparison
       at a glance — the dedicated `top_expense_compare` widget, not a plain
       transaction_list."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    class _FakeIncomeVsExpenseChartAgent:
        """Simulates the actually-observed misroute: the model calls
        chart_income_vs_expense (a real, correctly-computed totals chart) instead of
        get_transactions for this question."""

        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    ToolMessage(
                        content="Đã hiển thị biểu đồ thu nhập và chi tiêu 2 tháng gần nhất.",
                        name="chart_income_vs_expense",
                        tool_call_id="call_1",
                        artifact={
                            "chart_type": "bar",
                            "title": "Thu nhập vs Chi tiêu — 2 tháng gần nhất",
                            "data": [
                                {"label": "T7", "income": 10_600_000, "expense": 3_979_000},
                                {"label": "T8", "income": 11_500_000, "expense": 4_907_000},
                            ],
                        },
                    ),
                    AIMessage(content="So với tháng trước, tổng chi tiêu tháng này cao hơn."),
                ]
            }

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 7, 5), description="Tiền điện tháng 6", type=TxType.chi, amount=-3_000_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 5), description="Ăn trưa", type=TxType.chi, amount=-40_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 10), description="Tiền điện tháng 7", type=TxType.chi, amount=-650_000))
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeIncomeVsExpenseChartAgent())
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)  # frozen "today" = 2025-08-22

    r = await client.post(
        "/api/v1/chat", json={"message": "so với tháng trước thì tháng này chi tiêu nào lớn nhất"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["chart_data"] is None
    assert body["transaction_list"] is None
    compare = body["top_expense_compare"]
    assert compare is not None
    assert compare["current"]["description"] == "Tiền điện tháng 7"  # August's biggest, not July's
    assert compare["current"]["amount"] == -650_000
    assert compare["previous"]["description"] == "Tiền điện tháng 6"
    assert compare["previous"]["amount"] == -3_000_000
    assert compare["pct_change"] is not None
    assert "Tiền điện tháng 7" in body["response"]
    assert "650,000" in body["response"] or "650000" in body["response"]


@pytest.mark.asyncio
async def test_chat_top_expense_compare_uses_explicitly_named_second_month(
    client_with_db, monkeypatch
):
    """Regression test for a real observed bug: 'giao dịch lớn nhất của tháng 8 so với
    giao dịch lớn nhất tháng 10 chênh lệch bao nhiêu?' named two specific, non-adjacent
    months — but the comparison always defaulted to 'tháng liền trước' (August paired
    with July) regardless of which second month the user actually named, silently
    ignoring 'tháng 10' entirely. When a second, distinct month is explicitly named,
    it must be used instead of shifting back one calendar month from the first."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        # July: would be picked by the old "previous month" default — must NOT appear.
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 7, 5), description="Tiền điện tháng 6", type=TxType.chi, amount=-3_000_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 10), description="Tiền điện tháng 7", type=TxType.chi, amount=-650_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 10, 5), description="Sửa xe máy", type=TxType.chi, amount=-900_000))
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)  # frozen "today" = 2025-08-22

    r = await client.post(
        "/api/v1/chat",
        json={"message": "giao dịch lớn nhất của tháng 8 so với giao dịch lớn nhất tháng 10 chênh lệch bao nhiêu?"},
    )
    assert r.status_code == 200
    body = r.json()
    compare = body["top_expense_compare"]
    assert compare is not None
    assert compare["current"]["description"] == "Tiền điện tháng 7"  # August's biggest
    assert compare["current"]["amount"] == -650_000
    assert compare["previous_label"] == "Tháng 10/2025"
    assert compare["previous"]["description"] == "Sửa xe máy"  # October's biggest, not July's
    assert compare["previous"]["amount"] == -900_000


@pytest.mark.asyncio
async def test_chat_top_expense_compare_followup_uses_newly_named_month(
    client_with_db, monkeypatch
):
    """Regression test for a real observed bug: after asking 'giao dịch lớn nhất của
    tháng 7 so với giao dịch lớn nhất tháng 10 chênh lệch bao nhiêu?' (correctly
    answered via the override), a short follow-up 'thế tháng 7 với tháng 9 đi' doesn't
    repeat 'lớn nhất'/'giao dịch' so it wouldn't match is_top_single_expense_query on
    its own — previously this fell through to the model's free-form answer, producing
    inconsistent formatting (plain prose instead of the top_expense_compare card) and
    an incomplete transaction_list widget with only one of the two months' data. Since
    the PREVIOUS turn was itself a top-single-expense query and this turn names two
    months, it must be treated as a continuation and answered with the same card,
    swapping in September (not the old October) as the comparison month."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 7, 5), description="Tiền điện tháng 6", type=TxType.chi, amount=-600_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 9, 15), description="Ăn tối nhà hàng cuối tuần", type=TxType.chi, amount=-300_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 10, 6), description="Tiền điện tháng 9", type=TxType.chi, amount=-680_000))
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)  # frozen "today" = 2025-08-22

    r1 = await client.post(
        "/api/v1/chat",
        json={"message": "giao dịch lớn nhất của tháng 7 so với giao dịch lớn nhất tháng 10 chênh lệch bao nhiêu? hãy tính cụ thể giúp tôi"},
    )
    assert r1.status_code == 200
    compare1 = r1.json()["top_expense_compare"]
    assert compare1["previous_label"] == "Tháng 10/2025"
    assert compare1["previous"]["description"] == "Tiền điện tháng 9"

    r2 = await client.post("/api/v1/chat", json={"message": "thế tháng 7 với tháng 9 đi"})
    assert r2.status_code == 200
    body2 = r2.json()
    compare2 = body2["top_expense_compare"]
    assert compare2 is not None
    assert compare2["current"]["description"] == "Tiền điện tháng 6"  # tháng 7's biggest
    assert compare2["previous_label"] == "Tháng 9/2025"
    assert compare2["previous"]["description"] == "Ăn tối nhà hàng cuối tuần"  # tháng 9's biggest, not October's
    assert body2["transaction_list"] is None


@pytest.mark.asyncio
async def test_chat_top_expense_compare_followup_chain_survives_multiple_turns(
    client_with_db, monkeypatch
):
    """Regression test for a real observed bug: a SECOND consecutive follow-up broke
    the chain. Turn 1 ('so sánh...tháng 8...tháng 10...') matches
    is_top_single_expense_query directly. Turn 2 ('thế còn tháng 7 với tháng 9 thì
    sao') is a follow-up of turn 1 and worked under the previous fix. But turn 3 ('thế
    còn tháng 9 với tháng 10') is a follow-up of turn 2 — and turn 2's OWN message text
    doesn't contain 'lớn nhất'/'giao dịch' either, so a check that only looks one turn
    back at the previous USER message's wording fails here, even though the
    conversation is unambiguously still comparing top expenses. Checking the most
    recent AI turn's persisted widget kind instead of the previous message's wording
    must survive any chain length."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 7, 5), description="Tiền điện tháng 6", type=TxType.chi, amount=-600_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 5), description="Tiền điện tháng 7", type=TxType.chi, amount=-650_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 9, 15), description="Ăn tối nhà hàng cuối tuần", type=TxType.chi, amount=-300_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 10, 6), description="Tiền điện tháng 9", type=TxType.chi, amount=-680_000))
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)  # frozen "today" = 2025-08-22

    r1 = await client.post(
        "/api/v1/chat",
        json={"message": "so sánh giao dịch lớn nhất của tháng 8 với giao dịch lớn nhất của tháng 10 đi"},
    )
    assert r1.status_code == 200
    assert r1.json()["top_expense_compare"] is not None

    r2 = await client.post("/api/v1/chat", json={"message": "thế còn tháng 7 với tháng 9 thì sao"})
    assert r2.status_code == 200
    compare2 = r2.json()["top_expense_compare"]
    assert compare2 is not None
    assert compare2["current"]["description"] == "Tiền điện tháng 6"  # tháng 7's biggest
    assert compare2["previous"]["description"] == "Ăn tối nhà hàng cuối tuần"  # tháng 9's biggest

    r3 = await client.post("/api/v1/chat", json={"message": "thế còn tháng 9 với tháng 10"})
    assert r3.status_code == 200
    body3 = r3.json()
    compare3 = body3["top_expense_compare"]
    assert compare3 is not None
    assert compare3["current"]["description"] == "Ăn tối nhà hàng cuối tuần"  # tháng 9's biggest
    assert compare3["previous_label"] == "Tháng 10/2025"
    assert compare3["previous"]["description"] == "Tiền điện tháng 9"  # tháng 10's biggest
    assert body3["transaction_list"] is None


@pytest.mark.asyncio
async def test_chat_top_expense_compare_supports_smallest_transaction(
    client_with_db, monkeypatch
):
    """Regression test for a real observed bug: 'so sánh giao dịch NHỎ NHẤT của tháng 7
    với giao dịch nhỏ nhất của tháng 10' returned the exact same answer as a prior
    'lớn nhất' (biggest) question — is_top_single_expense_query's regex only ever
    recognized 'lớn nhất'/'nhiều nhất'/'cao nhất', never 'nhỏ nhất', so this message
    fell through to the top-expense-compare FOLLOW-UP path (two months named + previous
    turn was a top_expense_compare widget) which always queried the biggest transaction
    regardless of what word the user actually used — silently wrong, not just
    differently formatted. Each month below has both a big and a small transaction so a
    regression back to always sorting descending would be caught."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 7, 5), description="Tiền điện tháng 6", type=TxType.chi, amount=-600_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 7, 20), description="Gửi xe", type=TxType.chi, amount=-20_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 10, 6), description="Tiền điện tháng 9", type=TxType.chi, amount=-680_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 10, 20), description="Rửa xe", type=TxType.chi, amount=-30_000))
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)  # frozen "today" = 2025-08-22

    # Direct match (no follow-up involved) — "nhỏ nhất" alone must now be recognized.
    r1 = await client.post(
        "/api/v1/chat",
        json={"message": "so sánh giao dịch nhỏ nhất của tháng 7 với giao dịch nhỏ nhất của tháng 10 đi, chênh lệch bao nhiêu? hãy tính toán"},
    )
    assert r1.status_code == 200
    compare1 = r1.json()["top_expense_compare"]
    assert compare1 is not None
    assert compare1["current"]["description"] == "Gửi xe"  # tháng 7's smallest, not "Tiền điện tháng 6"
    assert compare1["current"]["amount"] == -20_000
    assert compare1["previous_label"] == "Tháng 10/2025"
    assert compare1["previous"]["description"] == "Rửa xe"  # tháng 10's smallest, not "Tiền điện tháng 9"
    assert compare1["previous"]["amount"] == -30_000

    # A mid-conversation switch after a "lớn nhất" turn must actually switch direction,
    # not silently keep answering with the biggest transaction (the bug as observed).
    await client.post(
        "/api/v1/chat",
        json={"message": "so sánh giao dịch lớn nhất của tháng 7 với giao dịch lớn nhất của tháng 10 đi"},
    )
    r2 = await client.post(
        "/api/v1/chat",
        json={"message": "so sánh giao dịch nhỏ nhất của tháng 7 với giao dịch nhỏ nhất của tháng 10 đi , chênh lệch bao nhiêu? hãy tính toán"},
    )
    assert r2.status_code == 200
    compare2 = r2.json()["top_expense_compare"]
    assert compare2["current"]["description"] == "Gửi xe"
    assert compare2["previous"]["description"] == "Rửa xe"


@pytest.mark.asyncio
async def test_chat_top_expense_compare_followup_inherits_smallest_direction(
    client_with_db, monkeypatch
):
    """A bare follow-up that restates neither direction ('thế còn tháng 8 với tháng 9
    thì sao') must inherit the SMALLEST direction from the previous turn's own answer
    when that's what it asked for — not silently default back to biggest."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 7, 5), description="Tiền điện tháng 6", type=TxType.chi, amount=-600_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 7, 20), description="Gửi xe", type=TxType.chi, amount=-20_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 5), description="Tiền điện tháng 7", type=TxType.chi, amount=-650_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 20), description="Vé xe bus", type=TxType.chi, amount=-15_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 9, 15), description="Ăn tối nhà hàng cuối tuần", type=TxType.chi, amount=-300_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 9, 20), description="Gửi xe máy", type=TxType.chi, amount=-10_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 10, 6), description="Tiền điện tháng 9", type=TxType.chi, amount=-680_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 10, 20), description="Rửa xe", type=TxType.chi, amount=-30_000))
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)  # frozen "today" = 2025-08-22

    r1 = await client.post(
        "/api/v1/chat",
        json={"message": "giao dịch nhỏ nhất tháng 7 so với giao dịch nhỏ nhất tháng 10 chênh lệch bao nhiêu"},
    )
    assert r1.status_code == 200
    assert r1.json()["top_expense_compare"]["current"]["description"] == "Gửi xe"

    r2 = await client.post("/api/v1/chat", json={"message": "thế còn tháng 8 với tháng 9 thì sao"})
    assert r2.status_code == 200
    compare2 = r2.json()["top_expense_compare"]
    assert compare2 is not None
    assert compare2["current"]["description"] == "Vé xe bus"  # tháng 8's smallest, not "Tiền điện tháng 7"
    assert compare2["previous"]["description"] == "Gửi xe máy"  # tháng 9's smallest, not "Ăn tối nhà hàng cuối tuần"


@pytest.mark.asyncio
async def test_chat_top_expense_compare_omits_previous_month_without_comparison_wording(
    client_with_db, monkeypatch
):
    """Plain 'tháng này chi tiêu nào lớn nhất' (no 'so với'/'so sánh') should answer
    with only the current month — no previous-month reference forced in."""
    from datetime import date as date_cls

    from src.api import routes as routes_module
    from src.db.models import Transaction, TxType

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 7, 5), description="Tiền điện tháng 6", type=TxType.chi, amount=-3_000_000))
        session.add(Transaction(user_id=1, tx_date=date_cls(2025, 8, 10), description="Tiền điện tháng 7", type=TxType.chi, amount=-650_000))
        await session.commit()

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)  # frozen "today" = 2025-08-22

    r = await client.post("/api/v1/chat", json={"message": "tháng này chi tiêu nào lớn nhất"})
    assert r.status_code == 200
    body = r.json()
    compare = body["top_expense_compare"]
    assert compare is not None
    assert compare["current"]["description"] == "Tiền điện tháng 7"
    assert compare["previous"] is None
    assert compare["pct_change"] is None


@pytest.mark.asyncio
async def test_chat_keeps_single_bold_header_alongside_widget(client, monkeypatch):
    """One standalone bold-header line is not the repeated-breakdown shape (needs 2+) —
    a single legitimate bolded callout next to a widget must not be truncated."""
    from src.api import routes as routes_module

    class _FakeAgentSingleBoldLine:
        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    ToolMessage(
                        content="GD1 | 2025-08-15 | Đổ xăng | Di chuyển | -75,000đ",
                        name="get_transactions",
                        tool_call_id="call_tx_1",
                        artifact={"transactions": [{
                            "code": "GD1", "tx_date": "2025-08-15", "description": "Đổ xăng",
                            "category_name": "Di chuyển", "type": "chi", "amount": -75000,
                        }]},
                    ),
                    AIMessage(content="Đây là các giao dịch của bạn.\n\n**Lưu ý**\nĐã lọc đúng theo khoảng ngày bạn hỏi."),
                ]
            }

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgentSingleBoldLine())
    monkeypatch.setattr(routes_module, "datetime", _FrozenDatetime)

    r = await client.post("/api/v1/chat", json={"message": "từ ngày 1 đến 15 chi tiêu gì"})
    assert r.status_code == 200
    assert r.json()["response"] == "Đây là các giao dịch của bạn.\n\n**Lưu ý**\nĐã lọc đúng theo khoảng ngày bạn hỏi."


@pytest.mark.asyncio
async def test_chat_surfaces_transaction_detail(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeTransactionDetailAgent())

    r = await client.post("/api/v1/chat", json={"message": "Xem chi tiết giao dịch GD7"})
    assert r.status_code == 200
    detail = r.json()["transaction_detail"]
    assert detail["code"] == "GD7"
    assert detail["description"] == "Ăn trưa"
    assert detail["amount"] == -65000
    assert detail["status"] == "hoan_thanh"


@pytest.mark.asyncio
async def test_chat_no_chart_data_by_default(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 200
    assert r.json()["chart_data"] is None


@pytest.mark.asyncio
async def test_chat_surfaces_dashboard_data(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeDashboardAgent())

    r = await client.post("/api/v1/chat", json={"message": "Tình hình tài chính tháng này thế nào?"})
    assert r.status_code == 200
    dashboard = r.json()["dashboard_data"]
    assert dashboard["period"] == "2025-07"
    assert dashboard["balance"] == 6_500_000
    assert dashboard["top_category"] == {"name": "Ăn uống", "amount": 3_000_000}
    assert dashboard["budget"] == {"total": 4, "over_limit": 1}
    assert dashboard["goals"] == {"count": 2, "total_saved": 5_000_000, "total_target": 20_000_000}


@pytest.mark.asyncio
async def test_chat_no_dashboard_data_by_default(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 200
    assert r.json()["dashboard_data"] is None


class _FakeChartAndDashboardAgent:
    """Simulates an ambiguous turn (e.g. ‘so sánh’) where the ReAct loop calls BOTH
    request_chart and request_dashboard_summary before answering — this used to reach
    the frontend as two stacked widgets in the same bubble, looking like a rendering
    bug ("2 kết quả cùng lúc"). Only the higher-priority one (chart_data) should
    survive."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="Đã hiển thị biểu đồ chi tiêu theo danh mục tháng 2025-07.",
                    name="request_chart",
                    tool_call_id="call_chart_1",
                    artifact={
                        "chart_type": "pie",
                        "title": "Chi tiêu theo danh mục — 2025-07",
                        "data": [{"label": "Ăn uống", "value": 260000, "color": "#f59e0b"}],
                    },
                ),
                ToolMessage(
                    content="Đã hiển thị tổng quan tài chính tháng 2025-07.",
                    name="request_dashboard_summary",
                    tool_call_id="call_dash_1",
                    artifact={
                        "period": "2025-07",
                        "income": 15_000_000,
                        "expense": 8_500_000,
                        "balance": 6_500_000,
                        "savings_rate": 43.3,
                        "top_category": {"name": "Ăn uống", "amount": 3_000_000},
                        "budget": {"total": 4, "over_limit": 1},
                        "goals": {"count": 2, "total_saved": 5_000_000, "total_target": 20_000_000},
                    },
                ),
                AIMessage(content="So sánh xong rồi nhé."),
            ]
        }


@pytest.mark.asyncio
async def test_chat_keeps_only_one_widget_when_agent_calls_two_viz_tools(client, monkeypatch):
    """Regression test for the "in đúp/chồng chéo 2 kết quả cùng lúc" UI bug: when one
    turn produces more than one visualization artifact, the response must only carry
    the highest-priority widget so the frontend never stacks two result cards."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeChartAndDashboardAgent())

    r = await client.post("/api/v1/chat", json={"message": "So sánh chi tiêu tháng này với tháng trước"})
    assert r.status_code == 200
    body = r.json()
    assert body["chart_data"] is not None
    assert body["dashboard_data"] is None


@pytest.mark.asyncio
async def test_chat_surfaces_budget_card_and_suggested_replies(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeBudgetCardAgent())

    r = await client.post("/api/v1/chat", json={"message": "Ngân sách ăn uống thế nào?"})
    assert r.status_code == 200
    body = r.json()
    assert body["budget_card"] == {
        "category": "Ăn uống",
        "icon": "🍔",
        "color": "#f59e0b",
        "period": "2025-07",
        "spent": 0,
        "limit": 2_000_000,
        "remaining": 2_000_000,
        "days_left": 21,
    }
    assert body["suggested_replies"] == ["Nhắc khi gần hết ngân sách", "Thêm ngân sách mục khác"]


@pytest.mark.asyncio
async def test_chat_surfaces_budget_card_when_agent_applies_budget_directly(client, monkeypatch):
    """create_or_update_budget applies immediately (no HITL) — the chat response must
    still surface a budget_card the same way request_budget_card (read-only) does, and
    must NOT surface a proposal_id (there's nothing pending to approve)."""
    from src.api import routes as routes_module

    class _FakeApplyBudgetAgent:
        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    ToolMessage(
                        content="Đã cập nhật ngân sách Ăn uống tháng 2025-07 từ Không giới hạn thành 2,000,000đ.",
                        name="create_or_update_budget",
                        tool_call_id="call_budget_apply_1",
                        artifact={
                            "category": "Ăn uống", "icon": "🍔", "color": "#f59e0b", "period": "2025-07",
                            "spent": 0, "limit": 2_000_000, "remaining": 2_000_000, "days_left": 21,
                        },
                    ),
                    AIMessage(content="Đã áp dụng ngân sách Ăn uống 2.000.000đ cho tháng 7."),
                ]
            }

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeApplyBudgetAgent())

    r = await client.post("/api/v1/chat", json={"message": "Đặt ngân sách ăn uống 2 triệu tháng 7"})
    assert r.status_code == 200
    body = r.json()
    assert body["budget_card"]["category"] == "Ăn uống"
    assert body["budget_card"]["limit"] == 2_000_000
    assert body["proposal_ids"] == []


@pytest.mark.asyncio
async def test_chat_falls_back_to_parsing_prose_suggestions(client, monkeypatch):
    """Small/fast models don't always call suggest_replies even when told to — they
    sometimes just write the suggestions out as a bullet list instead. The API should
    still surface real clickable chips in that case, not leave the frontend with an
    empty suggested_replies and dead bullet text."""
    from src.api import routes as routes_module

    reply = (
        "Đây là tổng quan chi tiêu của bạn tháng này.\n\n"
        "*Gợi ý:*\n"
        "-   Kiểm tra ngân sách ăn uống\n"
        "-   Dự báo chi tiêu tháng này\n"
        "-   Ghi thêm giao dịch chi tiêu\n"
    )
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply=reply))

    r = await client.post("/api/v1/chat", json={"message": "Tổng quan chi tiêu"})
    assert r.status_code == 200
    body = r.json()
    assert body["suggested_replies"] == [
        "Kiểm tra ngân sách ăn uống",
        "Dự báo chi tiêu tháng này",
        "Ghi thêm giao dịch chi tiêu",
    ]
    assert "Gợi ý" not in body["response"]
    assert body["response"].strip() == "Đây là tổng quan chi tiêu của bạn tháng này."


@pytest.mark.asyncio
async def test_chat_falls_back_to_headerless_trailing_bullets(client, monkeypatch):
    """The model doesn't consistently use a 'Gợi ý:' header before the bullet list
    either — a bare trailing bullet list after a blank line should still be parsed."""
    from src.api import routes as routes_module

    reply = (
        "Bạn có muốn xem tổng quan tài chính hoặc thẻ ngân sách tổng để nắm rõ hơn "
        "tình hình hiện tại không?\n\n"
        "* Xem tổng quan tài chính\n"
        "* Xem thẻ ngân sách tổng\n"
        "* Thêm giao dịch mới"
    )
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply=reply))

    r = await client.post("/api/v1/chat", json={"message": "Cập nhật ngân sách"})
    assert r.status_code == 200
    body = r.json()
    assert body["suggested_replies"] == ["Xem tổng quan tài chính", "Xem thẻ ngân sách tổng", "Thêm giao dịch mới"]
    assert body["response"].strip() == "Bạn có muốn xem tổng quan tài chính hoặc thẻ ngân sách tổng để nắm rõ hơn tình hình hiện tại không?"


@pytest.mark.asyncio
async def test_chat_does_not_strip_long_informational_bullets(client, monkeypatch):
    """A genuine informational bullet list (long, detailed lines) must NOT be
    mistaken for suggestion chips and stripped out of the answer."""
    from src.api import routes as routes_module

    reply = (
        "Quy tắc 50/30/20 là một khung phân bổ thu nhập sau thuế rất hiệu quả:\n\n"
        "*   **50% cho Nhu cầu thiết yếu:** Các khoản bắt buộc như tiền nhà, điện nước, "
        "ăn uống cơ bản, đi lại, bảo hiểm, nợ tối thiểu.\n"
        "*   **30% cho Mong muốn cá nhân:** Giải trí, ăn ngoài, mua sắm không thiết yếu, "
        "du lịch, sở thích.\n"
    )
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply=reply))

    r = await client.post("/api/v1/chat", json={"message": "Quy tắc 50/30/20 là gì?"})
    assert r.status_code == 200
    body = r.json()
    assert body["suggested_replies"] == []
    assert body["response"] == reply


@pytest.mark.asyncio
async def test_chat_strips_generic_closing_question_after_rag_tool(client, monkeypatch):
    """gpt-4o-mini reliably ends a search_knowledge/research_web answer with a generic
    'want to know more?' question instead of calling suggest_replies, despite the
    prompt explicitly forbidding this pattern — strip the dead-end question rather than
    leave text the user can't act on, without fabricating a fake suggestion chip."""
    from src.api import routes as routes_module

    class _FakeRagAgentWithGenericQuestion:
        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    ToolMessage(
                        content="[Nguồn: Quy tắc 50/30/20]\n...",
                        name="search_knowledge",
                        tool_call_id="call_kb_1",
                        artifact={"citations": [{"title": "Quy tắc 50/30/20", "url": "", "cited_text": None, "source_tier": "internal"}]},
                    ),
                    AIMessage(
                        content="Quy tắc 50/30/20 chia thu nhập thành 3 phần.\n\n"
                        "Bạn có muốn tìm hiểu thêm về cách lập ngân sách không?"
                    ),
                ]
            }

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeRagAgentWithGenericQuestion())

    r = await client.post("/api/v1/chat", json={"message": "Quy tắc 50/30/20 là gì?"})
    assert r.status_code == 200
    body = r.json()
    assert body["response"] == "Quy tắc 50/30/20 chia thu nhập thành 3 phần."
    assert body["suggested_replies"] == []  # never fabricated — just stripped


@pytest.mark.asyncio
async def test_chat_keeps_closing_question_without_rag_tool(client, monkeypatch):
    """The strip is scoped to RAG/web-tool turns only — a plain conversational reply
    with a trailing question (e.g. a real clarifying question) must survive untouched."""
    from src.api import routes as routes_module

    reply = "Mình đã ghi nhận rồi. Bạn có muốn xem lại giao dịch vừa thêm không?"
    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply=reply))

    r = await client.post("/api/v1/chat", json={"message": "Ghi 50k ăn trưa"})
    assert r.status_code == 200
    assert r.json()["response"] == reply


@pytest.mark.asyncio
async def test_chat_real_tool_call_suggestions_take_priority_over_prose(client, monkeypatch):
    """If suggest_replies really was called, that structured result wins even if the
    model's own text also happens to contain something bullet-shaped."""
    from src.api import routes as routes_module

    class _FakeAgentWithBoth:
        async def ainvoke(self, payload, config=None):
            return {
                "messages": [
                    *payload["messages"],
                    AIMessage(
                        content="Đây là câu trả lời.\n\n*Gợi ý:*\n- Câu này không nên xuất hiện",
                        tool_calls=[
                            {
                                "name": "suggest_replies",
                                "args": {"suggestions": ["Gợi ý thật"]},
                                "id": "call_1",
                                "type": "tool_call",
                            }
                        ],
                    ),
                ]
            }

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgentWithBoth())

    r = await client.post("/api/v1/chat", json={"message": "Test"})
    assert r.status_code == 200
    body = r.json()
    assert body["suggested_replies"] == ["Gợi ý thật"]
    # The model's own duplicate prose bullets get stripped since real chips exist now.
    assert "Gợi ý" not in body["response"]
    assert body["response"].strip() == "Đây là câu trả lời."


@pytest.mark.asyncio
async def test_chat_no_budget_card_by_default(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))

    r = await client.post("/api/v1/chat", json={"message": "Ăn trưa 50k"})
    assert r.status_code == 200
    body = r.json()
    assert body["budget_card"] is None


@pytest.mark.asyncio
async def test_chat_first_turn_generic_greeting_gets_starter_suggestions(client, monkeypatch):
    """Regression test for a real observed bug: a session's very first message being a
    plain greeting ("hi"/"Xin chào") got back only a bare text reply with nothing
    clickable — the system prompt explicitly tells the model to skip `suggest_replies`
    for a generic greeting, so a first-time user landed on a dead end with no idea what
    to ask next. The first turn in a session (no prior history) that resolves to a
    smalltalk reply with no widget/proposal/pending question must get the same starter
    questions the empty-chat GreetingCard already offers before any message is sent."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="Chào bạn! Bạn có câu hỏi gì về tài chính cá nhân của mình không?"))

    r = await client.post("/api/v1/chat", json={"message": "hi"})
    assert r.status_code == 200
    body = r.json()
    assert body["suggested_replies"] == [
        "Tháng này tôi đã chi bao nhiêu?",
        "So sánh thu chi tháng này",
        "Mẹo tiết kiệm cho tôi",
        "Tôi có giao dịch bất thường không?",
    ]


@pytest.mark.asyncio
async def test_chat_second_turn_generic_reply_gets_no_starter_suggestions(client, monkeypatch):
    """The starter-suggestion backstop is scoped to the session's very FIRST turn only
    — a later smalltalk-shaped reply (e.g. "cảm ơn" -> "Không có gì!") must not keep
    re-injecting the same starters turn after turn."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="OK"))
    await client.post("/api/v1/chat", json={"message": "hi"})

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent(reply="Không có gì!"))
    r = await client.post("/api/v1/chat", json={"message": "cảm ơn"})
    assert r.status_code == 200
    assert r.json()["suggested_replies"] == []


@pytest.mark.asyncio
async def test_chat_surfaces_local_knowledge_citations(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeKnowledgeAgent())

    r = await client.post("/api/v1/chat", json={"message": "Quỹ dự phòng nên để bao nhiêu?"})

    assert r.status_code == 200
    assert r.json()["citations"] == [
        {"title": "Quỹ dự phòng khẩn cấp", "url": "", "cited_text": None, "source_tier": "internal"}
    ]


@pytest.mark.asyncio
async def test_chat_surfaces_web_citations(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeWebResearchAgent())

    r = await client.post("/api/v1/chat", json={"message": "Lai suat hien nay nhu the nao?"})

    assert r.status_code == 200
    assert r.json()["citations"] == [
        {
            "title": "State Bank",
            "url": "https://www.sbv.gov.vn/example",
            "cited_text": "Interest-rate information",
            "source_tier": "official",
        }
    ]


def test_maybe_goal_deadline_date_request():
    from src.api.routes import _maybe_goal_deadline_date_request

    # Positive: model asked the deadline as a plain-text question instead of calling
    # request_user_input — the exact regression confirmed live against gpt-4o-mini.
    positive_texts = [
        "Bạn muốn hoàn thành mục tiêu này vào ngày nào?",
        "Bạn có muốn cho biết hạn hoàn thành cụ thể cho mục tiêu này không?",
        "Bạn muốn để dành 3 triệu cho mục tiêu mua laptop mới. Bạn có muốn đặt một hạn "
        "hoàn thành cho mục tiêu này không? Nếu có, hãy cho mình biết ngày bạn dự định "
        "hoàn thành!",
    ]
    for text in positive_texts:
        result = _maybe_goal_deadline_date_request(text, tool_trace=[])
        assert result is not None, text
        assert result.input_type == "date"

    # Negative: a tool actually ran this turn (e.g. propose_create_goal or
    # request_user_input already handled it for real) — never override a real tool call.
    assert _maybe_goal_deadline_date_request(
        "Bạn muốn hoàn thành mục tiêu này vào ngày nào?", tool_trace=["propose_create_goal: ..."]
    ) is None

    # Negative: purely informational answer about how goals work in general — mentions
    # the same words in an earlier descriptive sentence, but the actual closing question
    # doesn't ask about a date (confirmed live false-positive before per-sentence scoping).
    assert _maybe_goal_deadline_date_request(
        "Mục tiêu tiết kiệm trong app cho phép bạn đặt ra các khoản tiền cần tiết kiệm. "
        "Bạn có thể xác định số tiền cần tiết kiệm và hạn hoàn thành cho mỗi mục tiêu. "
        "Bạn có muốn tạo một mục tiêu tiết kiệm mới không?",
        tool_trace=[],
    ) is None

    # Negative: goal-completed congratulation, not a deadline question.
    assert _maybe_goal_deadline_date_request(
        "Chúc mừng bạn đã hoàn thành mục tiêu trước hạn! Bạn có muốn đặt mục tiêu mới không?",
        tool_trace=[],
    ) is None

    # Negative: no question mark at all.
    assert _maybe_goal_deadline_date_request(
        "Mục tiêu này đã có hạn hoàn thành rồi.", tool_trace=[]
    ) is None


def test_strip_inline_citation_links():
    from src.api.routes import _strip_inline_citation_links

    text = (
        "Lãi suất VietinBank kỳ hạn 12 tháng là 4,70%/năm. "
        "([thebank.vn](https://www.thebank.vn/gui-tiet-kiem?utm_source=openai))"
    )
    assert _strip_inline_citation_links(text, has_citations=True) == "Lãi suất VietinBank kỳ hạn 12 tháng là 4,70%/năm."
    # a bare (non-parenthesized) markdown link keeps its own label text
    assert _strip_inline_citation_links("Xem [24hmoney](https://24hmoney.vn) để biết thêm.", True) == "Xem 24hmoney để biết thêm."
    # no citations this turn -> left alone, even if it happens to contain a link
    assert _strip_inline_citation_links("Xem [24hmoney](https://24hmoney.vn) để biết thêm.", False) == \
        "Xem [24hmoney](https://24hmoney.vn) để biết thêm."


class _FakeWebResearchAgentWithInlineLink:
    """Same as _FakeWebResearchAgent, but the model itself also (incorrectly) wrote the
    citation inline into its own answer text — the prompt says never to do this since
    the sidebar already shows sources, but the model doesn't reliably comply."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="Grounded web evidence is available.",
                    name="research_web",
                    tool_call_id="call_web_1",
                    artifact={
                        "citations": [
                            {"title": "State Bank", "url": "https://www.sbv.gov.vn/example", "cited_text": None, "source_tier": "official"}
                        ],
                    },
                ),
                AIMessage(
                    content=(
                        "Lãi suất hiện nay khoảng 4,7%/năm. "
                        "([sbv.gov.vn](https://www.sbv.gov.vn/example?utm_source=openai))"
                    )
                ),
            ]
        }


@pytest.mark.asyncio
async def test_chat_strips_inline_citation_link_from_response_when_citations_exist(client, monkeypatch):
    """Regression test: the model wrote the source link inline into its own answer text
    despite the prompt forbidding it — the response text must not carry that noise, even
    though the same source correctly still shows up in the structured citations field."""
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeWebResearchAgentWithInlineLink())

    r = await client.post("/api/v1/chat", json={"message": "Lãi suất hiện nay thế nào?"})
    assert r.status_code == 200
    body = r.json()
    assert body["response"] == "Lãi suất hiện nay khoảng 4,7%/năm."
    assert body["citations"][0]["url"] == "https://www.sbv.gov.vn/example"


@pytest.mark.asyncio
async def test_chat_persists_proposal_id_on_ai_message(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeProposalAgent())

    r = await client.post("/api/v1/chat", json={"message": "Đặt ngân sách ăn uống 1 triệu"})
    assert r.status_code == 200
    assert r.json()["proposal_ids"] == [7]

    r = await client.get("/api/v1/chat/history")
    history = r.json()
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[0]["proposals"] == []
    assert history[1]["role"] == "ai"
    assert [p["id"] for p in history[1]["proposals"]] == [7]


class _FakeMultiProposalAgent:
    """Simulates a turn where the user described several expenses at once ("60k xăng,
    30k trà chanh, 3k gửi xe") — the agent calls propose_create_transaction once per
    expense, creating several pending proposals in the same turn. Real bug this
    reproduces: chat_messages.proposal_id used to be a single FK, so only the FIRST
    proposal (#7) ever got a "Xem đề xuất" button — #8 and #9 were created successfully
    but stuck pending forever with no way to act on them from the chat UI."""

    async def ainvoke(self, payload, config=None):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(content="Đã tạo đề xuất #7 chờ phê duyệt.", name="propose_create_transaction", tool_call_id="1"),
                ToolMessage(content="Đã tạo đề xuất #8 chờ phê duyệt.", name="propose_create_transaction", tool_call_id="2"),
                ToolMessage(content="Đã tạo đề xuất #9 chờ phê duyệt.", name="propose_create_transaction", tool_call_id="3"),
                AIMessage(content="Mình đã tạo 3 đề xuất ghi nhận giao dịch cho bạn: #7, #8, #9."),
            ]
        }


@pytest.mark.asyncio
async def test_chat_persists_every_proposal_from_a_multi_expense_turn(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeMultiProposalAgent())

    r = await client.post(
        "/api/v1/chat", json={"message": "Hôm nay tôi đã tiêu 60k tiền xăng, 30k tiền trà chanh, 3k tiền gửi xe"}
    )
    assert r.status_code == 200
    assert r.json()["proposal_ids"] == [7, 8, 9]

    r = await client.get("/api/v1/chat/history")
    history = r.json()
    ai_message = history[1]
    assert ai_message["role"] == "ai"
    assert [p["id"] for p in ai_message["proposals"]] == [7, 8, 9]


@pytest.mark.asyncio
async def test_chat_session_messages_reflect_current_proposal_approval(client_with_db):
    """Reproduces the user-reported bug: approving a proposal and then reloading chat
    history must show it as approved — not the stale "still pending" look a message's
    own frozen `content` text (with no approval state attached) used to produce."""
    from src.db.models import ActionSource, ApprovalStatus, AuditLog, ChatMessage, ChatRole, ChatSession

    client, session_factory = client_with_db
    async with session_factory() as session:
        chat_session = ChatSession(user_id=1)
        session.add(chat_session)
        await session.flush()

        proposal = AuditLog(
            user_id=1,
            action="Đề xuất tạo mục tiêu",
            source=ActionSource.ai_agent,
            approval=ApprovalStatus.pending,
            action_payload='{"type": "create_goal", "name": "Mua xe", "target_amount": 30000000}',
        )
        session.add(proposal)
        await session.flush()

        session.add(
            ChatMessage(
                user_id=1, session_id=chat_session.id, role=ChatRole.ai,
                content="Đã tạo đề xuất, vui lòng phê duyệt.", proposal_ids_json=f"[{proposal.id}]",
            )
        )
        await session.commit()
        session_id, proposal_id = chat_session.id, proposal.id

    r = await client.get(f"/api/v1/chat/sessions/{session_id}/messages")
    assert r.json()[0]["proposals"] == [{"id": proposal_id, "approval": "pending", "result_transaction_id": None}]

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    r = await client.get(f"/api/v1/chat/sessions/{session_id}/messages")
    # create_goal, not create_transaction — no transaction is ever created for it.
    assert r.json()[0]["proposals"] == [{"id": proposal_id, "approval": "approved", "result_transaction_id": None}]


@pytest.mark.asyncio
async def test_chat_session_messages_expose_result_transaction_id_after_approval(client_with_db):
    """The "Xem giao dịch" link (frontend) needs the real created Transaction's id to
    survive a reload of chat history, not just the live approve response."""
    from sqlalchemy import select

    from src.db.models import ActionSource, ApprovalStatus, AuditLog, ChatMessage, ChatRole, ChatSession, Transaction

    client, session_factory = client_with_db
    async with session_factory() as session:
        chat_session = ChatSession(user_id=1)
        session.add(chat_session)
        await session.flush()

        proposal = AuditLog(
            user_id=1,
            action="Ghi nhận giao dịch",
            source=ActionSource.ai_agent,
            approval=ApprovalStatus.pending,
            action_payload=(
                '{"type": "create_transaction", "tx_date": "2025-08-05", "description": "Ăn trưa", '
                '"tx_type": "chi", "amount": 50000, "category_id": 1, "note": null}'
            ),
        )
        session.add(proposal)
        await session.flush()

        session.add(
            ChatMessage(
                user_id=1, session_id=chat_session.id, role=ChatRole.ai,
                content="Đã tạo đề xuất, vui lòng phê duyệt.", proposal_ids_json=f"[{proposal.id}]",
            )
        )
        await session.commit()
        session_id, proposal_id = chat_session.id, proposal.id

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:
        tx_id = (await session.execute(select(Transaction))).scalar_one().id

    r = await client.get(f"/api/v1/chat/sessions/{session_id}/messages")
    assert r.json()[0]["proposals"] == [
        {"id": proposal_id, "approval": "approved", "result_transaction_id": tx_id}
    ]
