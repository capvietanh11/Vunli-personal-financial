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

    # the second call's agent input must include the first turn's user+ai messages as
    # context — index 0 is the fresh today's-date SystemMessage, checked separately below
    assert [m.content for m in fake.received_messages[1:]] == ["Câu hỏi 1", "OK", "Câu hỏi 2"]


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
    assert [m.content for m in fake.received_messages[1:]] == ["Câu 2", "OK", "Câu 3"]


@pytest.mark.asyncio
async def test_chat_injects_todays_date_as_system_message(client, monkeypatch):
    from datetime import date

    from langchain_core.messages import SystemMessage

    from src.api import routes as routes_module

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: fake)

    await client.post("/api/v1/chat", json={"message": "Hôm nay tôi chi bao nhiêu?"})

    assert isinstance(fake.received_messages[0], SystemMessage)
    assert date.today().isoformat() in fake.received_messages[0].content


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
