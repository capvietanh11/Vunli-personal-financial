import pytest

from src.db.models import (
    ActionSource,
    AgentLog,
    AgentStatus,
    AgentToolCall,
    ApprovalStatus,
    AuditLog,
    ChatMessage,
    ChatRole,
)


@pytest.mark.asyncio
async def test_list_users(admin_client_with_db):
    client, _ = admin_client_with_db
    r = await client.get("/api/v1/admin/users")
    assert r.status_code == 200
    emails = {u["email"] for u in r.json()}
    assert emails == {"user@finmate.vn", "admin@finmate.vn"}


@pytest.mark.asyncio
async def test_non_admin_gets_403(client):
    r = await client.get("/api/v1/admin/users")
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_lock_and_unlock_user(admin_client_with_db):
    client, _ = admin_client_with_db
    r = await client.get("/api/v1/admin/users")
    target = next(u for u in r.json() if u["email"] == "user@finmate.vn")

    r = await client.patch(f"/api/v1/admin/users/{target['id']}/status", json={"status": "locked"})
    assert r.status_code == 200
    assert r.json()["status"] == "locked"

    r = await client.patch(f"/api/v1/admin/users/{target['id']}/status", json={"status": "active"})
    assert r.status_code == 200
    assert r.json()["status"] == "active"


@pytest.mark.asyncio
async def test_categories_tx_count(admin_client_with_db):
    client, _ = admin_client_with_db
    await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Bún bò", "type": "chi", "category_id": 1, "amount": -50000},
    )
    r = await client.get("/api/v1/admin/categories")
    assert r.status_code == 200
    cat = next(c for c in r.json() if c["id"] == 1)
    assert cat["tx_count"] == 1


@pytest.mark.asyncio
async def test_category_crud_and_duplicate_conflict(admin_client_with_db):
    client, _ = admin_client_with_db
    r = await client.post("/api/v1/admin/categories", json={"name": "Giáo dục", "icon": "📚", "color": "#000", "type": "chi"})
    assert r.status_code == 201
    new_id = r.json()["id"]
    assert r.json()["tx_count"] == 0

    r = await client.put(f"/api/v1/admin/categories/{new_id}", json={"name": "Học phí"})
    assert r.status_code == 200
    assert r.json()["name"] == "Học phí"

    r = await client.post("/api/v1/admin/categories", json={"name": "Ăn uống", "type": "chi"})
    assert r.status_code == 409

    r = await client.delete(f"/api/v1/admin/categories/{new_id}")
    assert r.status_code == 204
    r = await client.get("/api/v1/admin/categories")
    assert all(c["id"] != new_id for c in r.json())


@pytest.mark.asyncio
async def test_delete_category_nulls_out_transactions(admin_client_with_db):
    client, session_factory = admin_client_with_db
    tx = (await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Bún bò", "type": "chi", "category_id": 1, "amount": -50000},
    )).json()

    r = await client.delete("/api/v1/admin/categories/1")
    assert r.status_code == 204

    async with session_factory() as session:
        from src.db.models import Transaction
        refreshed = await session.get(Transaction, tx["id"])
        assert refreshed.category_id is None


@pytest.mark.asyncio
async def test_stats_shape_and_counts(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success, latency_ms=1200, tokens=500))
        session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.error, latency_ms=800))
        await session.commit()

    r = await client.get("/api/v1/admin/stats")
    assert r.status_code == 200
    body = r.json()
    assert body["total_agent_calls"] == 2
    assert body["tool_success_rate"] == 50.0
    assert body["error_rate"] == 50.0
    assert len(body["calls_by_day"]) == 7
    assert sum(d["calls"] for d in body["calls_by_day"]) == 2


@pytest.mark.asyncio
async def test_stats_reports_live_database_status(admin_client_with_db):
    client, _ = admin_client_with_db
    r = await client.get("/api/v1/admin/stats")
    assert r.status_code == 200
    body = r.json()
    # test DB is reachable (the request above already proved it), so status is real, not hardcoded
    assert body["database_status"] == "online"
    assert body["api_status"] == "online"
    assert body["ai_model_status"] in {"online", "missing_api_key"}


