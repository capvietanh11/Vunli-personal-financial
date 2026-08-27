from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from sqlalchemy import select

from src.db.models import AgentLog, AgentStatus, AgentToolCall


class _FakeAgent:
    async def ainvoke(self, payload, config=None):
        return {"messages": [*payload["messages"], AIMessage(content="OK")]}


class _FakeAgentWithToolCallAndUsage:
    """Simulates a turn that calls one tool (invoking the real callback tracker passed
    via config, the way LangGraph does) and reports token usage on the final reply."""

    async def ainvoke(self, payload, config=None):
        for callback in (config or {}).get("callbacks", []):
            run_id = uuid4()
            await callback.on_tool_start({"name": "get_spending_summary"}, "{}", run_id=run_id)
            await callback.on_tool_end("Tổng chi 100,000đ", run_id=run_id)
        return {
            "messages": [
                *payload["messages"],
                ToolMessage(content="Tổng chi 100,000đ", name="get_spending_summary", tool_call_id="1"),
                AIMessage(
                    content="Bạn đã chi 100,000đ.",
                    usage_metadata={"input_tokens": 120, "output_tokens": 40, "total_tokens": 160},
                ),
            ]
        }


class _FakeAgentFailsAfterOneToolCall:
    async def ainvoke(self, payload, config=None):
        for callback in (config or {}).get("callbacks", []):
            run_id = uuid4()
            await callback.on_tool_start({"name": "propose_create_transaction"}, "{}", run_id=run_id)
            await callback.on_tool_end("ok", run_id=run_id)
        raise RuntimeError("boom")


class _FakeAgentLoops:
    async def ainvoke(self, payload, config=None):
        raise GraphRecursionError("Recursion limit of 25 reached without hitting a stop condition.")


@pytest.mark.asyncio
async def test_chat_persists_tool_call_details_and_token_split(client_with_db, monkeypatch):
    client, session_factory = client_with_db
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgentWithToolCallAndUsage())

    r = await client.post("/api/v1/chat", json={"message": "Tôi chi bao nhiêu?"})
    assert r.status_code == 200

    async with session_factory() as session:
        log = (await session.scalars(select(AgentLog))).one()
        assert log.prompt_tokens == 120
        assert log.completion_tokens == 40
        assert log.tokens == 160
        assert log.cost_usd is not None  # gemini-3.1-flash-lite is in the pricing table

        tool_calls = (
            await session.scalars(select(AgentToolCall).where(AgentToolCall.agent_log_id == log.id))
        ).all()
        assert len(tool_calls) == 1
        assert tool_calls[0].tool_name == "get_spending_summary"
        assert tool_calls[0].success is True
        assert tool_calls[0].duration_ms >= 0


@pytest.mark.asyncio
async def test_chat_persists_partial_tool_trace_on_error(client_with_db, monkeypatch):
    client, session_factory = client_with_db
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgentFailsAfterOneToolCall())

    r = await client.post("/api/v1/chat", json={"message": "test"})
    assert r.status_code == 500

    async with session_factory() as session:
        log = (await session.scalars(select(AgentLog))).one()
        assert log.status == AgentStatus.error

        tool_calls = (
            await session.scalars(select(AgentToolCall).where(AgentToolCall.agent_log_id == log.id))
        ).all()
        assert len(tool_calls) == 1
        assert tool_calls[0].tool_name == "propose_create_transaction"
        assert tool_calls[0].success is True


@pytest.mark.asyncio
async def test_chat_classifies_graph_recursion_error_as_orchestration_loop(client_with_db, monkeypatch):
    """A LangGraph recursion-limit hit (the agent looping without reaching a stop
    condition) must be distinguishable from a generic/provider failure — this is what
    lets an admin tell "the agent is stuck in a loop" apart from "OpenAI is down"."""
    client, session_factory = client_with_db
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgentLoops())

    r = await client.post("/api/v1/chat", json={"message": "test"})
    assert r.status_code == 500

    async with session_factory() as session:
        log = (await session.scalars(select(AgentLog))).one()
        assert log.status == AgentStatus.error
        assert log.error_category == "orchestration_loop"


@pytest.mark.asyncio
async def test_set_message_feedback_up_then_cleared(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent())

    await client.post("/api/v1/chat", json={"message": "hi"})
    history = (await client.get("/api/v1/chat/history")).json()
    ai_message_id = next(m["id"] for m in history if m["role"] == "ai")

    r = await client.patch(f"/api/v1/chat/history/{ai_message_id}/feedback", json={"feedback": "up"})
    assert r.status_code == 200
    assert r.json()["feedback"] == "up"

    r = await client.patch(f"/api/v1/chat/history/{ai_message_id}/feedback", json={"feedback": None})
    assert r.status_code == 200
    assert r.json()["feedback"] is None


@pytest.mark.asyncio
async def test_set_message_feedback_rejects_user_message(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.api import routes as routes_module

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent())

    await client.post("/api/v1/chat", json={"message": "hi"})
    history = (await client.get("/api/v1/chat/history")).json()
    user_message_id = next(m["id"] for m in history if m["role"] == "user")

    r = await client.patch(f"/api/v1/chat/history/{user_message_id}/feedback", json={"feedback": "up"})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_set_message_feedback_404_for_missing_message(client_with_db):
    client, _ = client_with_db
    r = await client.patch("/api/v1/chat/history/999999/feedback", json={"feedback": "up"})
    assert r.status_code == 404
