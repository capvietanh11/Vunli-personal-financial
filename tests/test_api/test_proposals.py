import json

import pytest
from sqlalchemy import select

from src.db.models import (
    ActionSource,
    ApprovalStatus,
    AuditLog,
    Budget,
    Category,
    Goal,
    Notification,
    OverallBudget,
    Transaction,
    TxSource,
    TxType,
)


async def _seed_pending_transaction_proposal(session_factory, **payload_overrides) -> int:
    payload = {
        "type": "create_transaction",
        "tx_date": "2025-08-05",
        "description": "Ăn trưa",
        "tx_type": "chi",
        "amount": -50000,
        "category_id": 1,
        "note": None,
    }
    payload.update(payload_overrides)

    async with session_factory() as session:
        proposal = AuditLog(
            user_id=1,
            action="Ghi nhận giao dịch",
            old_value=None,
            new_value=f"{payload['description']}: {payload['amount']:+,}đ ({payload['tx_date']})",
            source=ActionSource.ai_agent,
            approval=ApprovalStatus.pending,
            result="pending",
            action_payload=json.dumps(payload),
        )
        session.add(proposal)
        await session.commit()
        await session.refresh(proposal)
        return proposal.id


async def _seed_pending_proposal(session_factory, **overrides) -> int:
    payload = {
        "type": "update_budget",
        "category_id": 1,
        "period": "2025-08",
        "new_limit_amount": 300000,
        "reason": "test",
    }
    payload.update(overrides.pop("payload", {}))

    async with session_factory() as session:
        proposal = AuditLog(
            user_id=1,
            action="Cập nhật ngân sách",
            old_value="Không giới hạn",
            new_value="300,000đ",
            source=ActionSource.ai_agent,
            approval=ApprovalStatus.pending,
            result="pending",
            action_payload=json.dumps(payload),
            **overrides,
        )
        session.add(proposal)
        await session.commit()
        await session.refresh(proposal)
        return proposal.id


async def _seed_pending_overall_budget_proposal(session_factory, **overrides) -> int:
    payload = {
        "type": "update_overall_budget",
        "period": "2025-08",
        "new_limit_amount": 10_000_000,
        "reason": "test",
    }
    payload.update(overrides.pop("payload", {}))

    async with session_factory() as session:
        proposal = AuditLog(
            user_id=1,
            action="Cập nhật ngân sách tổng",
            old_value="Không giới hạn",
            new_value="10,000,000đ",
            source=ActionSource.ai_agent,
            approval=ApprovalStatus.pending,
            result="pending",
            action_payload=json.dumps(payload),
            **overrides,
        )
        session.add(proposal)
        await session.commit()
        await session.refresh(proposal)
        return proposal.id


async def _seed_pending_goal_proposal(session_factory, **payload_overrides) -> int:
    payload = {
        "type": "create_goal",
        "name": "Mua xe máy",
        "target_amount": 30_000_000,
        "deadline": "2025-12-31",
        "icon": "🎯",
    }
    payload.update(payload_overrides)

    async with session_factory() as session:
        proposal = AuditLog(
            user_id=1,
            action="Tạo mục tiêu tiết kiệm",
            old_value=None,
            new_value=f"{payload['name']}: {payload['target_amount']:,}đ, hạn {payload['deadline']}",
            source=ActionSource.ai_agent,
            approval=ApprovalStatus.pending,
            result="pending",
            action_payload=json.dumps(payload),
        )
        session.add(proposal)
        await session.commit()
        await session.refresh(proposal)
        return proposal.id