@pytest.mark.asyncio
async def test_stats_includes_cost_percentiles_and_feedback(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        session.add(
            AgentLog(
                user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success,
                latency_ms=1000, tokens=200, prompt_tokens=150, completion_tokens=50, cost_usd=0.001,
            )
        )
        session.add(
            AgentLog(
                user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success,
                latency_ms=2000, tokens=200, prompt_tokens=150, completion_tokens=50, cost_usd=0.002,
            )
        )
        session.add(ChatMessage(user_id=1, role=ChatRole.ai, content="reply 1", feedback="up"))
        session.add(ChatMessage(user_id=1, role=ChatRole.ai, content="reply 2", feedback="down"))
        session.add(ChatMessage(user_id=1, role=ChatRole.ai, content="reply 3"))  # unrated
        await session.commit()

    r = await client.get("/api/v1/admin/stats")
    assert r.status_code == 200
    body = r.json()

    assert body["latency_p50_ms"] is not None
    assert body["latency_p95_ms"] is not None
    assert body["cost_today_usd"] == pytest.approx(0.003, abs=1e-6)
    assert body["cost_total_usd"] == pytest.approx(0.003, abs=1e-6)
    assert body["feedback_up"] == 1
    assert body["feedback_down"] == 1
    assert body["feedback_rate"] == pytest.approx(66.7, abs=0.1)  # 2 rated / 3 AI messages
    day_with_cost = next(d for d in body["calls_by_day"] if d["cost_usd"] > 0)
    assert day_with_cost["cost_usd"] == pytest.approx(0.003, abs=1e-6)


@pytest.mark.asyncio
async def test_stats_cost_is_none_when_model_unpriced(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        session.add(
            AgentLog(
                user_id=1, request_type="chat", model="some-unpriced-model", status=AgentStatus.success,
                latency_ms=500, cost_usd=None,
            )
        )
        await session.commit()

    r = await client.get("/api/v1/admin/stats")
    body = r.json()
    assert body["cost_today_usd"] is None
    assert body["cost_total_usd"] is None


@pytest.mark.asyncio
async def test_tool_stats_aggregates_per_tool_reliability(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        log = AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success)
        session.add(log)
        await session.flush()
        session.add_all([
            AgentToolCall(agent_log_id=log.id, tool_name="get_spending_summary", duration_ms=100, success=True),
            AgentToolCall(agent_log_id=log.id, tool_name="get_spending_summary", duration_ms=300, success=True),
            AgentToolCall(agent_log_id=log.id, tool_name="propose_create_transaction", duration_ms=50, success=False, error_message="db error"),
        ])
        await session.commit()

    r = await client.get("/api/v1/admin/tool-stats")
    assert r.status_code == 200
    by_name = {t["tool_name"]: t for t in r.json()}

    assert by_name["get_spending_summary"]["call_count"] == 2
    assert by_name["get_spending_summary"]["success_rate"] == 100.0
    assert by_name["get_spending_summary"]["avg_duration_ms"] == 200.0

    assert by_name["propose_create_transaction"]["call_count"] == 1
    assert by_name["propose_create_transaction"]["success_rate"] == 0.0


@pytest.mark.asyncio
async def test_audit_logs_include_user_email_and_filter(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        session.add(AuditLog(user_id=1, action="Test action", source=ActionSource.ai_agent, approval=ApprovalStatus.pending, result="pending"))
        session.add(AuditLog(user_id=1, action="Other action", source=ActionSource.user, approval=ApprovalStatus.approved, result="success"))
        await session.commit()

    r = await client.get("/api/v1/admin/audit-logs")
    assert r.status_code == 200
    assert len(r.json()) == 2
    assert r.json()[0]["user_email"] == "user@finmate.vn"

    r = await client.get("/api/v1/admin/audit-logs", params={"approval": "pending"})
    assert len(r.json()) == 1


@pytest.mark.asyncio
async def test_demo_data_status_seed_reset_roundtrip(admin_client_with_db):
    client, _ = admin_client_with_db
    r = await client.post("/api/v1/admin/demo-data/seed")
    assert r.status_code == 200
    assert r.json()["already_seeded"] is False
    assert r.json()["transactions"] == 10

    r = await client.get("/api/v1/admin/demo-data/status")
    assert r.json()["seeded"] is True
    assert r.json()["transactions"] == 10

    r = await client.post("/api/v1/admin/demo-data/reset")
    assert r.status_code == 200

    r = await client.get("/api/v1/admin/demo-data/status")
    assert r.json()["seeded"] is False
    assert r.json()["transactions"] == 0

    # users/categories survive reset, so a second seed re-populates transactions
    r = await client.post("/api/v1/admin/demo-data/seed")
    assert r.json()["already_seeded"] is False
    assert r.json()["transactions"] == 10
