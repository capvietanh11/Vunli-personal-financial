import pytest
from langchain_core.messages import AIMessage, ToolMessage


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
    # test DB is reachable, so the live check should report it as such — not a hardcoded string
    assert data["database_status"] == "online"
    assert data["ai_model_status"] in {"online", "missing_api_key"}


@pytest.mark.asyncio
async def test_chat_empty_message(client):
    response = await client.post("/api/v1/chat", json={"message": ""})
    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_chat_enabled_by_default(client, monkeypatch):
    """A missing system_settings row must fail open — chat works normally when no
    admin has ever touched the kill switch."""
    from src.api import routes as routes_module

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: fake)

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
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: fake)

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
async def test_chat_feeds_stored_memory_into_agent(client_with_db, monkeypatch):
    from src.api import routes as routes_module
    from src.db.models import UserMemory

    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(UserMemory(user_id=1, content="Ăn chay"))
        session.add(UserMemory(user_id=1, content="Làm freelance, thu nhập không đều"))
        await session.commit()

    fake = _FakeAgent(reply="OK")
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: fake)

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
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: fake)

    await client.post("/api/v1/chat", json={"message": "Xin chào"})

    assert not any(getattr(m, "type", None) == "system" for m in fake.received_messages)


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
    assert chart["data"] == [{"label": "Ăn uống", "value": 260000, "income": None, "expense": None, "target": None, "color": "#f59e0b"}]


@pytest.mark.asyncio
async def test_chat_surfaces_transaction_list(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeTransactionListAgent())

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
        }
    ]
    assert body["transaction_detail"] is None


@pytest.mark.asyncio
async def test_chat_surfaces_transaction_detail(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeTransactionDetailAgent())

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
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeAgent(reply=reply))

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
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeAgent(reply=reply))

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
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeAgent(reply=reply))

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

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeRagAgentWithGenericQuestion())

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
    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeAgent(reply=reply))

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

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeAgentWithBoth())

    r = await client.post("/api/v1/chat", json={"message": "Test"})
    assert r.status_code == 200
    body = r.json()
    assert body["suggested_replies"] == ["Gợi ý thật"]
    # The model's own duplicate prose bullets get stripped since real chips exist now.
    assert "Gợi ý" not in body["response"]
    assert body["response"].strip() == "Đây là câu trả lời."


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
async def test_chat_surfaces_local_knowledge_citations(client, monkeypatch):
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid: _FakeKnowledgeAgent())

    r = await client.post("/api/v1/chat", json={"message": "Quỹ dự phòng nên để bao nhiêu?"})

    assert r.status_code == 200
    assert r.json()["citations"] == [
        {"title": "Quỹ dự phòng khẩn cấp", "url": "", "cited_text": None, "source_tier": "internal"}
    ]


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
