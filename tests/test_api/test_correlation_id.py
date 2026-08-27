import pytest
from sqlalchemy import select

from src.db.models import AgentLog


@pytest.mark.asyncio
async def test_response_includes_generated_request_id(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.headers.get("x-request-id")
    assert len(r.headers["x-request-id"]) > 0


@pytest.mark.asyncio
async def test_reuses_incoming_request_id_header(client):
    r = await client.get("/health", headers={"X-Request-ID": "my-fixed-trace-id"})
    assert r.headers["x-request-id"] == "my-fixed-trace-id"


@pytest.mark.asyncio
async def test_different_requests_get_different_request_ids(client):
    r1 = await client.get("/health")
    r2 = await client.get("/health")
    assert r1.headers["x-request-id"] != r2.headers["x-request-id"]


@pytest.mark.asyncio
async def test_chat_agent_log_stores_the_requests_correlation_id(client_with_db, monkeypatch):
    client, session_factory = client_with_db
    from langchain_core.messages import AIMessage

    from src.api import routes as routes_module

    class _FakeAgent:
        async def ainvoke(self, payload, config=None):
            return {"messages": [*payload["messages"], AIMessage(content="OK")]}

    monkeypatch.setattr(routes_module, "get_agent", lambda uid, use_fallback=False, tool_mode="full": _FakeAgent())

    r = await client.post(
        "/api/v1/chat", json={"message": "hi"}, headers={"X-Request-ID": "trace-abc-123"}
    )
    assert r.status_code == 200
    assert r.headers["x-request-id"] == "trace-abc-123"

    async with session_factory() as session:
        log = (await session.scalars(select(AgentLog))).one()
        assert log.request_id == "trace-abc-123"
