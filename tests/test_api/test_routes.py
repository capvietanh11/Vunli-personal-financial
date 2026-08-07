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
