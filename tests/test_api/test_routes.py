import pytest
from langchain_core.messages import AIMessage, ToolMessage


class _FakeAgent:
    """Stands in for the real LangGraph agent so chat tests don't hit Gemini.
    Records exactly what message list it was invoked with, so tests can assert
    prior conversation turns are actually being fed back as context."""

    def __init__(self, reply: str = "OK"):
        self.reply = reply
        self.received_messages = None

    async def ainvoke(self, payload):
        self.received_messages = payload["messages"]
        return {"messages": [*payload["messages"], AIMessage(content=self.reply)]}


class _FakeUserInputRequestAgent:
    """Simulates a turn where the agent called request_user_input — the frontend
    should get the args straight from the tool_call, not the reply text."""

    async def ainvoke(self, payload):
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
    """Simulates a turn where the agent called request_chart — the frontend should
    get the real numbers from the ToolMessage's artifact (computed server-side from
    the DB), never anything the model said in its reply text."""

    async def ainvoke(self, payload):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(
                    content="Đã hiển thị biểu đồ chi tiêu theo danh mục tháng 2025-07.",
                    name="request_chart",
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


class _FakeDashboardAgent:
    """Simulates a turn where the agent called request_dashboard_summary — the frontend
    should get the real numbers from the ToolMessage's artifact, never anything the
    model said in its reply text."""

    async def ainvoke(self, payload):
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

    async def ainvoke(self, payload):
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


class _FakeWebResearchAgent:
    """Returns the web tool artifact so the API must expose structured citations."""

    async def ainvoke(self, payload):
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

    async def ainvoke(self, payload):
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(content="Đã tạo đề xuất #7 chờ phê duyệt.", name="propose_budget_update", tool_call_id="1"),
                AIMessage(content="Tôi đã tạo đề xuất #7, vui lòng phê duyệt trong khung chat."),
            ]
        }


@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


@pytest.mark.asyncio
async def test_chat_empty_message(client):
    response = await client.post("/api/v1/chat", json={"message": ""})
    assert response.status_code == 422  # Validation error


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
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: fake)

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


@pytest.mark.asyncio
async def test_chat_feeds_prior_history_back_into_agent(client, monkeypatch):
    from src.api import routes as routes_module

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: fake)

    await client.post("/api/v1/chat", json={"message": "Câu hỏi 1"})
    await client.post("/api/v1/chat", json={"message": "Câu hỏi 2"})

    # the second call's agent input must include the first turn's user+ai messages as context
    assert [m.content for m in fake.received_messages] == ["Câu hỏi 1", "OK", "Câu hỏi 2"]


@pytest.mark.asyncio
async def test_chat_history_capped_at_max_messages(client, monkeypatch):
    from src.api import routes as routes_module

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: fake)
    monkeypatch.setattr(routes_module, "MAX_HISTORY_MESSAGES", 2)

    await client.post("/api/v1/chat", json={"message": "Câu 1"})
    await client.post("/api/v1/chat", json={"message": "Câu 2"})
    await client.post("/api/v1/chat", json={"message": "Câu 3"})

    # only the most recent 2 stored messages (from turn 2) should be fed back as context
    assert [m.content for m in fake.received_messages] == ["Câu 2", "OK", "Câu 3"]


@pytest.mark.asyncio
async def test_clear_chat_history(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeAgent())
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
async def test_chat_surfaces_user_input_request(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeUserInputRequestAgent())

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

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeAgent(reply="OK"))

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 200
    assert r.json()["user_input_request"] is None


@pytest.mark.asyncio
async def test_chat_surfaces_choice_input_request_with_options(client, monkeypatch):
    from src.api import routes as routes_module

    class _FakeChoiceAgent:
        async def ainvoke(self, payload):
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

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeChoiceAgent())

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

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeChartAgent())

    r = await client.post("/api/v1/chat", json={"message": "Vẽ biểu đồ chi tiêu theo danh mục"})
    assert r.status_code == 200
    chart = r.json()["chart_data"]
    assert chart["chart_type"] == "pie"
    assert chart["data"] == [{"label": "Ăn uống", "value": 260000, "income": None, "expense": None, "color": "#f59e0b"}]


@pytest.mark.asyncio
async def test_chat_no_chart_data_by_default(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeAgent(reply="OK"))

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 200
    assert r.json()["chart_data"] is None


@pytest.mark.asyncio
async def test_chat_surfaces_dashboard_data(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeDashboardAgent())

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

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeAgent(reply="OK"))

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 200
    assert r.json()["dashboard_data"] is None


@pytest.mark.asyncio
async def test_chat_surfaces_budget_card_and_suggested_replies(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeBudgetCardAgent())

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
async def test_chat_no_budget_card_or_suggestions_by_default(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeAgent(reply="OK"))

    r = await client.post("/api/v1/chat", json={"message": "Xin chào"})
    assert r.status_code == 200
    body = r.json()
    assert body["budget_card"] is None
    assert body["suggested_replies"] == []


@pytest.mark.asyncio
async def test_chat_surfaces_web_citations(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeWebResearchAgent())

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


@pytest.mark.asyncio
async def test_chat_persists_proposal_id_on_ai_message(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeProposalAgent())

    r = await client.post("/api/v1/chat", json={"message": "Đặt ngân sách ăn uống 1 triệu"})
    assert r.status_code == 200
    assert r.json()["proposal_ids"] == [7]

    r = await client.get("/api/v1/chat/history")
    history = r.json()
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[0]["proposal_id"] is None
    assert history[1]["role"] == "ai"
    assert history[1]["proposal_id"] == 7