@pytest.mark.asyncio
async def test_get_proposal(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.get(f"/api/v1/proposals/{proposal_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["approval"] == "pending"
    assert body["category_name"] == "Ăn uống"
    assert body["new_value"] == "300,000đ"


@pytest.mark.asyncio
async def test_approve_proposal_creates_budget(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200
    assert r.json()["approval"] == "approved"
    assert r.json()["result"] == "success"

    async with session_factory() as session:

        budget = (await session.execute(select(Budget))).scalar_one()
        assert budget.limit_amount == 300000
        assert budget.category_id == 1
        assert budget.period == "2025-08"


@pytest.mark.asyncio
async def test_approve_proposal_updates_existing_budget(client_with_db):
    client, session_factory = client_with_db

    async with session_factory() as session:
        session.add(Budget(user_id=1, category_id=1, period="2025-08", limit_amount=1_000_000))
        await session.commit()

    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:

        budgets = (await session.execute(select(Budget))).scalars().all()
        assert len(budgets) == 1
        assert budgets[0].limit_amount == 300000


@pytest.mark.asyncio
async def test_reject_proposal_does_not_touch_budget(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/reject")
    assert r.status_code == 200
    assert r.json()["approval"] == "rejected"
    assert r.json()["result"] == "cancelled"

    async with session_factory() as session:

        assert (await session.execute(select(Budget))).scalars().first() is None


@pytest.mark.asyncio
async def test_double_approve_conflicts(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r1 = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r1.status_code == 200

    r2 = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_get_unknown_proposal_404(client_with_db):
    client, _ = client_with_db
    r = await client.get("/api/v1/proposals/999")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_approve_overall_budget_proposal_creates_overall_budget(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_overall_budget_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200
    assert r.json()["approval"] == "approved"

    async with session_factory() as session:
        overall = (await session.execute(select(OverallBudget))).scalar_one()
        assert overall.limit_amount == 10_000_000
        assert overall.period == "2025-08"
        assert overall.user_id == 1


@pytest.mark.asyncio
async def test_approve_overall_budget_proposal_updates_existing(client_with_db):
    client, session_factory = client_with_db

    async with session_factory() as session:
        session.add(OverallBudget(user_id=1, period="2025-08", limit_amount=5_000_000))
        await session.commit()

    proposal_id = await _seed_pending_overall_budget_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:
        overalls = (await session.execute(select(OverallBudget))).scalars().all()
        assert len(overalls) == 1
        assert overalls[0].limit_amount == 10_000_000


@pytest.mark.asyncio
async def test_reject_overall_budget_proposal_does_not_touch_overall_budget(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_overall_budget_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/reject")
    assert r.status_code == 200
    assert r.json()["approval"] == "rejected"

    async with session_factory() as session:
        assert (await session.execute(select(OverallBudget))).scalars().first() is None


@pytest.mark.asyncio
async def test_get_goal_proposal_has_no_category(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_goal_proposal(session_factory)

    r = await client.get(f"/api/v1/proposals/{proposal_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["category_name"] is None
    assert body["old_value"] is None
    assert "Mua xe máy" in body["new_value"]


@pytest.mark.asyncio
async def test_approve_goal_proposal_creates_goal(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_goal_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200
    assert r.json()["approval"] == "approved"

    async with session_factory() as session:
        goal = (await session.execute(select(Goal))).scalar_one()
        assert goal.name == "Mua xe máy"
        assert goal.target_amount == 30_000_000
        assert goal.saved_amount == 0
        assert goal.deadline.isoformat() == "2025-12-31"
        assert goal.user_id == 1


@pytest.mark.asyncio
async def test_approve_goal_proposal_without_deadline(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_goal_proposal(session_factory, deadline=None)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:
        goal = (await session.execute(select(Goal))).scalar_one()
        assert goal.deadline is None


@pytest.mark.asyncio
async def test_reject_goal_proposal_does_not_create_goal(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_goal_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/reject")
    assert r.status_code == 200
    assert r.json()["approval"] == "rejected"

    async with session_factory() as session:
        assert (await session.execute(select(Goal))).scalars().first() is None


@pytest.mark.asyncio
async def test_approve_transaction_proposal_creates_transaction(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_transaction_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200
    assert r.json()["approval"] == "approved"

    async with session_factory() as session:
        tx = (await session.execute(select(Transaction))).scalar_one()
        assert tx.description == "Ăn trưa"
        assert tx.amount == -50000
        assert tx.category_id == 1
        assert tx.user_id == 1
        assert tx.source == TxSource.ai_agent
        assert tx.tx_date.isoformat() == "2025-08-05"
        # No is_cash in this payload (pre-existing proposals never had the key either) —
        # must not be linked to a cash account, and must not crash resolving a missing key.
        assert tx.cash_account_id is None
        # The chat UI's "Xem giao dịch" link (frontend) needs this to jump straight to
        # the real row — must be the actual created transaction's id, not just any id.
        assert r.json()["result_transaction_id"] == tx.id


@pytest.mark.asyncio
async def test_reject_transaction_proposal_leaves_result_transaction_id_unset(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_transaction_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/reject")
    assert r.status_code == 200
    assert r.json()["result_transaction_id"] is None


@pytest.mark.asyncio
async def test_approve_transaction_proposal_with_is_cash_links_cash_account(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_transaction_proposal(session_factory, is_cash=True)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:
        tx = (await session.execute(select(Transaction))).scalar_one()
        assert tx.cash_account_id is not None

    r = await client.get("/api/v1/wallet")
    assert r.json()["cash"]["balance"] == -50000


@pytest.mark.asyncio
async def test_approve_transaction_proposal_without_category(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_transaction_proposal(
        session_factory, category_id=None, description="Grab", amount=-40000
    )

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:
        tx = (await session.execute(select(Transaction))).scalar_one()
        assert tx.category_id is None


@pytest.mark.asyncio
async def test_reject_transaction_proposal_does_not_create_transaction(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_transaction_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/reject")
    assert r.status_code == 200
    assert r.json()["approval"] == "rejected"

    async with session_factory() as session:
        assert (await session.execute(select(Transaction))).scalars().first() is None


@pytest.mark.asyncio
async def test_approve_transaction_proposal_triggers_budget_notification(client_with_db):
    client, session_factory = client_with_db

    async with session_factory() as session:
        session.add(Budget(user_id=1, category_id=1, period="2025-08", limit_amount=100_000))
        await session.commit()

    # 90,000 of a 100,000 limit = 90% -> crosses the "warning" tier.
    proposal_id = await _seed_pending_transaction_proposal(session_factory, amount=-90000)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:
        notification = (await session.execute(select(Notification))).scalar_one()
        assert notification.type == "budget_warning"
        assert notification.ref_type == "budget"


@pytest.mark.asyncio
async def test_approve_transaction_proposal_triggers_overall_budget_notification(client_with_db):
    client, session_factory = client_with_db

    async with session_factory() as session:
        session.add(OverallBudget(user_id=1, period="2025-08", limit_amount=100_000))
        await session.commit()

    # No category on the transaction — still counts toward the overall total.
    proposal_id = await _seed_pending_transaction_proposal(session_factory, category_id=None, amount=-90000)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:
        notification = (await session.execute(select(Notification))).scalar_one()
        assert notification.type == "budget_warning"
        assert notification.ref_type == "overall_budget"


@pytest.mark.asyncio
async def test_approve_transaction_proposal_survives_notification_evaluation_crash(client_with_db, monkeypatch):
    """The transaction is the business action the user approved — a crash in the
    secondary budget-notification step (a real DB error, a bug, anything) must not turn
    into a 500 that implies the whole approval failed when the transaction was, in
    fact, already committed. Previously this left the approval un-rolled-back but
    reported as a failure to the caller — the exact "side effect not rolled back,
    outcome misreported" gap."""
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_transaction_proposal(session_factory, category_id=None)

    from src.api import proposals as proposals_module

    async def _boom(*args, **kwargs):
        raise RuntimeError("simulated notification evaluation crash")

    monkeypatch.setattr(proposals_module, "evaluate_overall_budget_notification", _boom)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200
    assert r.json()["approval"] == "approved"

    async with session_factory() as session:
        proposal = await session.get(AuditLog, proposal_id)
        assert proposal.approval == ApprovalStatus.approved
        assert proposal.result == "success"
        tx = (await session.execute(select(Transaction).where(Transaction.description == "Ăn trưa"))).scalar_one()
        assert tx.amount == -50000


async def _seed_pending_create_category_proposal(session_factory, **payload_overrides) -> int:
    payload = {"type": "create_category", "name": "Trả nợ/mượn bạn bè", "tx_type": "chi", "icon": "🤝"}
    payload.update(payload_overrides)

    async with session_factory() as session:
        proposal = AuditLog(
            user_id=1,
            action="Tạo danh mục mới",
            old_value=None,
            new_value=f"{payload['icon']} {payload['name']} ({payload['tx_type']})",
            source=ActionSource.ai_agent,
            approval=ApprovalStatus.pending,
            result="pending",
            action_payload=json.dumps(payload),
        )
        session.add(proposal)
        await session.commit()
        await session.refresh(proposal)
        return proposal.id


@pytest.mark.asyncio
async def test_approve_create_category_creates_personal_category(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_create_category_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 200

    async with session_factory() as session:
        category = (
            await session.execute(select(Category).where(Category.name == "Trả nợ/mượn bạn bè"))
        ).scalar_one()
        assert category.user_id == 1
        assert category.is_default is False
        assert category.icon == "🤝"
        assert category.type == TxType.chi


@pytest.mark.asyncio
async def test_approve_create_category_rejects_duplicate(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Category(user_id=1, name="Trả nợ/mượn bạn bè", icon="🤝", color="#000", type=TxType.chi, is_default=False))
        await session.commit()

    proposal_id = await _seed_pending_create_category_proposal(session_factory)
    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 409

    async with session_factory() as session:
        count = len(
            (await session.execute(select(Category).where(Category.name == "Trả nợ/mượn bạn bè"))).scalars().all()
        )
        assert count == 1  # still just the one seeded — approval didn't add a duplicate

        proposal = await session.get(AuditLog, proposal_id)
        assert proposal.approval == ApprovalStatus.pending  # left pending, not silently approved


@pytest.mark.asyncio
async def test_reject_create_category_does_not_create_it(client_with_db):
    client, session_factory = client_with_db
    proposal_id = await _seed_pending_create_category_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/reject")
    assert r.status_code == 200

    async with session_factory() as session:
        assert (
            await session.execute(select(Category).where(Category.name == "Trả nợ/mượn bạn bè"))
        ).scalars().first() is None


# Admin has no bypass on proposal ownership — a HITL proposal is the user's own
# pending financial decision, not something admin has a legitimate reason to view or
# act on. _seed_pending_proposal always seeds for user_id=1 (the "Demo" user), while
# admin_client_with_db authenticates the client as a *different* user (the seeded
# "Admin" account), so these exercise a genuine cross-user access attempt.


@pytest.mark.asyncio
async def test_admin_cannot_view_other_users_proposal(admin_client_with_db):
    client, session_factory = admin_client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.get(f"/api/v1/proposals/{proposal_id}")
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_admin_cannot_approve_other_users_proposal(admin_client_with_db):
    client, session_factory = admin_client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/approve")
    assert r.status_code == 403

    async with session_factory() as session:
        assert (await session.execute(select(Budget))).scalars().first() is None
        proposal = await session.get(AuditLog, proposal_id)
        assert proposal.approval == ApprovalStatus.pending


@pytest.mark.asyncio
async def test_admin_cannot_reject_other_users_proposal(admin_client_with_db):
    client, session_factory = admin_client_with_db
    proposal_id = await _seed_pending_proposal(session_factory)

    r = await client.post(f"/api/v1/proposals/{proposal_id}/reject")
    assert r.status_code == 403

    async with session_factory() as session:
        proposal = await session.get(AuditLog, proposal_id)
        assert proposal.approval == ApprovalStatus.pending
