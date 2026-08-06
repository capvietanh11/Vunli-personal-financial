import pytest

from src.db.models import ActionSource, AgentLog, AgentStatus, ApprovalStatus, AuditLog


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
