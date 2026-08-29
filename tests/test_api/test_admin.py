import json
from datetime import date

import pytest
from sqlalchemy import select

from src.db.models import (
    ActionSource,
    AgentLog,
    AgentStatus,
    AgentToolCall,
    ApprovalStatus,
    AuditLog,
    ChatMessage,
    ChatRole,
    ChatSession,
    ClassificationStatus,
    SubscriptionTier,
    SubscriptionUpgradeRequest,
    Transaction,
    TxSource,
    TxType,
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
async def test_update_user_subscription_grants_a_paid_tier(admin_client_with_db):
    client, _ = admin_client_with_db
    r = await client.get("/api/v1/admin/users")
    target = next(u for u in r.json() if u["email"] == "user@finmate.vn")

    r = await client.put(f"/api/v1/admin/users/{target['id']}/subscription", json={"tier": "plus"})
    assert r.status_code == 200
    body = r.json()
    assert body["tier"] == "plus"
    assert body["current_period_end"] is not None  # a paid tier without an explicit
    # date gets a far-future default, not left unset


@pytest.mark.asyncio
async def test_update_user_subscription_back_to_free_clears_period_end(admin_client_with_db):
    client, _ = admin_client_with_db
    r = await client.get("/api/v1/admin/users")
    target = next(u for u in r.json() if u["email"] == "user@finmate.vn")

    await client.put(f"/api/v1/admin/users/{target['id']}/subscription", json={"tier": "pro"})
    r = await client.put(f"/api/v1/admin/users/{target['id']}/subscription", json={"tier": "free"})
    assert r.status_code == 200
    assert r.json()["tier"] == "free"
    assert r.json()["current_period_end"] is None


@pytest.mark.asyncio
async def test_update_user_subscription_requires_admin(client):
    r = await client.put("/api/v1/admin/users/1/subscription", json={"tier": "plus"})
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_list_users_includes_tier_and_pending_upgrade_request(admin_client_with_db):
    client, session_factory = admin_client_with_db
    r = await client.get("/api/v1/admin/users")
    target = next(u for u in r.json() if u["email"] == "user@finmate.vn")
    assert target["tier"] == "free"
    assert target["pending_upgrade_request_tier"] is None

    async with session_factory() as session:
        session.add(SubscriptionUpgradeRequest(user_id=target["id"], requested_tier=SubscriptionTier.plus))
        await session.commit()

    r = await client.get("/api/v1/admin/users")
    target = next(u for u in r.json() if u["email"] == "user@finmate.vn")
    assert target["pending_upgrade_request_tier"] == "plus"


@pytest.mark.asyncio
async def test_update_user_subscription_resolves_pending_request(admin_client_with_db):
    client, session_factory = admin_client_with_db
    r = await client.get("/api/v1/admin/users")
    target = next(u for u in r.json() if u["email"] == "user@finmate.vn")

    async with session_factory() as session:
        session.add(SubscriptionUpgradeRequest(user_id=target["id"], requested_tier=SubscriptionTier.plus))
        await session.commit()

    r = await client.put(f"/api/v1/admin/users/{target['id']}/subscription", json={"tier": "plus"})
    assert r.status_code == 200

    async with session_factory() as session:
        req = (await session.scalars(select(SubscriptionUpgradeRequest))).one()
        assert req.status == ApprovalStatus.approved
        assert req.resolved_at is not None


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
        chat_session = ChatSession(user_id=1, title="reply 1")
        session.add(chat_session)
        await session.flush()
        session.add(ChatMessage(user_id=1, session_id=chat_session.id, role=ChatRole.ai, content="reply 1", feedback="up"))
        session.add(ChatMessage(user_id=1, session_id=chat_session.id, role=ChatRole.ai, content="reply 2", feedback="down"))
        session.add(ChatMessage(user_id=1, session_id=chat_session.id, role=ChatRole.ai, content="reply 3"))  # unrated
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
    assert r.json()[0]["user_email"] == "us***@finmate.vn"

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


@pytest.mark.asyncio
async def test_ai_oversight_classification_counts(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        session.add_all([
            Transaction(
                user_id=1, tx_date=date.today(), description="A", type=TxType.chi, amount=-10000,
                source=TxSource.sepay, classification_status=ClassificationStatus.classified,
                classification_confidence=0.9,
            ),
            Transaction(
                user_id=1, tx_date=date.today(), description="B", type=TxType.chi, amount=-20000,
                source=TxSource.sepay, classification_status=ClassificationStatus.needs_review,
                classification_confidence=0.3,
            ),
            Transaction(
                user_id=1, tx_date=date.today(), description="C", type=TxType.chi, amount=-30000,
                source=TxSource.ai_agent, classification_status=ClassificationStatus.needs_review,
                classification_confidence=0.2,
            ),
            # No classification fields set — must not count toward either bucket.
            Transaction(user_id=1, tx_date=date.today(), description="D", type=TxType.chi, amount=-5000),
        ])
        await session.commit()

    r = await client.get("/api/v1/admin/ai-oversight")
    assert r.status_code == 200
    body = r.json()

    assert body["classified_count"] == 1
    assert body["needs_review_count"] == 2
    assert body["classification_avg_confidence"] == pytest.approx((0.9 + 0.3 + 0.2) / 3, abs=0.01)

    by_source = {row["type"]: row["count"] for row in body["needs_review_by_source"]}
    assert by_source == {"sepay": 1, "ai_agent": 1}


@pytest.mark.asyncio
async def test_ai_oversight_proposal_approval_rate_and_types(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        session.add_all([
            AuditLog(
                user_id=1, action="Ghi nhận giao dịch", source=ActionSource.ai_agent,
                approval=ApprovalStatus.approved, result="success",
                action_payload=json.dumps({"type": "create_transaction"}),
            ),
            AuditLog(
                user_id=1, action="Ghi nhận giao dịch", source=ActionSource.ai_agent,
                approval=ApprovalStatus.approved, result="success",
                action_payload=json.dumps({"type": "create_transaction"}),
            ),
            AuditLog(
                user_id=1, action="Cập nhật ngân sách", source=ActionSource.ai_agent,
                approval=ApprovalStatus.rejected, result="cancelled",
                action_payload=json.dumps({"type": "update_budget"}),
            ),
            AuditLog(
                user_id=1, action="Tạo mục tiêu", source=ActionSource.ai_agent,
                approval=ApprovalStatus.pending, result="pending",
                action_payload=json.dumps({"type": "create_goal"}),
            ),
            # A direct (non-AI) action must not count toward proposal trust at all.
            AuditLog(user_id=1, action="User edit", source=ActionSource.user, approval=ApprovalStatus.approved, result="success"),
        ])
        await session.commit()

    r = await client.get("/api/v1/admin/ai-oversight")
    assert r.status_code == 200
    body = r.json()

    assert body["proposals_total"] == 4
    assert body["proposals_approved"] == 2
    assert body["proposals_rejected"] == 1
    assert body["proposals_pending"] == 1
    assert body["approval_rate"] == pytest.approx(2 / 3 * 100, abs=0.1)

    by_type = {row["type"]: row["count"] for row in body["proposals_by_type"]}
    assert by_type == {"create_transaction": 2, "update_budget": 1, "create_goal": 1}


@pytest.mark.asyncio
async def test_ai_oversight_top_failing_tools_and_recent_failures(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        log = AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success)
        session.add(log)
        await session.flush()
        session.add_all([
            AgentToolCall(agent_log_id=log.id, tool_name="get_spending_summary", duration_ms=100, success=True),
            AgentToolCall(agent_log_id=log.id, tool_name="propose_create_transaction", duration_ms=50, success=False, error_message="boom"),
            AgentToolCall(agent_log_id=log.id, tool_name="propose_create_transaction", duration_ms=60, success=False, error_message="boom again"),
        ])
        await session.commit()

    r = await client.get("/api/v1/admin/ai-oversight")
    assert r.status_code == 200
    body = r.json()

    assert len(body["top_failing_tools"]) == 1
    assert body["top_failing_tools"][0]["tool_name"] == "propose_create_transaction"
    assert body["top_failing_tools"][0]["success_rate"] == 0.0

    assert len(body["recent_tool_failures"]) == 2
    assert all(f["tool_name"] == "propose_create_transaction" for f in body["recent_tool_failures"])

    today_total_calls = sum(d["calls"] for d in body["tool_health_trend"])
    today_total_failures = sum(d["failures"] for d in body["tool_health_trend"])
    assert today_total_calls == 3
    assert today_total_failures == 2


@pytest.mark.asyncio
async def test_ai_oversight_feedback_trend(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        chat_session = ChatSession(user_id=1, title="ok")
        session.add(chat_session)
        await session.flush()
        session.add_all([
            ChatMessage(user_id=1, session_id=chat_session.id, role=ChatRole.ai, content="ok", feedback="up"),
            ChatMessage(user_id=1, session_id=chat_session.id, role=ChatRole.ai, content="meh", feedback="down"),
            ChatMessage(user_id=1, session_id=chat_session.id, role=ChatRole.ai, content="unrated"),
            ChatMessage(user_id=1, session_id=chat_session.id, role=ChatRole.user, content="hi"),
        ])
        await session.commit()

    r = await client.get("/api/v1/admin/ai-oversight")
    assert r.status_code == 200
    body = r.json()

    assert sum(d["up"] for d in body["feedback_trend"]) == 1
    assert sum(d["down"] for d in body["feedback_trend"]) == 1


@pytest.mark.asyncio
async def test_ai_oversight_cost_projection(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        session.add(
            AgentLog(user_id=1, request_type="chat", model="gpt-4o-mini", status=AgentStatus.success, cost_usd=1.0)
        )
        await session.commit()

    r = await client.get("/api/v1/admin/ai-oversight")
    assert r.status_code == 200
    body = r.json()

    assert body["month_to_date_cost_usd"] == 1.0
    # Projection = month_to_date / days_elapsed * days_in_month — always >= month_to_date
    # for a month with more than 1 day, since day 1 has elapsed but the month isn't over.
    assert body["projected_month_cost_usd"] >= body["month_to_date_cost_usd"]


@pytest.mark.asyncio
async def test_ai_oversight_empty_state_has_no_errors(admin_client_with_db):
    client, _ = admin_client_with_db
    r = await client.get("/api/v1/admin/ai-oversight")
    assert r.status_code == 200
    body = r.json()
    assert body["proposals_total"] == 0
    assert body["approval_rate"] is None
    assert body["month_to_date_cost_usd"] is None
    assert body["projected_month_cost_usd"] is None


@pytest.mark.asyncio
async def test_review_queue_masks_pii_and_resolve_writes_actor_audit(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        tx = Transaction(
            user_id=1,
            tx_date=date.today(),
            description="Coffee 123456789 contact person@example.com",
            type=TxType.chi,
            amount=-45000,
            source=TxSource.sepay,
            classification_status=ClassificationStatus.needs_review,
            classification_confidence=0.31,
        )
        session.add(tx)
        await session.commit()
        tx_id = tx.id

    response = await client.get("/api/v1/admin/review-queue")
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["user_ref"].startswith("usr_")
    assert "123456789" not in item["description_masked"]
    assert "person@example.com" not in item["description_masked"]

    response = await client.post(
        f"/api/v1/admin/review-queue/{tx_id}/resolve",
        json={"category_id": 1, "notes": "Merchant khớp danh mục ăn uống"},
    )
    assert response.status_code == 200
    assert response.json()["current_category_id"] == 1

    async with session_factory() as session:
        updated = await session.get(Transaction, tx_id)
        assert updated.classification_status == ClassificationStatus.classified
        audit = await session.scalar(
            select(AuditLog).where(AuditLog.action == "Duyệt phân loại giao dịch bởi AI")
        )
        assert audit.actor_user_id == 2
        assert audit.user_id == 1
        assert audit.review_notes == "Merchant khớp danh mục ăn uống"

    duplicate = await client.post(
        f"/api/v1/admin/review-queue/{tx_id}/resolve",
        json={"category_id": 1, "notes": "Thử duyệt lần hai"},
    )
    assert duplicate.status_code == 409


@pytest.mark.asyncio
async def test_agent_trace_detail_has_versions_timeline_and_masks_errors(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        log = AgentLog(
            user_id=1,
            request_id="trace-123",
            request_type="chat",
            model="gpt-test",
            prompt_version="prompt-v7",
            agent_version="sha-abc",
            status=AgentStatus.error,
            error_message="failed for user@example.com account 123456789",
        )
        session.add(log)
        await session.flush()
        session.add(AgentToolCall(
            agent_log_id=log.id,
            tool_name="lookup_budget",
            duration_ms=120,
            success=False,
            error_message="account 987654321 unavailable",
        ))
        await session.commit()
        log_id = log.id

    response = await client.get(f"/api/v1/admin/agent-logs/{log_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["prompt_version"] == "prompt-v7"
    assert body["agent_version"] == "sha-abc"
    assert body["user_ref"].startswith("usr_")
    assert body["tool_call_details"][0]["tool_name"] == "lookup_budget"
    assert "user@example.com" not in body["error_message"]
    assert "987654321" not in body["tool_call_details"][0]["error_message"]


@pytest.mark.asyncio
async def test_super_admin_can_assign_reviewer_scope_and_action_is_audited(admin_client_with_db):
    client, session_factory = admin_client_with_db
    response = await client.patch(
        "/api/v1/admin/users/1/access",
        json={"role": "admin", "admin_role": "reviewer"},
    )
    assert response.status_code == 200
    assert response.json()["admin_role"] == "reviewer"

    async with session_factory() as session:
        audit = await session.scalar(select(AuditLog).where(AuditLog.action == "Cập nhật quyền quản trị"))
        assert audit.actor_user_id == 2
        assert audit.user_id == 1


@pytest.mark.asyncio
async def test_ops_status_exposes_threshold_state_without_secrets(admin_client_with_db):
    client, _ = admin_client_with_db
    response = await client.get("/api/v1/admin/ops-status")
    assert response.status_code == 200
    body = response.json()
    assert {alert["key"] for alert in body["alerts"]} == {
        "database_offline", "missing_api_key", "error_rate_spike", "latency_p95_spike",
        "daily_cost_spike", "review_backlog",
    }
    assert all("api_key" not in alert for alert in body["alerts"])


@pytest.mark.asyncio
async def test_chat_enabled_defaults_true_with_no_row(admin_client_with_db):
    client, _ = admin_client_with_db
    response = await client.get("/api/v1/admin/system-settings/chat-enabled")
    assert response.status_code == 200
    assert response.json()["chat_enabled"] is True
    assert response.json()["updated_at"] is None


@pytest.mark.asyncio
async def test_toggle_chat_enabled_is_audited_and_reflected_on_get(admin_client_with_db):
    client, session_factory = admin_client_with_db

    response = await client.patch("/api/v1/admin/system-settings/chat-enabled", json={"chat_enabled": False})
    assert response.status_code == 200
    assert response.json()["chat_enabled"] is False
    assert response.json()["updated_by_email"] == "admin@finmate.vn"
    assert response.json()["disabled_reason"] == "manual"

    response = await client.get("/api/v1/admin/system-settings/chat-enabled")
    assert response.json()["chat_enabled"] is False
    assert response.json()["updated_by_email"] == "admin@finmate.vn"
    assert response.json()["disabled_reason"] == "manual"

    async with session_factory() as session:
        audit = await session.scalar(select(AuditLog).where(AuditLog.action == "Bật/tắt AI chat (kill switch)"))
        assert audit is not None
        assert audit.old_value == "true"
        assert audit.new_value == "false"
        assert audit.actor_user_id == 2


@pytest.mark.asyncio
async def test_cost_circuit_breaker_defaults_unconfigured(admin_client_with_db):
    client, _ = admin_client_with_db
    response = await client.get("/api/v1/admin/system-settings/cost-circuit-breaker")
    assert response.status_code == 200
    assert response.json() == {"limit_usd": None, "daily_cost_usd": 0.0}


@pytest.mark.asyncio
async def test_set_cost_circuit_breaker_is_audited_and_reflected_on_get(admin_client_with_db):
    client, session_factory = admin_client_with_db

    response = await client.patch("/api/v1/admin/system-settings/cost-circuit-breaker", json={"limit_usd": 15.0})
    assert response.status_code == 200
    assert response.json()["limit_usd"] == 15.0

    response = await client.get("/api/v1/admin/system-settings/cost-circuit-breaker")
    assert response.json()["limit_usd"] == 15.0

    async with session_factory() as session:
        audit = await session.scalar(
            select(AuditLog).where(AuditLog.action == "Đổi ngưỡng tự động tắt AI chat theo chi phí")
        )
        assert audit is not None
        assert audit.new_value == "$15.00"

    # Clearing it back to unconfigured must also work (fail-open, not just fail-set).
    response = await client.patch("/api/v1/admin/system-settings/cost-circuit-breaker", json={"limit_usd": None})
    assert response.status_code == 200
    assert response.json()["limit_usd"] is None


@pytest.mark.asyncio
async def test_alert_history_lists_transitions(admin_client_with_db):
    from src.db.models import AlertHistory

    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        session.add(AlertHistory(
            key="database_offline", label="Database", event="fired", status="critical",
            value=0, threshold=1, unit="status", message="Không thể kết nối cơ sở dữ liệu",
        ))
        await session.commit()

    response = await client.get("/api/v1/admin/alert-history")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["key"] == "database_offline"
    assert body[0]["event"] == "fired"


@pytest.mark.asyncio
async def test_ai_oversight_includes_slowest_tools(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        log = AgentLog(user_id=1, request_type="chat", model="gpt-4o-mini", status=AgentStatus.success)
        session.add(log)
        await session.flush()
        session.add(AgentToolCall(agent_log_id=log.id, tool_name="research_web", duration_ms=8500, success=True))
        session.add(AgentToolCall(agent_log_id=log.id, tool_name="get_budget_status", duration_ms=20, success=True))
        await session.commit()

    response = await client.get("/api/v1/admin/ai-oversight")
    assert response.status_code == 200
    slowest = response.json()["slowest_tools"]
    assert slowest[0]["tool_name"] == "research_web"
    assert slowest[0]["avg_duration_ms"] == 8500.0
